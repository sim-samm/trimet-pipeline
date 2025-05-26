import json
import bisect
import logging
import threading
from google.cloud import pubsub_v1

class RecordCollector:
    def __init__(self, sort_keys):
        self.records = []
        self.sort_keys = sort_keys
        self.seen = set()

    def _sort_key(self, record):
        return tuple(record[k] for k in self.sort_keys)

    def add(self, record):
        key = self._sort_key(record)
        if key in self.seen:
            return  # Duplicate, skip
        bisect.insort_left(self.records, (key, record))
        self.seen.add(key)

    def clear(self):
        self.records.clear()
        self.seen.clear()

class BusDataReceiver(RecordCollector): 
    def __init__(self, sub_id, sort_keys, wait):
        super().__init__(sort_keys)
        self.project_id = "cs510-trimet-query-crew"
        self.subscriber = pubsub_v1.SubscriberClient()
        self.sub_path = self.subscriber.subscription_path(self.project_id, sub_id)
        self.logger = logging.getLogger(__name__) 
        self.record_count = 0
        self.timer = None
        self.wait = wait
        self.lock = threading.Lock()
    
    def callback(self, message):
        try:
            bus_record = json.loads(message.data.decode('utf-8'))
            with self.lock:
                # reset activity timer
                if self.timer:
                    self.timer.cancel()
                self.timer = threading.Timer(self.wait, self.export_records)
                self.timer.daemon = True # so stray timers are killed
                self.timer.start()
                
                self.add(bus_record)
                self.record_count += 1
            message.ack()
        except Exception as e:
            self.logger.error(f"Error processing message: {e} | Raw message: {message.data}")
    
    def export_records(self):
        self.logger.info(f"Records received: {self.record_count}")
        to_return = [record for (_, record) in self.records] #returns records without sort keys
        print(to_return)

    def start_subscriber(self):
        with self.subscriber:
            streaming_pull_future = self.subscriber.subscribe(self.sub_path, callback=self.callback)
            self.logger.info(f"{'Listening on ' + self.sub_path + ' ':=^50}")
            try:
                streaming_pull_future.result()
            except Exception as e:
                self.logger.error(f"Error with subscriber: {e}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,  # Level of capture 
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("busdata.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )

    subscription_ids = ["bus-data-sub", "bus-stops-sub"]
    sort_keys = [("VEHICLE_ID", "ACT_TIME"), ("vehicle_number", "leave_time")]
    sort_info = dict(zip(subscription_ids, sort_keys))

    wait_time = 10  # seconds, or whatever feels right
    subscribers = []
    for sub_id, sort_key in sort_info.items():
        subscribers.append(BusDataReceiver(sub_id, sort_key, wait_time))

    for subscriber in subscribers:
        subscriber.start() 