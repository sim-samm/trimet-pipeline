import gc
import time
import logging
from datetime import datetime
from subscriber import BusDataReceiver
from asserter import BusDataAsserter
from loader import BusDataLoader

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
    
    # Run The Pipeline
    start = datetime.now()
    for sub_id, sort_keys in zip(subscription_ids, sort_keys):
        try:
            #Clear memory from previous
            gc.collect()

            # Subscribe
            subscriber = BusDataReceiver(sub_id, sort_keys, wait_time)
            subscriber.start()  # Blocks until no records received
            records = subscriber.export()

            #Assert
            try:
                asserter = BusDataAsserter(records)
                asserter.run_asserts()
                records = asserter.df
            except Exception as e:
                logging.info(f"{' No Assertions Perfomed ':x^60}")

            #Load
            loader = BusDataLoader(records)
            loader.create_schema(prefix="test_")
            loader.copy_load()

            time.sleep(1) #small delay between
        except Exception as e:
            logging.warning(f"Broken Pipe: {e}")
    end = datetime.now()
    logging.info(f"{' Total Time Elapsed ':=^60}")
    logging.info(f"{end - start}")

if __name__ == "__main__":
    main()