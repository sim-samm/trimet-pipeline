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
    gap = bc["ACT_TIME"] - prev["ACT_TIME"]
    return 1 <= gap <= 35

def hdop_quality(bc):
    # ensure that 95% of all breadcrumbs hdop is less than 3
    return float(bc.get("GPS_HDOP", float('inf'))) < 3

def speed(bc, prev):
    if prev is None:
        return True
    
    MAX_SPEED = 65 # mph

    # remove outliers of speed distribution
    delta_m = bc["METERS"] - prev["METERS"]
    delta_t = bc["ACT_TIME"] - prev["ACT_TIME"]
    speed_m_s = delta_m / delta_t       # meters per second
    # speed_kmh = speed_m_s * 3.6         # kilometers per hour
    speed_mph = speed_m_s * 2.2369362921 # miles per hour

    return 0 <= speed_mph <= MAX_SPEED

def main(input_file, output_file):
    with open(input_file, 'r') as file:
        breadcrumbs = json.load(file)

    valid = []
    prev = None

    for bc in breadcrumbs:
        if (
            composite_non_null(bc) and
            opdate_match(bc) and
            time_gap(bc,prev) and
            hdop_quality(bc) and
            speed(bc,prev)
        ):
            valid.append(bc)
        
        prev = bc

    with open(output_file, 'w') as file:
        json.dump(valid, file, indent=2)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python Jonah_Assertions.py <input.json> <output.json>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])