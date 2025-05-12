import json 
import sys
from datetime import datetime

"""
    "EVENT_NO_TRIP":219670971,
    "EVENT_NO_STOP":219670987,
    "OPD_DATE":"14DEC2022:00:00:00",
    "VEHICLE_ID":3233,
    "METERS":162761,
    "ACT_TIME":38710,
    "GPS_LONGITUDE":-122.867648,
    "GPS_LATITUDE":45.494198,
    "GPS_SATELLITES":12.0,
    "GPS_HDOP":0.7
  """

def composite_non_null(bc):
    # ensure that each (even_no_trip, event_no_stop, opd_date) is not null
    return (
        bc.get("EVENT_NO_TRIP") is not None and
        bc.get("EVENT_NO_STOP") is not None and
        bool(bc.get("OPD_DATE"))
    )

def opdate_match(bc):
    # ensure that opd_date matches expected format "14DEC2022:00:00:00" 
    try:
        datetime.strptime(bc["OPD_DATE"], "%d%b%Y:%H:%M:%S")
        return True
    except Exception:
        return False

def time_gap(bc, prev):
    # Median time gap between consecutive breadcrumbs act_time between 1-35 seconds
    if prev is None:
        return True
    
    if (bc.get("VEHICLE_ID") != prev.get("VEHICLE_ID")):
        return True

    if prev is None:
        return True

    gap = bc["ACT_TIME"] - prev["ACT_TIME"]
    return 1 <= gap <= 35

def hdop_quality(bc):
    # ensure that 95% of all breadcrumbs hdop is less than 3
    hdop_value = bc.get("GPS_HDOP")
    if hdop_value is None:
        return False  # If HDOP is missing, consider it invalid
    
    try:
        return float(hdop_value) < 3
    except (ValueError, TypeError):
        return False  # If HDOP can't be converted to float, consider it invalid

def speed(bc, prev):
    if prev is None:
        return True
    
    MAX_SPEED = 85 # mph

    # remove outliers of speed distribution
    delta_m = bc["METERS"] - prev["METERS"]
    delta_t = bc["ACT_TIME"] - prev["ACT_TIME"]
    speed_m_s = delta_m / delta_t       # meters per second
    # speed_kmh = speed_m_s * 3.6         # kilometers per hour
    speed_mph = speed_m_s * 2.2369362921 # miles per hour

    return 0 <= speed_mph <= MAX_SPEED

# Chris's assertions

# Verifying vehicle IDs are positive and within our range of assigned buses
def verify_vehicle_ids(breadcrumb):
    if 'VEHICLE_ID' not in breadcrumb:
        return False
    
    vehicle_id = breadcrumb['VEHICLE_ID']
    
    if not isinstance(vehicle_id, (int, float)):
        try:
            vehicle_id = int(vehicle_id)
        except (ValueError, TypeError):
            return False
    
    # Our range of assigned buses is 2901-99222
    if vehicle_id < 2901 or vehicle_id > 99222:
        return False
    
    return True

#Verifying that the act_time is within a day (0-86400 seconds)
# and that it is a valid number
def verify_act_time_within_day(breadcrumb):
    if 'ACT_TIME' not in breadcrumb:
        return False
    
    act_time = breadcrumb['ACT_TIME']
    
    if not isinstance(act_time, (int, float)):
        try:
            act_time = int(act_time)
        except (ValueError, TypeError):
            return False
    
    if act_time < 0 or act_time > 86400:
        return False
    
    return True

# Self explanatory name. I have a pretty wide range for lat/lon 
def verify_coordinates_within_portland(breadcrumb):
    if 'GPS_LATITUDE' not in breadcrumb or 'GPS_LONGITUDE' not in breadcrumb:
        return False
    
    MIN_LATITUDE = 45.0
    MAX_LATITUDE = 46.0
    MIN_LONGITUDE = -123.0
    MAX_LONGITUDE = -122.0
    
    lat = breadcrumb['GPS_LATITUDE']
    lon = breadcrumb['GPS_LONGITUDE']
    
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        try:
            lat = float(lat)
            lon = float(lon)
        except (ValueError, TypeError):
            return False
    
    if (lat < MIN_LATITUDE or lat > MAX_LATITUDE or 
        lon < MIN_LONGITUDE or lon > MAX_LONGITUDE):
        return False
    
    return True

# Verifying that EVENT_NO_STOP values are non-negative
def verify_event_no_stop_non_negative(breadcrumb):
    if 'EVENT_NO_STOP' not in breadcrumb:
        return False
    
    event_no_stop = breadcrumb['EVENT_NO_STOP']
    
    if not isinstance(event_no_stop, (int, float)):
        try:
            event_no_stop = int(event_no_stop)
        except (ValueError, TypeError):
            return False
    
    if event_no_stop < 0:
        return False
    
    return True

# Verify meters are increasing over time between consecutive breadcrumbs
def verify_meters_increase_with_time(current_breadcrumb, previous_breadcrumb):
    # If there's no previous breadcrumb, we can't make a comparison
    if not previous_breadcrumb:
        return True
        
    # Check if essential fields are present in both breadcrumbs
    required_fields = ['VEHICLE_ID', 'OPD_DATE', 'ACT_TIME', 'METERS']
    for field in required_fields:
        if field not in current_breadcrumb or field not in previous_breadcrumb:
            return False
            
    # Only compare breadcrumbs from the same vehicle on the same date
    if (current_breadcrumb['VEHICLE_ID'] != previous_breadcrumb['VEHICLE_ID'] or
        current_breadcrumb['OPD_DATE'] != previous_breadcrumb['OPD_DATE']):
        return True
        
    # Extract the time and meters data
    try:
        curr_time = float(current_breadcrumb['ACT_TIME'])
        prev_time = float(previous_breadcrumb['ACT_TIME'])
        curr_meters = float(current_breadcrumb['METERS'])
        prev_meters = float(previous_breadcrumb['METERS'])
    except (ValueError, TypeError):
        return False
    
    # If time increases but meters decrease, that's an anomaly
    if curr_time > prev_time and curr_meters < prev_meters:
        return False
    
    return True



def main(input_file, output_file):
    processed = 0
    rejected = 0
    with open(input_file, 'r') as infile, open(output_file, 'w') as outfile:
        breadcrumbs = json.load(infile)

        outfile.write('[\n')
        prev = None
        first = True

        for bc in breadcrumbs:
            processed += 1
            if (
                composite_non_null(bc) and
                opdate_match(bc) and
                time_gap(bc, prev) and
                hdop_quality(bc) and
                speed(bc, prev) and
                verify_vehicle_ids(bc) and
                verify_act_time_within_day(bc) and
                verify_coordinates_within_portland(bc) and
                verify_event_no_stop_non_negative(bc) and
                verify_meters_increase_with_time(bc, prev)
            ):
                if not first:
                    outfile.write(',\n')
                outfile.write(json.dumps(bc)) #print record on own line
                first = False
            else:
                rejected += 1

            prev = bc

        outfile.write('\n]\n')
        print("Processed: ", processed)
        print("Rejected: ", rejected)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python Jonah_Assertions.py <input.json> <output.json>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
