from google.cloud import pubsub_v1
import requests
import json
from datetime import datetime
from concurrent import futures
import sys
from bs4 import BeautifulSoup  # For HTML parsing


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
            html_content = response.text
            
            # If the response is empty, handle that case
            if not html_content:
                print(f"Warning: Empty response for bus {bus_id}")
                self.request_error_count += 1
                return None
                
            # Print first 100 chars of response to debug what we're getting
            print(f"Sample response for bus {bus_id}: {html_content[:100]}...")
            
            # Parse the tabular data using BeautifulSoup
            try:
                # Parse the HTML
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # Find all h2 elements - these indicate table trip headers
                trip_headers = soup.find_all('h2')
                
                print(f"Found {len(trip_headers)} trip headers for bus {bus_id}")
                
                result = []
                
                # Process each trip section
                for header in trip_headers:
                    # Extract trip ID from header text
                    if "PDX_TRIP" in header.text:
                        trip_id = header.text.split("PDX_TRIP")[-1].strip()
                        print(f"Processing trip {trip_id} for bus {bus_id}")
                        
                        # Find the next table after this header
                        table = header.find_next('table')
                        if table:
                            # Find all rows in the table
                            rows = table.find_all('tr')
                            
                            # The first row contains headers
                            if len(rows) >= 2:  # Need at least header + one data row
                                header_row = rows[0]
                                header_cells = header_row.find_all('th')
                                
                                # Extract header texts
                                headers = []
                                for cell in header_cells:
                                    headers.append(cell.text.strip())
                                
                                # Process each data row
                                for row in rows[1:]:  # Skip the header row
                                    data_cells = row.find_all('td')
                                    
                                    if len(data_cells) >= 3:  # Ensure we have at least some data cells
                                        entry = {}
                                        
                                        # Add the bus ID and trip ID to each record for tracking
                                        entry['vehicle_id'] = str(bus_id)
                                        entry['trip_id'] = trip_id
                                        
                                        # Map each cell value to its corresponding header
                                        for i, cell in enumerate(data_cells):
                                            if i < len(headers):
                                                header = headers[i]
                                                # Only add if header is not empty
                                                if header:
                                                    entry[header] = cell.text.strip()
                                            else:
                                                # Handle extra values without headers
                                                entry[f"column_{i}"] = cell.text.strip()
                                        
                                        # Only add records that have some useful data
                                        if len(entry) > 2:  # More than just the vehicle_id and trip_id
                                            result.append(entry)
                
                self.api_pull_count += 1
                
                # In case no tables were found but we have HTML
                if not result and soup.find('table'):
                    print(f"No trip headers found but tables exist for bus {bus_id}, trying direct table parse")
                    # Direct table parsing as fallback
                    tables = soup.find_all('table')
                    
                    for table_index, table in enumerate(tables):
                        rows = table.find_all('tr')
                        if len(rows) >= 2:
                            header_row = rows[0]
                            header_cells = header_row.find_all('th')
                            headers = [cell.text.strip() for cell in header_cells]
                            
                            for row in rows[1:]:
                                data_cells = row.find_all('td')
                                if len(data_cells) >= 3:
                                    entry = {'vehicle_id': str(bus_id), 'trip_id': f"unknown_{table_index}"}
                                    for i, cell in enumerate(data_cells):
                                        if i < len(headers) and headers[i]:
                                            entry[headers[i]] = cell.text.strip()
                                    
                                    if len(entry) > 2:
                                        result.append(entry)
                
                print(f"Successfully parsed {len(result)} total records across {len(trip_headers) or len(soup.find_all('table'))} trips/tables for bus {bus_id}")
                return result
                
            except Exception as parse_error:
                print(f"Error parsing HTML data for bus {bus_id}: {parse_error}")
                print(f"Raw data sample: {html_content[:200]}")
                self.request_error_count += 1
                return None
            
        except Exception as e:
            print(f"Error fetching data for bus {bus_id}: {e}")
            self.request_error_count += 1
            return None
    
    #Publish a message to Google Cloud Pub/Sub.
    def publish_message(self, data):
        try:
            # Convert the data to JSON
            data_str = json.dumps(data)
            
            # Encode as bytes for Pub/Sub
            data_bytes = data_str.encode("utf-8")
            
            # Publish the message
            future = self.publisher.publish(self.topic_path, data=data_bytes)
            self.pubsub_publish_count += 1
            return future
            
        except Exception as e:
            print(f"Error publishing message: {e}")
            print(f"Message data sample: {str(data)[:100]}...")
            return None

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


def test_single_bus_html(bus_id):
    """
    Test function to process a single bus ID for debugging purposes,
    with focus on HTML structure examination
    """
    print(f"Testing single bus ID: {bus_id} with HTML parsing")
    publisher = BusDataPublisher()
    
    # First test the API connection
    try:
        print(f"Fetching data from API for bus {bus_id}...")
        response = requests.get(f"https://busdata.cs.pdx.edu/api/getStopEvents?vehicle_num={bus_id}")
        print(f"API Response Status: {response.status_code}")
        print(f"API Response Headers: {response.headers}")
        print(f"First 500 characters of response: {response.text[:500]}")
        
        # Parse with BeautifulSoup to examine the structure
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Check basic page structure
        h1_tags = soup.find_all('h1')
        h2_tags = soup.find_all('h2')
        tables = soup.find_all('table')
        
        print(f"\nHTML Structure:")
        print(f"- Title (h1 tags): {len(h1_tags)}")
        for tag in h1_tags[:2]:  # Show up to 2 titles
            print(f"  * {tag.text.strip()}")
            
        print(f"- Trip headers (h2 tags): {len(h2_tags)}")
        for tag in h2_tags[:3]:  # Show up to 3 trip headers
            print(f"  * {tag.text.strip()}")
            
        print(f"- Tables: {len(tables)}")
        
        # Show sample of first table if available
        if tables:
            first_table = tables[0]
            rows = first_table.find_all('tr')
            print(f"\nFirst table has {len(rows)} rows")
            
            # Show headers
            if rows:
                headers = rows[0].find_all('th')
                print(f"Headers ({len(headers)}): {', '.join([h.text.strip() for h in headers[:5]])}...")
                
                # Show first data row
                if len(rows) > 1:
                    cells = rows[1].find_all('td')
                    print(f"First data row ({len(cells)} cells): {', '.join([c.text.strip() for c in cells[:5]])}...")
    
    except Exception as e:
        print(f"Error testing API: {e}")
    
    # Then test the processing
    print("\nTesting full processing for the bus...")
    publisher.process_bus_id(bus_id)
    publisher.print_statistics()


def main():
    try:
        print("Starting Bus Data Publisher...")
        
        # Uncomment to test a single bus with HTML parsing
        #return test_single_bus_html(4202)  # Choose any bus ID that you want to test
        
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
