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
            
            # First, try to get the raw text
            text_data = response.text
            
            # If the response is empty, handle that case
            if not text_data:
                print(f"Warning: Empty response for bus {bus_id}")
                self.request_error_count += 1
                return None
                
            # Print first 100 chars of response to debug what we're getting
            print(f"Sample response for bus {bus_id}: {text_data[:100]}...")
            
            # Parse the tabular data from the response
            # Since it appears to be tab-separated values with headers and multiple tables
            try:
                lines = text_data.strip().split('\n')
                
                # Find all table headers in the response
                table_start_indices = []
                trip_ids = []
                
                for i, line in enumerate(lines):
                    if line.startswith("Stop events for PDX_TRIP "):
                        # This line indicates the start of a new table
                        trip_id = line.strip().split(" ")[-1]
                        trip_ids.append(trip_id)
                        table_start_indices.append(i)
                
                print(f"Found {len(table_start_indices)} tables (trips) for bus {bus_id}")
                
                result = []
                
                # Process each table separately
                for table_index, start_idx in enumerate(table_start_indices):
                    trip_id = trip_ids[table_index]
                    print(f"Processing trip {trip_id} for bus {bus_id}")
                    
                    # The header row is always one line after the table start indicator
                    headers_idx = start_idx + 1
                    
                    # Make sure we have a header row
                    if headers_idx < len(lines):
                        headers = lines[headers_idx].split('\t')
                        
                        # Clean up headers
                        cleaned_headers = []
                        for header in headers:
                            cleaned_headers.append(header.strip())
                        
                        # Determine the range of data rows for this table
                        data_start_idx = headers_idx + 1
                        data_end_idx = len(lines)
                        
                        # If there's another table, stop at that table
                        if table_index < len(table_start_indices) - 1:
                            data_end_idx = table_start_indices[table_index + 1]
                        
                        # Process data rows for this table
                        for line_index in range(data_start_idx, data_end_idx):
                            if line_index >= len(lines):
                                break
                                
                            line = lines[line_index]
                            if not line.strip():
                                continue
                                
                            values = line.split('\t')
                            if len(values) >= 3:  # Ensure we have at least some data columns
                                entry = {}
                                
                                # Add the bus ID and trip ID to each record for tracking
                                entry['vehicle_id'] = str(bus_id)
                                entry['trip_id'] = trip_id
                                
                                # Map each value to its header
                                for i, value in enumerate(values):
                                    if i < len(cleaned_headers):
                                        header = cleaned_headers[i]
                                        # Only add if header is not empty
                                        if header:
                                            entry[header] = value.strip() if value else ""
                                    else:
                                        # Handle extra values without headers
                                        entry[f"column_{i}"] = value.strip() if value else ""
                                
                                # Only add records that have some useful data
                                if len(entry) > 2:  # More than just the vehicle_id and trip_id
                                    result.append(entry)
                
                self.api_pull_count += 1
                print(f"Successfully parsed {len(result)} total records across {len(table_start_indices)} trips for bus {bus_id}")
                return result
                
            except Exception as parse_error:
                print(f"Error parsing data for bus {bus_id}: {parse_error}")
                print(f"Raw data sample: {text_data[:200]}")
                self.request_error_count += 1
                return None
            
        except Exception as e:
            print(f"Error fetching data for bus {bus_id}: {e}")
            self.request_error_count += 1
            return None    #Publish a message to Google Cloud Pub/Sub.    def publish_message(self, data):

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
            publisher.publisher.get_topic(request={"topic": publisher.topic_path})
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
