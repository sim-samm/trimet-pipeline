import io
import logging
import psycopg2
import pandas as pd
from datetime import datetime, timedelta
from pyproj import Transformer

class BusDataLoader():
    def __init__(self, load_df, base_date="2023-01-01"):
        self.load_df = pd.DataFrame(load_df)
        self.table_names = ['trip', 'breadcrumb']
        self.logger = logging.getLogger(__name__)
        self.conn = psycopg2.connect(dbname="postgres", user="postgres", host="localhost")
        self.base_date = datetime.strptime(base_date, "%Y-%m-%d")
        self.transformer = Transformer.from_crs("EPSG:2913", "EPSG:4326", always_xy=True)
    
    def create_schema(self, drop_existing=True, prefix=""):
        for i in range(len(self.table_names)):
            self.table_names[i] = f"{prefix}{self.table_names[i]}"
        trip_table = f"{self.table_names[0]}"
        breadcrumb_table = f"{self.table_names[1]}"
        
        with self.conn.cursor() as cursor:
            if drop_existing:
                cursor.execute(f"""
                    DROP TABLE IF EXISTS {breadcrumb_table} CASCADE;
                    DROP TABLE IF EXISTS {trip_table} CASCADE;
                    -- DROP TYPE IF EXISTS service_type CASCADE;
                    -- DROP TYPE IF EXISTS tripdir_type CASCADE;
                """)

            cursor.execute(f"""
                -- CREATE TYPE service_type AS ENUM ('Weekday', 'Saturday', 'Sunday');
                -- CREATE TYPE tripdir_type AS ENUM ('Out', 'Back');

                CREATE TABLE {trip_table} (
                    trip_id INTEGER,
                    route_id INTEGER,
                    vehicle_id INTEGER,
                    service_key service_type,
                    direction tripdir_type,
                    PRIMARY KEY (trip_id)
                );

                CREATE TABLE {breadcrumb_table} (
                    tstamp TIMESTAMP,
                    latitude FLOAT,
                    longitude FLOAT,
                    speed FLOAT,
                    trip_id INTEGER
                );
            """)
            self.conn.commit()
    
    def transform_stops(self, df):
        # --- Mapping functions ---
        # Map service_key: 'W'->Weekday, 'S'->Saturday, 'U'->Sunday, Waiting on more data for this
        service_map = {'W': 'Weekday', 'S': 'Saturday', 'U': 'Sunday'}
        df['service_key'] = df['service_key'].map(service_map)
        
        # Map direction: '0' -> Out, '1' -> Back
        direction_map = {'0': 'Out', '1': 'Back'}
        df['direction'] = df['direction'].map(direction_map)
        
        # --- Trip Table Construction ---
        trip_df = df[['train', 'route_number', 'vehicle_number', 'service_key', 'direction']].copy()
        # Rename columns as per our target schema
        trip_df = trip_df.rename(columns={
            'train': 'trip_id',
            'route_number': 'route_id',
            'vehicle_number': 'vehicle_id'
        })
        # Ensure numeric types where needed
        trip_df['trip_id'] = trip_df['trip_id'].astype(int)
        trip_df['route_id'] = trip_df['route_id'].astype(int)
        trip_df['vehicle_id'] = trip_df['vehicle_id'].astype(int)
        # Drop duplicates if needed
        trip_df = trip_df.drop_duplicates(subset=['trip_id'])
        
        # --- BreadCrumb Table Construction ---
        breadcrumb_df = df[['arrive_time', 'x_coordinate', 'y_coordinate', 'maximum_speed', 'train']].copy()
        # Convert arrive_time (seconds after midnight) to a full timestamp
        breadcrumb_df['tstamp'] = breadcrumb_df['arrive_time'].apply(
            lambda s: self.base_date + timedelta(seconds=float(s))
        )
        
        # Convert projected coordinates to latitude/longitude using pyproj transformer
        # We assume x_coordinate and y_coordinate are strings representing numbers.
        def convert_coords(row):
            # Extract and convert coordinates to float
            x = float(row['x_coordinate'])
            y = float(row['y_coordinate'])
            # pyproj transformer expects x, y → longitude, latitude
            lon, lat = self.transformer.transform(x, y)
            return pd.Series({'longitude': lon, 'latitude': lat})
        
        coords = breadcrumb_df.apply(convert_coords, axis=1)
        breadcrumb_df = pd.concat([breadcrumb_df, coords], axis=1)
        
        # Use maximum_speed as speed (ensure float conversion)
        breadcrumb_df['speed'] = breadcrumb_df['maximum_speed'].astype(float)
        # Rename 'train' to 'trip_id'
        breadcrumb_df = breadcrumb_df.rename(columns={'train': 'trip_id'})
        breadcrumb_df['trip_id'] = breadcrumb_df['trip_id'].astype(int)
        
        # Select and reorder columns for final breadcrumb table
        breadcrumb_df = breadcrumb_df[['tstamp', 'latitude', 'longitude', 'speed', 'trip_id']]
        
        return trip_df, breadcrumb_df
    
    def transform_data(self, df):
        # Handle day of the week and trip direction
        df['service_key'] = df['OPD_DATE'].dt.dayofweek.map(
            lambda x: 'Weekday' if x < 5 else 'Saturday' if x == 5 else 'Sunday'
        )
        df['trip_dir'] = 'Out'

        #Create trip table
        trip_df = df[['EVENT_NO_TRIP', 'EVENT_NO_STOP', 'VEHICLE_ID', 'service_key', 'trip_dir']] \
            .drop_duplicates(subset=['EVENT_NO_TRIP']) \
            .rename(columns={
                'EVENT_NO_TRIP': 'trip_id',
                'EVENT_NO_STOP': 'route_id',
                'VEHICLE_ID': 'vehicle_id',
                'service_key': 'service_key',
                'trip_dir': 'direction'
            })

        #Create bread crum table
        breadcrumb_df = df[['TIMESTAMP', 'GPS_LATITUDE', 'GPS_LONGITUDE', 'SPEED', 'EVENT_NO_TRIP']] \
            .rename(columns={
                'TIMESTAMP': 'tstamp',
                'GPS_LATITUDE': 'latitude',
                'GPS_LONGITUDE': 'longitude',
                'SPEED': 'speed',
                'EVENT_NO_TRIP': 'trip_id'
            })

        return trip_df, breadcrumb_df

    def transform(self, df):
        if "VEHICLE_ID" in df.columns:
            try:
                return self.transform_data(df)
            except Exception as e:
                self.logger.debug(f"transform_data failed: {e}")
        else:
            try:
                return self.transform_stops(df)
            except Exception as e:
                self.logger.debug(f"transform_stops failed: {e}")

    def to_stringio(self, df):
        csv = df.to_csv(index=False, header=False)
        buffer = io.StringIO(csv) 
        buffer.seek(0)
        return buffer
    
    def log_table_counts(self):
        cursor = self.conn.cursor()
        self.logger.info(f"{' Records Loaded to Database ':=^60}")
        for table_name in self.table_names:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                count = cursor.fetchone()[0]
                self.logger.info(f"Table '{table_name}' contains {count} rows.")
            except Exception as e:
                self.logger.warning(f"Could not fetch row count for {table_name}: {e}")
    
    def copy_load(self):
        cursor = self.conn.cursor()
        tables = self.transform(self.load_df)
        
        for table_df, table_name in zip(tables, self.table_names):
            try:
                buff = self.to_stringio(table_df)
                cursor.copy_from(
                    file=buff,
                    table=table_name,
                    sep=',',
                    null='',  # Define how to represent NULLs
                    columns=list(table_df.columns)  # Safer than relying on order
                )
                self.conn.commit()
            except Exception as e:
                self.logger.warning(f"Copy to db failed for {table_name}: {e}")
                self.conn.rollback()
        self.log_table_counts()