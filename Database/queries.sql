-- 1. How many breadcrumb reading events occurred on January 1, 2023?
SELECT COUNT(*) AS num_breadcrumbs
FROM breadcrumb
WHERE tstamp::date = '2023-01-01';

-- 2. How many breadcrumb reading events occurred on January 2, 2023?
SELECT COUNT(*) AS num_breadcrumbs
FROM breadcrumb
WHERE tstamp::date = '2023-01-02';

-- 3. Average breadcrumb readings per day of the week
SELECT
    TO_CHAR(tstamp, 'Day') AS day_of_week,
    COUNT(*) / COUNT(DISTINCT tstamp::date) AS avg_readings
FROM breadcrumb
GROUP BY day_of_week
ORDER BY avg_readings DESC;

-- 4. trips on I-205 between SE Division and SE Powell on Jan 1, 2023
-- Bounding box: lat: 45.497805 to 45.504025 long: -122.566576 to -122.563187
SELECT DISTINCT trip_id
FROM breadcrumb
WHERE tstamp::date = '2023-01-01'
  AND latitude BETWEEN 45.497805 AND 45.504025
  AND longitude BETWEEN -122.566576 AND -122.563187
LIMIT 5;

SELECT count(DISTINCT trip_id)
FROM breadcrumb
WHERE tstamp::date = '2023-01-01'
  AND latitude BETWEEN 45.497805 AND 45.504025
  AND longitude BETWEEN -122.566576 AND -122.563187;

--  5. All breadcrumbs on US-26 during specified times on Mondays and Sundays
-- Bounding box: lat: 45.506022 to 45.516636 long: -122.711662 to -122.700316

-- a. Mondays, 4pm–6pm:
SELECT *
FROM breadcrumb
WHERE EXTRACT(DOW FROM tstamp) = 1  -- 0 = Monday (weekday)
  AND tstamp::time BETWEEN '16:00:00' AND '18:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316
ORDER BY tstamp;

-- b. Sundays, 6am–8am:
SELECT *
FROM breadcrumb
WHERE EXTRACT(DOW FROM tstamp) = 0  -- 2 = Sunday
  AND tstamp::time BETWEEN '06:00:00' AND '08:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316
ORDER BY tstamp;


-- 6. What is the maximum speed reached by any bus?
SELECT MAX(speed) AS max_speed
FROM breadcrumb;



-- 7. Speeds and count of vehicles that reached them
SELECT speed, COUNT(DISTINCT vehicle_id) AS vehicle_count
FROM breadcrumb b
JOIN trip t ON b.trip_id = t.trip_id
GROUP BY speed
ORDER BY vehicle_count DESC, speed DESC;



-- 8. Longest trip by time (duration = latest - earliest breadcrumb timestamp)
SELECT trip_id, MAX(tstamp) - MIN(tstamp) AS trip_time
FROM breadcrumb
GROUP BY trip_id
ORDER BY trip_time DESC
LIMIT 1;



-- 9. Breadcrumb differences: non-holiday Wednesday, non-holiday Saturday, holiday
WITH holidays (date, label) AS (
    VALUES
        ('2023-01-01', 'Holiday'),  -- New Year's Day
        ('2023-01-16', 'Holiday'),  -- MLK Day
        ('2023-02-20', 'Holiday'),  -- Presidents’ Day
        ('2023-05-29', 'Holiday'),  -- Memorial Day
        ('2023-06-19', 'Holiday'),  -- Juneteenth
        ('2023-07-04', 'Holiday'),  -- Independence Day
        ('2023-09-04', 'Holiday'),  -- Labor Day
        ('2023-11-11', 'Holiday'),  -- Veterans Day
        ('2023-11-23', 'Holiday'),  -- Thanksgiving
        ('2023-12-25', 'Holiday')   -- Christmas
);



--10. What’s the slowest breadcrumb on all Mondays?
SELECT MIN(speed) AS slowest_speed
FROM breadcrumb
JOIN trip ON breadcrumb.trip_id = trip.trip_id
WHERE service_key = 'Weekday' AND EXTRACT(DOW FROM tstamp) = 1 AND speed !=0;



-- 11. What are the last GPS points recorded on Saturdays?
SELECT tstamp, latitude, longitude
FROM breadcrumb
JOIN trip ON breadcrumb.trip_id = trip.trip_id
WHERE service_key = 'Saturday'
ORDER BY tstamp DESC
LIMIT 5;



-- 12.What is the average end time for trips? 
SELECT to_char(
         to_timestamp(AVG(EXTRACT(EPOCH FROM tstamp::time))),
         'HH24:MI:SS'
       ) AS avg_end_time_of_day
FROM (
  SELECT MAX(tstamp) AS tstamp
  FROM breadcrumb
  GROUP BY trip_id
) AS trip_ends;


