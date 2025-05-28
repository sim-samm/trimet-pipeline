import io
import logging
import psycopg2

class BusDataLoader():
    def __init__(self, load_df):
        self.load_df = load_df
        self.table_names = ['trip', 'breadcrumb']
        self.logger = logging.getLogger(__name__)
        self.conn = psycopg2.connect(dbname="postgres", user="postgres", host="localhost")
    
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
    
    def transform(self, df):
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