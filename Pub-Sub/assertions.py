import io
import pandas as pd
import logging

class BusDataAsserter:
    def __init__(self, records):
        self.df = pd.DataFrame(records)
        self.total = len(self.df)
        self.logger = logging.getLogger(__name__)
        self.fails = {}

    def composite_non_null(self):
        '''count rows with nulls and drop them'''
        # Transform, Count, Drop
        required_cols = ["EVENT_NO_TRIP", "EVENT_NO_STOP", "OPD_DATE"]
        self.fails["composite_non_null"] = self.df[required_cols].isnull().any(axis=1).sum()
        self.df = self.df.dropna(subset=required_cols)
        # Validate
        try: 
            err_msg = "Nulls remain in required composite columns"
            assert not self.df[required_cols].isnull().any().any(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")
     
    def opdate_match(self):
        col = "OPD_DATE"
        # Transform, Count, Drop
        parsed_dates = pd.to_datetime(
            self.df[col], 
            format="%d%b%Y:%H:%M:%S", 
            errors="coerce"
        )
        self.fails["opdate_match"] = parsed_dates.isna().sum()
        self.df = self.df[parsed_dates.notna()]
        # Validate
        try:
            err_msg = "Some OPD_DATE values do not match expected format."
            assert not pd.to_datetime(self.df[col], format="%d%b%Y:%H:%M:%S", errors="coerce").isna().any(), err_msg
        except AssertionError as e:
             self.logger.warning(f"Failed assertion: {e}")
    
    def time_gap(self):
        '''Validate breadcrumbs have sane ACT_TIME gaps (0–1000s) within each vehicle/trip'''
        def compute_fail_mask():
            grouped = self.df.groupby(["VEHICLE_ID", "EVENT_NO_TRIP"])
            prev_time = grouped["ACT_TIME"].shift(1)
            time_gap = self.df["ACT_TIME"] - prev_time
            return ~(prev_time.isna() | ((time_gap >= 0) & (time_gap <= 1000)))
        
        initial_mask = compute_fail_mask()
        self.fails["time_gap"] = initial_mask.sum()
        self.df.drop(index=self.df.index[initial_mask], inplace=True)
        # Validate after dropping
        try:
            err_msg = "Invalid time gaps remain between consecutive breadcrumbs."
            assert not compute_fail_mask().any(), err_msg
        except AssertionError as e:
             self.logger.warning(f"Failed assertion: {e}")

    def hdop_quality(self):
        '''Drop rows where GPS_HDOP is not a number or ≥ 3'''
        #Transform, Count, Drop
        invalid_mask = self.df["GPS_HDOP"].isnull() | (self.df["GPS_HDOP"] >= 3)
        self.fails["hdop_quality"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Invalid HDOP values remain (non-numeric or ≥ 3)"
            assert self.df["GPS_HDOP"].lt(3).all(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")
    
    def speed(self):
        #Calculate Speed
        self.df['OPD_DATE'] = pd.to_datetime(self.df['OPD_DATE'], format='%d%b%Y:%H:%M:%S')
        self.df['TIMESTAMP'] = self.df['OPD_DATE'] + pd.to_timedelta(self.df['ACT_TIME'], unit='s')
        self.df['dMETERS'] = self.df.groupby('EVENT_NO_TRIP', observed=True)['METERS'].diff()
        self.df['dTIMESTAMP'] = self.df.groupby('EVENT_NO_TRIP', observed=True)['TIMESTAMP'].diff().dt.total_seconds()
        self.df['SPEED'] = self.df['dMETERS'] / self.df['dTIMESTAMP']
        self.df.drop(["dMETERS", "dTIMESTAMP"], axis=1, inplace=True)
        # Drop Rows
        MAX_SPEED = 85  # mph
        speed_limit_mask = (self.df['SPEED'] * 2.2369362921) > MAX_SPEED
        self.df.drop(index=self.df[speed_limit_mask].index, inplace=True)
        self.fails["speed"] = speed_limit_mask.sum()
        # Validate
        try:
            err_msg = "Invalid speeds over 85 mph remain."
            assert not ((self.df['SPEED'] * 2.2369362921) > MAX_SPEED).any(), err_msg
        except AssertionError as e:
             self.logger.warning(f"Failed assertion: {e}")
    
    def vehicle_ids_valid(self):
        '''Check VEHICLE_IDs allowed range (2901–99222)'''
        # Transform, Count, Drop
        invalid_mask = (
            self.df["VEHICLE_ID"].isnull() | 
            (self.df["VEHICLE_ID"] < 2901) | 
            (self.df["VEHICLE_ID"] > 99222)
        )
        self.fails["vehicle_ids_valid"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Invalid or out-of-range VEHICLE_IDs remain."
            assert self.df["VEHICLE_ID"].between(2901, 99222).all(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")
    
    def act_time_valid(self):
        '''Drop rows where ACT_TIME is not a number or not within a two days'''
        #Transfrom, Count, Drop
        invalid_mask = self.df["ACT_TIME"].isnull() | \
                    (self.df["ACT_TIME"] < 0) | \
                    (self.df["ACT_TIME"] > 172800)
        self.fails["act_time_valid"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Invalid ACT_TIME values remain (non-numeric or out of [0, 172800])"
            assert self.df["ACT_TIME"].between(0, 172800, inclusive="both").all(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")

    def verify_coordinates_within_portland(self):
        '''Drop rows where GPS coordinates are out of Portland range'''
        # Portland Coordinates
        MIN_LATITUDE = 45.0
        MAX_LATITUDE = 46.0
        MIN_LONGITUDE = -123.0
        MAX_LONGITUDE = -122.0
        #Transform, Count, Drop
        invalid_mask = (self.df["GPS_LATITUDE"].isnull()) | \
                    (self.df["GPS_LONGITUDE"].isnull()) | \
                    (self.df["GPS_LATITUDE"] < MIN_LATITUDE) | \
                    (self.df["GPS_LATITUDE"] > MAX_LATITUDE) | \
                    (self.df["GPS_LONGITUDE"] < MIN_LONGITUDE) | \
                    (self.df["GPS_LONGITUDE"] > MAX_LONGITUDE)
        self.fails["coordinates_within_portland"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Invalid GPS coordinates remain (outside Portland range)"
            assert self.df["GPS_LATITUDE"].between(MIN_LATITUDE, MAX_LATITUDE).all(), err_msg
            assert self.df["GPS_LONGITUDE"].between(MIN_LONGITUDE, MAX_LONGITUDE).all(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")
    
    def verify_event_no_stop_non_negative(self):
        '''Drop rows where EVENT_NO_STOP values are negative'''
        # Transform, Count, Drop
        invalid_mask = (self.df["EVENT_NO_STOP"].isnull()) | (self.df["EVENT_NO_STOP"] < 0)
        self.fails["event_no_stop_non_negative"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Negative or invalid EVENT_NO_STOP values remain"
            assert (self.df["EVENT_NO_STOP"] >= 0).all(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")
    
    def verify_meters_increase_with_time(self):
        '''Verify meters increase over time between consecutive breadcrumbs for each vehicle and trip'''
        # Transform, Count, Drop
        grouped = self.df.groupby(['VEHICLE_ID', 'TRIP_NUMBER'])
        prev_time = grouped['ACT_TIME'].shift(1)
        prev_meters = grouped['METERS'].shift(1)
        invalid_mask = (self.df['ACT_TIME'] > prev_time) & (self.df['METERS'] < prev_meters)
        self.fails["meters_increase_with_time"] = invalid_mask.sum()
        self.df = self.df[~invalid_mask]
        # Validate
        try:
            err_msg = "Meters did not increase with time for some breadcrumbs"
            assert not invalid_mask.any(), err_msg
        except AssertionError as e:
            self.logger.warning(f"Failed assertion: {e}")

    def export_stringio(self):
        csv = self.df.to_csv(index=False)
        return io.StringIO(csv)  # returns file-like stream

    def clear(self):
        del self.df
        self.fails.clear()
    
    def log_results(self):
        self.logger.info(f"{' Records Removed by Assertion ':=^60}")
        total_removed = 0
        for rule, count in self.fails.items():
            percent = (count / self.total) * 100
            self.logger.info(f"{rule}: {count} removed ({percent:.2f}%)")
            total_removed += count
        total_percent = (total_removed / self.total) * 100
        self.logger.info(f"TOTAL REMOVED: {total_removed} / {self.total} ({total_percent:.2f}%)")
    
    def run_asserts(self):
            self.composite_non_null()
            self.opdate_match()
            self.time_gap()
            self.hdop_quality()
            self.speed()
            self.vehicle_ids_valid()
            self.act_time_valid()
            self.verify_coordinates_within_portland()
            self.verify_event_no_stop_non_negative()
            self.log_results() #log results