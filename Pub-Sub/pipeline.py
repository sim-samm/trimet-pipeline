import gc
import time
import logging
from datetime import datetime
from subscriber import BusDataReceiver
from assertions import BusDataAsserter

def main():
    #Setup Logging
    logging.basicConfig(
        level=logging.INFO,  # Change to DEBUG for troubleshooting
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("subscriber.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )
    
    #Define subscriber variables
    subscription_ids = ["bus-data-sub", "bus-stops-sub"]
    sort_keys = [("VEHICLE_ID", "EVENT_NO_TRIP", "ACT_TIME"), ("vehicle_number", "trip_number", "leave_time")]
    wait_time = 10  # seconds, or whatever feels right
    
    # Run subscribers sequentially
    start = datetime.now()
    for i, (sub_id, sort_keys) in enumerate(zip(subscription_ids, sort_keys)):
        logging.info(f"{' Listening on ' + sub_id + ' ':=^60}")
        subscriber = BusDataReceiver(sub_id, sort_keys, wait_time)
        subscriber.start()  # Blocks until subscriber stops itself
        records = subscriber.export()
        logging.info(f"Records received: {len(records)}")
        asserter = BusDataAsserter(records)
        asserter.run_asserts()
        to_load = asserter.export_stringio()
        # load into database

        #Clear Memory
        subscriber.clear()
        gc.collect()
        time.sleep(1) #small delay between
    end = datetime.now()
    logging.info(f"{' Total Time Elapsed ':=^60}")
    logging.info(f"Recieved and sorted in: {end - start}")

if __name__ == "__main__":
    main()