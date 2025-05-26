import json
import bisect
import logging
import threading
import time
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
        self.should_stop = threading.Event()
        self.streaming_pull_future = None
    
    def callback(self, message):
        try:
            bus_record = json.loads(message.data.decode('utf-8'))
            with self.lock:
                # reset activity timer
                if self.timer:
                    self.timer.cancel()
                    self.logger.debug("Cancelled previous timer")
                
                self.timer = threading.Timer(self.wait, self.export_records)
                self.timer.daemon = True # so stray timers are killed
                self.timer.start()
                self.logger.debug(f"Started new timer for {self.wait} seconds")
                
                self.add(bus_record)
                self.record_count += 1
                self.logger.debug(f"Added record #{self.record_count}")
            message.ack()
        except Exception as e:
            self.logger.error(f"Error processing message: {e} | Raw message: {message.data}")
    
    def export_records(self):
        with self.lock:
            self.logger.info(f"TIMEOUT REACHED - Records received: {self.record_count}")
            to_return = [record for (_, record) in self.records] #returns records without sort keys
            print(f"Sample records from {self.sub_path}:")
            print(to_return[:10])
            
            # Signal that this subscriber should stop
            self.logger.info("Stopping subscriber due to timeout")
            self.stop()
    
    def stop(self):
        """Stop the subscriber and cancel any pending timers"""
        self.should_stop.set()
        if self.timer:
            self.timer.cancel()
        if self.streaming_pull_future:
            self.streaming_pull_future.cancel()
    
    def start(self):
        """Start the subscriber and block until it's stopped"""
        # Start initial timer in case no messages arrive
        with self.lock:
            self.timer = threading.Timer(self.wait, self.export_records)
            self.timer.daemon = True
            self.timer.start()
            self.logger.info(f"Started initial timeout timer for {self.wait} seconds")
        
        self.streaming_pull_future = self.subscriber.subscribe(self.sub_path, callback=self.callback)
        self.logger.info(f"{'Listening on ' + self.sub_path + ' ':=^60}")
        
        try:
            # Wait for the stop signal instead of relying on streaming_pull_future.result()
            while not self.should_stop.is_set():
                self.should_stop.wait(timeout=1.0)  # Check every second
                
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt, stopping...")
            self.stop()
        except Exception as e:
            self.logger.error(f"Error with subscriber: {e}")
        finally:
            # Cancel the streaming pull future
            if self.streaming_pull_future:
                self.streaming_pull_future.cancel()
            self.subscriber.close()
            self.logger.info(f"Subscriber for {self.sub_path} has stopped")

def run_subscribers_sequentially(subscription_ids, sort_keys_list, wait_time):
    """Run subscribers one after another"""
    for i, (sub_id, sort_keys) in enumerate(zip(subscription_ids, sort_keys_list)):
        logging.info(f"Starting subscriber {i+1}/{len(subscription_ids)}: {sub_id}")
        
        subscriber = BusDataReceiver(sub_id, sort_keys, wait_time)
        subscriber.start()  # This will block until the subscriber stops itself
        
        logging.info(f"Subscriber {sub_id} has finished")
        
        # Small delay between subscribers
        time.sleep(1)

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,  # Changed to DEBUG for troubleshooting
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("busdata.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )
    
    subscription_ids = ["bus-data-sub", "bus-stops-sub"]
    sort_keys = [("VEHICLE_ID", "ACT_TIME"), ("vehicle_number", "leave_time")]
    wait_time = 10  # seconds, or whatever feels right
    
    # Run subscribers sequentially
    run_subscribers_sequentially(subscription_ids, sort_keys, wait_time)