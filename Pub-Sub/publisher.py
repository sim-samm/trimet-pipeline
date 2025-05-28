import json
import logging
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from google.cloud import pubsub_v1
from concurrent.futures import as_completed

class BusDataFetcher:
    def __init__(self, bus_ids, url, topic_path):
        self.topic_path = topic_path
        self.publisher = pubsub_v1.PublisherClient()
        self.url = url
        self.bus_ids = bus_ids
        self.future_list =[]
        self.session = requests.Session()
        self.record_counts = {"received": 0, "not_received": 0, "published_records": 0}
        self.logger = logging.getLogger(__name__) # magic
    
    def fetch(self, bus_id):
        try:
            url = self.url + str(bus_id)
            resp = self.session.get(url=url)
            if not resp.ok:
                raise Exception(f"Bad response: {resp.status_code} {resp.reason}")
            return resp
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Network error requesting bus {bus_id}: {e}")
        except Exception as e:
            self.logger.debug(f"Error requesting bus {bus_id}: {e}")

    def parse(self):
        pass # ovewritten by base class

    def publish(self, bus_records):
        for record in bus_records:
            message = json.dumps(record).encode("utf-8")
            future = self.publisher.publish(self.topic_path, message)
            self.future_list.append(future)
            self.record_counts["published_records"] += 1
    
    def log_results(self):
        total_buses = len(self.bus_ids)
        received = self.record_counts.get("received", 0)
        for status, count in self.record_counts.items():
            self.logger.info(f"{status.capitalize().replace('_', ' ')}: {count}")
        self.logger.info(f"Total Buses Processed: {total_buses}")
        if total_buses > 0:
            percent_received = received / total_buses * 100
            self.logger.info(f"Percentage Received: {percent_received:.2f}%")
        else:
            self.logger.info("Percentage Received: N/A (no buses)")
    
    def fetch_all(self):
        try:
            for bus_id in self.bus_ids:
                resp = self.fetch(bus_id)
                if resp is not None:
                    bus_records = self.parse(resp)
                    self.publish(bus_records)
                    self.record_counts["received"] += 1
                else:
                    self.record_counts["not_received"] += 1
            for future in as_completed(self.future_list):
                future.result()  # may raise an exception
        except Exception as e:
            self.logger.warning(f"Future publish failed: {e}")
        self.log_results()

class BreadcrumbsFetcher(BusDataFetcher):
    def __init__(self, bus_ids, url, topic_path):
        super().__init__(bus_ids, url, topic_path)
    
    def parse(self, resp):
        return resp.json()

class StopEventsFetcher(BusDataFetcher):
    def __init__(self, bus_ids, url, topic_path):
        super().__init__(bus_ids, url, topic_path)
    
    def parse(self, resp):
        soup = BeautifulSoup(resp.text, 'html.parser')
        tables = soup.find_all('table')
        
        all_data = []
        for table in tables:
            headers = [th.get_text(strip=True) for th in table.find_all('th')]
            for tr in table.find_all('tr')[1:]: #skips header
                cells = [td.get_text(strip=True) for td in tr.find_all('td')] 
                if len(cells) == len(headers):
                    row_dict = dict(zip(headers, cells))
                    all_data.append(row_dict)
        return all_data       

def fetch_all(fetchers):
    for fetcher in fetchers:
        fetcher.logger.info(f"{' Fetching ' + fetcher.__class__.__name__ + ' ':=^60}")
        try:
            fetcher.fetch_all()
        except Exception as e:
            fetcher.logger.debug(f"Error Processing {fetcher.__class__.__name__}: {e}")

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,  # Capture level
        format='%(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler("publisher.log"),
            logging.StreamHandler()  # Optional: print to console too
        ]
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING) #less urlib info

    
    # Initialize endpoint informaiton and fetcher objects
    bus_ids = [2901, 2914, 2922, 2938, 3009, 3010, 3016, 3018, 3019, 3021, 3023, 3031, 3032, 3033, 3034, 3038, 3042, 3045, 3102, 3104, 3108, 3112, 3113, 3117, 3118, 3123, 3124, 3125, 3127, 3130, 3134, 3139, 3140, 3143, 3145, 3153, 3157, 3160, 3163, 3202, 3203, 3206, 3209, 3210, 3220, 3224, 3225, 3229, 3233, 3234, 3240, 3241, 3242, 3243, 3245, 3246, 3248, 3249, 3251, 3257, 3261, 3262, 3264, 3268, 3305, 3314, 3321, 3404, 3409, 3410, 3415, 3416, 3419, 3501, 3502, 3504, 3505, 3506, 3507, 3509, 3511, 3513, 3514, 3516, 3519, 3523, 3524, 3533, 3535, 3537, 3542, 3543, 3544, 3545, 3546, 3547, 3553, 3559, 3566, 3567, 3569, 3572, 3576, 3602, 3606, 3608, 3610, 3620, 3622, 3625, 3630, 3634, 3640, 3644, 3648, 3702, 3707, 3715, 3716, 3719, 3721, 3724, 3725, 3727, 3731, 3732, 3734, 3737, 3745, 3747, 3748, 3750, 3802, 3805, 3907, 3913, 3917, 3918, 3919, 3920, 3921, 3930, 3931, 3932, 3935, 3936, 3938, 3941, 3942, 3943, 3949, 3957, 3960, 3961, 3964, 4002, 4004, 4005, 4007, 4012, 4013, 4014, 4017, 4019, 4026, 4031, 4034, 4035, 4037, 4038, 4039, 4041, 4042, 4049, 4051, 4057, 4058, 4060, 4062, 4064, 4071, 4201, 4202, 4204, 4207, 4216, 4218, 4227, 4231, 4234, 4235, 4237, 4302, 4513, 4516, 4519, 4520, 4521, 4531, 99222]
    urls = {
        "breadcrumbs": "https://busdata.cs.pdx.edu/api/getBreadCrumbs?vehicle_id=",
        "stopevents": "https://busdata.cs.pdx.edu/api/getStopEvents?vehicle_num="
    }
    topic_paths = {
        "breadcrumbs": "projects/cs510-trimet-query-crew/topics/bus-data",
        "stopevents": "projects/cs510-trimet-query-crew/topics/bus-stops"
    }
    fetchers = [
        BreadcrumbsFetcher(bus_ids, urls["breadcrumbs"], topic_paths["breadcrumbs"]),
        StopEventsFetcher(bus_ids, urls["stopevents"], topic_paths["stopevents"])
    ]

    #Start the fetching and pubhlishing
    start = datetime.now()
    fetch_all(fetchers)
    end = datetime.now()
    logging.info(f"{' Total Time Elapsed ':=^60}")
    logging.info(f"Fetched and Publshed in: {end - start}")