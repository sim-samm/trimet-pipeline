# this program loads Census ACS data using basic, slow INSERTs 
# run it with -h to see the command line options

import time
import psycopg2
import argparse
import re
import csv
import io
import json
from datetime import datetime, timedelta
from itertools import tee


DBname = "postgres"
DBuser = "postgres"
DBpwd = "YOUR_DB_PASSWORD"   # insert your postgres db password here
TripTable = 'trip'
BreadCrumbTable = 'breadcrumb'
Datafile = "filedoesnotexist"  # name of the data file to be loaded

def initialize():
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--datafile", required=True)
    parser.add_argument("-c", "--createtable", action="store_true")
    args = parser.parse_args()

    global Datafile
    Datafile = args.datafile

# read the input data file into a list of row strings
def readdata(fname):
    print(f"readdata: reading from File: {fname}")
    with open(fname, mode="r") as fil:
        dr = csv.DictReader(fil)
        
        rowlist = []
        for row in dr:
            rowlist.append(row)

    return rowlist

# connect to the database
def dbconnect():
    connection = psycopg2.connect(
        host="localhost",
        database=DBname,
        user=DBuser,
        password=DBpwd,
    )
    return connection

def copy_load_json(conn, json_file):
    print(f"Loading JSON data from {json_file}")

    with open(json_file, 'r') as f:
        rowlist = json.load(f)

    print(f"Using COPY to load {len(rowlist)} rows")
    start = time.perf_counter()

    trip_stream = io.StringIO()
    crumb_stream = io.StringIO()
    seen_trips = set()

    prev = None             # previous crumb
    first_in_trip = False   # first crumb in trip flag
    first_crumb = None      # the first crumb in the trip

    for curr in rowlist:
        trip_id = curr['EVENT_NO_TRIP']

        # Check if new trip, if so flag and add to trip set
        if trip_id not in seen_trips:
            first_in_trip = True
            seen_trips.add(trip_id)
            trip_stream.write('\t'.join(map(str, [
                curr['EVENT_NO_TRIP'],
                curr['EVENT_NO_STOP'],
                curr['VEHICLE_ID'],
                transform_service_key(curr),
                "Out"
            ])) + '\n')

        #Calculate speed if not first trip (handles two trips in a row)
        if prev and not first_in_trip:
            speed = transform_speed(prev, curr)
        else:
            speed = 0

        # If pending first crumb, write before current crumb
        if first_crumb:
            crumb_stream.write('\t'.join(map(str, [
                convert_trimet_time(first_crumb),
                first_crumb['GPS_LATITUDE'],
                first_crumb['GPS_LONGITUDE'],
                speed,
                first_crumb['EVENT_NO_TRIP']
            ])) + '\n')
            first_crumb = None  # Clear first crumb

        # Save current crumb if first in trip, otherwise write it
        if first_in_trip: 
            first_crumb = curr
        else:
            crumb_stream.write('\t'.join(map(str, [
                convert_trimet_time(curr),
                curr['GPS_LATITUDE'],
                curr['GPS_LONGITUDE'],
                speed,
                curr['EVENT_NO_TRIP']
            ])) + '\n')

        # Update references and first in trip flag
        prev = curr
        first_in_trip = False

    # Rewind streams
    trip_stream.seek(0)
    crumb_stream.seek(0)

    try:
        with conn.cursor() as cursor:
            cursor.copy_from(trip_stream, TripTable, sep='\t', null='')
            cursor.copy_from(crumb_stream, BreadCrumbTable, sep='\t', null='')
            conn.commit()
        print("Data loaded successfully.")
    except Exception as e:
        print("Error during copy:", e)

    elapsed = time.perf_counter() - start
    print(f'COPY complete. Elapsed Time: {elapsed:0.4f} seconds')


def convert_trimet_time(row):
    date = datetime.strptime(row['OPD_DATE'], '%d%b%Y:%H:%M:%S')
    time_delta = timedelta(seconds=int(row['ACT_TIME']))
    timestamp = date + time_delta
    return timestamp.strftime('%Y-%m-%d %H:%M:%S')

def transform_speed(prev, curr):
    if prev and curr and \
    curr['ACT_TIME'] != prev['ACT_TIME'] and \
    curr['EVENT_NO_TRIP'] == prev['EVENT_NO_TRIP']:
        return (curr['METERS'] - prev['METERS']) / (curr['ACT_TIME'] - prev['ACT_TIME'])
    return 0

def transform_service_key(curr):
    day_of_week = datetime.strptime(curr['OPD_DATE'], "%d%b%Y:%H:%M:%S").weekday()
    return ("Weekday" if day_of_week < 5 else
            "Saturday" if day_of_week == 5 else
            "Sunday")

def main():
    initialize()
    conn = dbconnect()
    # rlis = readdata(Datafile)

    copy_load_json(conn, Datafile)

if __name__ == "__main__":
    main()



