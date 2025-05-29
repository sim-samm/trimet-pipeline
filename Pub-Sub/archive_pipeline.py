import sys
import json
import time
import logging
import argparse
from datetime import datetime
from subscriber import RecordCollector
from asserter import BusDataAsserter
from loader import BusDataLoader


def parse_args():
    parser = argparse.ArgumentParser(
        description="Read a JSON file and loop through its records."
    )
    parser.add_argument(
        "json_file",
        type=str,
        help="Path to the JSON file (e.g. data.json)"
    )
    return parser.parse_args()

def choose_sort_keys(data):
    sort_keys = [("VEHICLE_ID", "EVENT_NO_TRIP", "ACT_TIME"), ("vehicle_number", "trip_number", "leave_time")]
    # Check first record to decide (could add more robust logic if needed)
    if isinstance(data, list) and data and "VEHICLE_ID" in data[0]:
        return sort_keys[0]
    else:
        return sort_keys[1]

def main():
    #Setup Logging
    logging.basicConfig(
        level=logging.INFO,  # Change to DEBUG for troubleshooting
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("archive_pipe.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )
    
    args = parse_args()
    filename = args.json_file

    try:
        with open(filename, 'r') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"File not found: {filename}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"️Invalid JSON format: {e}")
        sys.exit(1)

    if not isinstance(data, list):
        print("Expected a list of records in the JSON file.")
        sys.exit(1)
    
    # Choose sort keys based on the content of the JSON file
    sort_keys = choose_sort_keys(data)

    try:

        # Start the Pipeline
        start = datetime.now()
        logging.info(f"{' Starting Pipeline ':=^60}")
        # Collect Records
        sorter = RecordCollector(sort_keys)
        for record in data:
            sorter.add(record)
        records = [record for (_, record) in sorted(sorter.records)] 
        logging.info(f"Records received: {len(records)}")

        #Assert
        try:
            asserter = BusDataAsserter(records)
            asserter.run_asserts()
            records = asserter.df
        except Exception as e:
            logging.info(f"{' No Assertions Perfomed ':-^60}")

        #Load
        loader = BusDataLoader(records)
        loader.copy_load()

        time.sleep(1) #small delay between
    except Exception as e:
        logging.warning(f"Broken Pipe: {e}")

    end = datetime.now()
    logging.info(f"{' Total Time Elapsed ':=^60}")
    logging.info(f"{end - start}")

if __name__ == "__main__":
    main()