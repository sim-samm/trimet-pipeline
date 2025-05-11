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
TripTable = 'Trip'
BreadCrumbTable = 'BreadCrumb'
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
        rowlist = json.load(f)  # assumes list of dicts

    print(f"Using COPY to load {len(rowlist)} rows")
    start = time.perf_counter()

    trip_stream = io.StringIO()
    crumb_stream = io.StringIO()

    p, c = tee(iter(rowlist))
    next(c, None)

    first_row = next(p, None)
    second_row = next(c, None)

    row_one_two_speed = transform_speed(first_row, second_row)
    trip_stream.write('\t'.join(map(str, 
                                        [
                                            first_row['EVENT_NO_TRIP'],
                                            first_row['EVENT_NO_STOP'],
                                            first_row['VEHICLE_ID'],
                                            transform_service_key(first_row),
                                            1 #direction defaulted as "forward"
                                        ]
                                        )) + '\n')
        
    crumb_stream.write('\t'.join(map(str, 
                                        [
                                            convert_trimet_time(first_row),
                                            first_row['GPS_LATITUDE'],
                                            first_row['GPS_LONGITUDE'],
                                            row_one_two_speed,
                                            first_row['EVENT_NO_TRIP']
                                        ]
                                        )) + '\n')
    
    trip_stream.write('\t'.join(map(str, 
                                        [
                                            second_row['EVENT_NO_TRIP'],
                                            second_row['EVENT_NO_STOP'],
                                            second_row['VEHICLE_ID'],
                                            transform_service_key(second_row),
                                            1 #direction defaulted as "forward"
                                        ]
                                        )) + '\n')
        
    crumb_stream.write('\t'.join(map(str, 
                                        [
                                            convert_trimet_time(second_row),
                                            second_row['GPS_LATITUDE'],
                                            second_row['GPS_LONGITUDE'],
                                            row_one_two_speed,
                                            second_row['EVENT_NO_TRIP']
                                        ]
                                        )) + '\n')

    for prev, curr in zip(p, c):

        trip_stream.write('\t'.join(map(str, 
                                        [
                                            curr['EVENT_NO_TRIP'],
                                            curr['EVENT_NO_STOP'],
                                            curr['VEHICLE_ID'],
                                            transform_service_key(curr),
                                            1 #direction defaulted as "forward"
                                        ]
                                        )) + '\n')
        
        crumb_stream.write('\t'.join(map(str, 
                                         [
                                             convert_trimet_time(curr),
                                             curr['GPS_LATITUDE'],
                                             curr['GPS_LONGITUDE'],
                                             transform_speed(prev, curr),
                                             curr['EVENT_NO_TRIP']
                                         ]
                                         )) + '\n')

    trip_stream.seek(0)
    crumb_stream.seek(0)

    with conn.cursor() as cursor:
        cursor.copy_from(trip_stream, TripTable, sep='\t', null='')
        cursor.copy_from(crumb_stream, BreadCrumbTable, sep='\t', null='')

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
    day_of_week = datetime.datetime.strptime(curr['OPD_DATE'], "%d%b%Y:%H:%M:%S").weekday()
    return ("Weekday" if day_of_week < 5 else
            "Saturday" if day_of_week == 5 else
            "Sunday")

def main():
    initialize()
    conn = dbconnect()
    rlis = readdata(Datafile)

    copy_load_json(conn, rlis)

if __name__ == "__main__":
    main()



