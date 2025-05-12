-- 1. How many breadcrumb reading events occurred on January 1, 2023?
SELECT COUNT(*) AS breadcrumb_count
FROM BreadCrumb
WHERE tstamp::date = '2023-01-01';

-- 2. How many breadcrumb reading events occurred on January 2, 2023?
SELECT COUNT(*) AS breadcrumb_count
FROM BreadCrumb
WHERE tstamp::date = '2023-01-02';

-- 3. Average breadcrumb readings per day of the week
SELECT
    TO_CHAR(tstamp, 'Day') AS day_of_week,
    COUNT(*) / COUNT(DISTINCT tstamp::date) AS avg_readings
FROM BreadCrumb
GROUP BY day_of_week
ORDER BY avg_readings DESC;

-- 4. Trips on I-205 between SE Division and SE Powell on Jan 1, 2023
-- Bounding box: lat: 45.497805 to 45.504025 long: -122.566576 to -122.563187
SELECT DISTINCT trip_id
FROM BreadCrumb
WHERE tstamp::date = '2023-01-01'
  AND latitude BETWEEN 45.497805 AND 45.504025
  AND longitude BETWEEN -122.566576 AND -122.563187;

--  5. All breadcrumbs on US-26 during specified times on Mondays and Sundays
-- Bounding box: lat: 45.506022 to 45.516636 long: -122.711662 to -122.700316

-- a. Mondays, 4pm–6pm:
SELECT *
FROM BreadCrumb
WHERE EXTRACT(DOW FROM tstamp) = 1  -- 1 = Monday
  AND tstamp::time BETWEEN '16:00:00' AND '18:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316
ORDER BY tstamp;

-- b. Sundays, 6am–8am:
SELECT *
FROM BreadCrumb
WHERE EXTRACT(DOW FROM tstamp) = 0  -- 0 = Sunday
  AND tstamp::time BETWEEN '06:00:00' AND '08:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316
ORDER BY tstamp;

-- Compare counts
-- Count for Monday
SELECT COUNT(*) FROM BreadCrumb
WHERE EXTRACT(DOW FROM tstamp) = 1
  AND tstamp::time BETWEEN '16:00:00' AND '18:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316;

-- Count for Sunday
SELECT COUNT(*) FROM BreadCrumb
WHERE EXTRACT(DOW FROM tstamp) = 0
  AND tstamp::time BETWEEN '06:00:00' AND '08:00:00'
  AND latitude BETWEEN 45.506022 AND 45.516636
  AND longitude BETWEEN -122.711662 AND -122.700316;



-- 6. What is the maximum speed reached by any bus?
SELECT MAX(speed) AS max_speed
FROM BreadCrumb;



-- 7. Speeds and count of vehicles that reached them
SELECT speed, COUNT(DISTINCT vehicle_id) AS vehicle_count
FROM BreadCrumb b
JOIN Trip t ON b.trip_id = t.trip_id
GROUP BY speed
ORDER BY vehicle_count DESC;



-- 8. Longest trip by time (duration = latest - earliest breadcrumb timestamp)
SELECT trip_id, MAX(tstamp) - MIN(tstamp) AS trip_duration
FROM BreadCrumb
GROUP BY trip_id
ORDER BY trip_duration DESC
LIMIT 1;



-- 9. Breadcrumb differences: non-holiday Wednesday, non-holiday Saturday, holiday
-- Assuming holidays are known and stored somewhere (or hardcoded):
WITH types AS (
    SELECT '2023-01-04'::date AS day, 'Wednesday' AS type UNION
    SELECT '2023-01-07', 'Saturday' UNION
    SELECT '2023-01-01', 'Holiday'
)
SELECT t.type, COUNT(*) AS breadcrumb_count
FROM BreadCrumb b
JOIN types t ON b.tstamp::date = t.day
GROUP BY t.type;
