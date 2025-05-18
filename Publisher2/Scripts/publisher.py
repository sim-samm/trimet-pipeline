from google.cloud import pubsub_v1
import requests
import json
from datetime import datetime
from concurrent import futures
import sys


class BusDataPublisher:
    
    # List of bus IDs to fetch data for
    BUS_IDS = [
        2901, 2914, 2922, 2938, 3009, 3010, 3016, 3018, 3019, 3021, 
        3023, 3031, 3032, 3033, 3034, 3038, 3042, 3045, 3102, 3104, 
        3108, 3112, 3113, 3117, 3118, 3123, 3124, 3125, 3127, 3130, 
        3134, 3139, 3140, 3143, 3145, 3153, 3157, 3160, 3163, 3202, 
        3203, 3206, 3209, 3210, 3220, 3224, 3225, 3229, 3233, 3234, 
        3240, 3241, 3242, 3243, 3245, 3246, 3248, 3249, 3251, 3257, 
        3261, 3262, 3264, 3268, 3305, 3314, 3321, 3404, 3409, 3410, 
        3415, 3416, 3419, 3501, 3502, 3504, 3505, 3506, 3507, 3509, 
        3511, 3513, 3514, 3516, 3519, 3523, 3524, 3533, 3535, 3537, 
        3542, 3543, 3544, 3545, 3546, 3547, 3553, 3559, 3566, 3567, 
        3569, 3572, 3576, 3602, 3606, 3608, 3610, 3620, 3622, 3625, 
        3630, 3634, 3640, 3644, 3648, 3702, 3707, 3715, 3716, 3719, 
        3721, 3724, 3725, 3727, 3731, 3732, 3734, 3737, 3745, 3747, 
        3748, 3750, 3802, 3805, 3907, 3913, 3917, 3918, 3919, 3920, 
        3921, 3930, 3931, 3932, 3935, 3936, 3938, 3941, 3942, 3943, 
        3949, 3957, 3960, 3961, 3964, 4002, 4004, 4005, 4007, 4012, 
        4013, 4014, 4017, 4019, 4026, 4031, 4034, 4035, 4037, 4038, 
        4039, 4041, 4042, 4049, 4051, 4057, 4058, 4060, 4062, 4064, 
        4071, 4201, 4202, 4204, 4207, 4216, 4218, 4227, 4231, 4234, 
        4235, 4237, 4302, 4513, 4516, 4519, 4520, 4521, 4531, 99222
    ]
    
    #Initialize the BusDataPublisher with project and topic information.
    def __init__(self, project_id="cs510-trimet-query-crew", topic_name="bus-data"):
        
        self.publisher = pubsub_v1.PublisherClient()
        self.topic_path = f"projects/{project_id}/topics/{topic_name}"
        
        # Statistics tracking
        self.api_pull_count = 0
        self.pubsub_publish_count = 0
        self.request_error_count = 0
          #Fetch bus data from the API for a specific bus ID.
    def fetch_bus_data(self, bus_id):
        api_url = f"https://busdata.cs.pdx.edu/api/getStopEvents?vehicle_num={bus_id}"
        try:
            response = requests.get(api_url)
            response.raise_for_status()
            json_data = response.json()
            self.api_pull_count += 1
            
            # Check if the data is an empty list or not the expected format
            if not json_data or not isinstance(json_data, list):
                print(f"Warning: Received empty or invalid data for bus {bus_id}")
                # Don't count this as an error since the API call succeeded
                return []
                
            return json_data
        except Exception as e:
            print(f"Error fetching data for bus {bus_id}: {e}")
            self.request_error_count += 1
            return None    #Publish a message to Google Cloud Pub/Sub.
    def publish_message(self, data):
        try:
            # Check if the data is valid
            if not isinstance(data, dict):
                print(f"Warning: Skipping invalid data format: {type(data)}. Expected dict.")
                return None
                
            message_data = json.dumps(data).encode("utf-8")
            future = self.publisher.publish(self.topic_path, message_data)
            self.pubsub_publish_count += 1
            
            # Provide more frequent feedback
            if self.pubsub_publish_count % 100 == 0:
                print(f"Published {self.pubsub_publish_count} messages so far...")
                
            return future
        except Exception as e:
            print(f"Error publishing record: {e}")
            print(f"Problematic data: {data[:100]}..." if isinstance(data, str) else f"Problematic data type: {type(data)}")
            return None
      #Process a single bus ID - fetch data and publish all records.
    def process_bus_id(self, bus_id):
        bus_data = self.fetch_bus_data(bus_id)
        if bus_data is None:  # Only None means error, empty list is valid but has no data
            return
            
        # Print debug info about the data received
        print(f"Bus {bus_id}: Retrieved {len(bus_data)} records")
        
        if len(bus_data) == 0:
            # No data for this bus ID, but API call was successful
            return
            
        future_list = [] # collect futures
        for data in bus_data:
            future = self.publish_message(data)
            if future:
                future_list.append(future)
        
        # If we have futures to process, wait for them to complete
        if future_list:
            print(f"Processing {len(future_list)} publish operations for bus {bus_id}")
            
            # Ensure all futures complete
            for future in futures.as_completed(future_list):
                try:
                    future.result()  # Check for exceptions
                except Exception as e:
                    print(f"Future publish failed: {e}")
    
    #Process all bus IDs in the BUS_IDS list.
    def process_all_buses(self):
        for bus_id in self.BUS_IDS:
            self.process_bus_id(bus_id)
            
    #Print statistics about the data fetch and publish operations.
    def print_statistics(self):
        print(f"Failed Bus ID Pulls: {self.request_error_count}")
        print(f"Successful Bus ID Pulls: {self.api_pull_count}")
        print(f"Records Published: {self.pubsub_publish_count}")


def main():
    try:
        print("Starting Bus Data Publisher...")
        print(f"Will process {len(BusDataPublisher.BUS_IDS)} bus IDs")
        print("Initializing publisher client...")
        
        publisher = BusDataPublisher()
        
        # Test connection to Pub/Sub before processing
        try:
            # Get the topic to verify connection works
            test_topic = publisher.publisher.get_topic(request={"topic": publisher.topic_path})
            print(f"Successfully connected to Pub/Sub topic: {publisher.topic_path}")
        except Exception as e:
            print(f"WARNING: Could not verify Pub/Sub connection: {e}")
            print("Continuing anyway, but this might cause publishing failures.")
        
        print("Beginning to process all buses...")
        publisher.process_all_buses()
        
        print("\nProcessing complete. Final statistics:")
        publisher.print_statistics()
        
    except Exception as e:
        print(f"Fatal error in main program: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
