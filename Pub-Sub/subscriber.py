import gc
import time
import json
import heapq
import logging
import threading
from datetime import datetime
from google.cloud import pubsub_v1

class DebounceTimer:
    def __init__(self, wait, callback):
        self.wait = wait
        self.callback = callback
        self.event = threading.Event()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run)
        self.thread.daemon = True
        self.thread.start()

    def ping(self):
        """Signal that an event has occurred (resets countdown)"""
        self.event.set()

    def stop(self):
        """Stops the timer thread gracefully"""
        self.stop_event.set()
        self.event.set()  # Unblock the thread if waiting
        if threading.current_thread() != self.thread: #prevent self-join
            self.thread.join()

    def _run(self):
        while not self.stop_event.is_set():
            self.event.clear()
            # Wait for self.wait seconds or until event is set
            if not self.event.wait(self.wait):  # Timeout = no new messages!
                self.callback()  # Debounce timeout hit!

class RecordCollector:
    def __init__(self, sort_keys):
        self.records = []
        self.sort_keys = sort_keys
        self.seen = set()
    
    def _sort_key(self, record):
        try:
            return tuple(record[k] for k in self.sort_keys) #create key
        except KeyError as e:
            self.logger.debug(f"Missing key: {e} | Record: {record}")
    
    def add(self, record):
        key = self._sort_key(record)
        if (key is None) or (key in self.seen):
            return  # Erroneous Record or Duplicate, skip
        heapq.heappush(self.records, (key, record))
        self.seen.add(key)
    
    def clear(self):
        self.records.clear()
        self.seen.clear()

class BusDataReceiver(RecordCollector): 
    def __init__(self, sub_id, sort_keys, wait):
        super().__init__(sort_keys)
        self.logger = logging.getLogger(__name__) 
        self.project_id = "cs510-trimet-query-crew"
        self.subscriber = pubsub_v1.SubscriberClient()
        self.sub_path = self.subscriber.subscription_path(self.project_id, sub_id)
        self.lock = threading.Lock()
        self.should_stop = threading.Event()
        self.streaming_pull_future = None
        self.wait = wait
        self.timer = None
    
    def callback(self, message):
        try:
            bus_record = json.loads(message.data.decode('utf-8'))
            with self.lock:
                self.add(bus_record) #add bus record
                self.timer.ping() #reset timer
            message.ack()
        except Exception as e:
            self.logger.error(f"Error processing message: {e} | Raw message: {message.data}")
    
    def export(self):
        with self.lock: #return records without sort key
            to_export = [record for (_, record) in sorted(self.records)] 
            return to_export
    
    def stop(self):
        """Stop the subscriber, cancel timer, clear memory"""
        self.should_stop.set()
        if self.timer:
            self.timer.stop()
        if self.streaming_pull_future:
            self.streaming_pull_future.cancel()
        self.subscriber.close()
    
    def start(self):
        with self.lock: # Start initial timer in case no messages arrive
            self.timer = DebounceTimer(self.wait, self.stop)
        # Start and wait for the stop signal instead of streaming_pull_future.result()
        self.streaming_pull_future = self.subscriber.subscribe(self.sub_path, callback=self.callback)
        try:
            while not self.should_stop.is_set():
                self.should_stop.wait(timeout=1.0)  # Check every second
        except Exception as e:
            self.logger.error(f"Error with subscriber: {e}")
        finally:
            self.stop()

def run_subscribers_sequentially(subscription_ids, sort_keys_list, wait_time):
    for i, (sub_id, sort_keys) in enumerate(zip(subscription_ids, sort_keys_list)):
        logging.info(f"{' Listening on ' + sub_id + ' ':=^60}")
        subscriber = BusDataReceiver(sub_id, sort_keys, wait_time)
        subscriber.start()  # Blocks until subscriber stops itself
        records = subscriber.export()
        logging.info(f"Records received: {len(records)}")

        #Pass records to next phase of pipeline...

        #Clear Memory
        subscriber.clear()
        gc.collect()
        time.sleep(1) #small delay between

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,  # Changed to DEBUG for troubleshooting
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("subscriber.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )
    
    subscription_ids = ["bus-data-sub", "bus-stops-sub"]
    sort_keys = [("VEHICLE_ID", "ACT_TIME"), ("vehicle_number", "leave_time")]
    wait_time = 10  # seconds, or whatever feels right
    
    # Run subscribers sequentially
    start = datetime.now()
    run_subscribers_sequentially(subscription_ids, sort_keys, wait_time)
    end = datetime.now()
    elapsed = end - start
    logging.info(f"{' Total Time Elapsed ':=^60}")
    logging.info(f"Recieved and sorted in: {end - start}")