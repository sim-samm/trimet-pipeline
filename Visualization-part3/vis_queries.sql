/*
example:
select
  longitude,
  latitude,
  speed
from breadcrumb
where trip_id = 170817612;

CLI line:
psql -h your_host -U your_user -d your_db \
  -c "select longitude, latitude, speed from breadcrumb where trip_id = 170817612;" \
  -F $'\t' -A -o output.tsv
*/

/*
Visualization 1.A visualization of speeds for a single trip for any bus that 
                crossed the Tilikum Crossing Bridge. You choose the day, time 
                and route for your selected trip. To find a trip that traverses 
                this bridge, consider finding a trip that includes breadcrumbs 
                within the rectangle bounded by (45.505621, -122.668632),  and 
                (45.504416, -122.665738).
*/
\if :vis_query='vis1'

WITH tilikum_trips AS (
    SELECT DISTINCT trip_id
    FROM BreadCrumb
    WHERE latitude BETWEEN 45.504416 AND 45.505621
      AND longitude BETWEEN -122.668632 AND -122.665738
),
random_trip AS (
    SELECT trip_id
    FROM tilikum_trips
    ORDER BY RANDOM()
    LIMIT 1
)
SELECT 
    tstamp,
    latitude,
    longitude,
    speed
FROM BreadCrumb
WHERE trip_id = (SELECT trip_id FROM random_trip)
ORDER BY tstamp;

\endif

/*
Visualization 2.Any single trip on route 20 (you choose which trip) between the hours 
                of 4pm and 6pm (you choose which date).
*/
\if :vis_query='vis2'

WITH candidate_trips AS (
    SELECT trip_id
    FROM Trip
    WHERE route_id = 20
),
filtered_trips AS (
    SELECT DISTINCT b.trip_id
    FROM BreadCrumb b
    JOIN candidate_trips c ON b.trip_id = c.trip_id
    WHERE b.tstamp::date = '2023-01-09' --jan, 9th
      AND b.tstamp::time BETWEEN '16:00:00' AND '18:00:00'
),
random_trip AS (
    SELECT trip_id
    FROM filtered_trips
    ORDER BY RANDOM()
    LIMIT 1
)
SELECT 
    tstamp,
    latitude,
    longitude,
    speed
FROM BreadCrumb
WHERE trip_id = (SELECT trip_id FROM random_trip)
ORDER BY tstamp;


\endif
/*
Visualization 3.All trips that traveled to and from PSU campus on any single weekday 
                morning (you choose which date) between 9am and 11am.
*/
\if vis_query='vis3'

WITH psu_area AS (
    SELECT trip_id
    FROM BreadCrumb
    WHERE latitude BETWEEN 45.5115 AND 45.5145
      AND longitude BETWEEN -122.6830 AND -122.6760
      AND tstamp::date = '2023-01-09'           -- <-- your chosen weekday date
),
trips_in_time AS (
    SELECT DISTINCT trip_id
    FROM BreadCrumb
    WHERE tstamp::date = '2023-01-09'
      AND tstamp::time BETWEEN '09:00:00' AND '11:00:00'
),
psu_trips AS (
    SELECT DISTINCT trip_id
    FROM psu_area
    INTERSECT
    SELECT DISTINCT trip_id
    FROM trips_in_time
),
trips_to_from_psu AS (
    SELECT DISTINCT trip_id
    FROM BreadCrumb
    WHERE trip_id IN (SELECT trip_id FROM psu_trips)
      AND tstamp::date = '2023-01-09'
)
SELECT tstamp, latitude, longitude, speed, trip_id
FROM BreadCrumb
WHERE trip_id IN (SELECT trip_id FROM trips_to_from_psu)
ORDER BY trip_id, tstamp;

\endif
/*
Visualization 4.All trips that traveled within 1km of Ladd Circle Park
                (45.508537, -122.649434) on any selected morning before 11am (you 
                choose which date).
*/
\if :vis_query='vis4'

WITH trips_near_ladd AS (
    SELECT DISTINCT trip_id
    FROM BreadCrumb
    WHERE tstamp::date = '2023-01-09'
      AND tstamp::time < '11:00:00'
      AND latitude BETWEEN 45.4995 AND 45.5175  -- 45.508537 ± 0.009
      AND longitude BETWEEN -122.6621 AND -122.6367 -- -122.649434 ± 0.0127
)
SELECT tstamp, latitude, longitude, speed, trip_id
FROM BreadCrumb
WHERE trip_id IN (SELECT trip_id FROM trips_near_ladd)
  AND tstamp::date = '2023-01-09'
ORDER BY trip_id, tstamp;

\endif
/*
Visualization 5a, 5b, 5c, ….Three or more additional visualizations of your choice. 
                            Indicate why you chose each particular visualization.
*/

-- What is the average speed of buses by route during weekday mornings (6–9 AM)?
\if vis_query='vis5a'

SELECT t.route_id, AVG(b.speed) AS avg_speed
FROM BreadCrumb b
JOIN Trip t ON b.trip_id = t.trip_id
WHERE t.service_key = 'Weekday'
  AND b.tstamp::time BETWEEN '06:00:00' AND '09:00:00'
GROUP BY t.route_id
ORDER BY avg_speed DESC;

\endif

-- Which trips spent the most time stopped (speed = 0) during a given weekday?
\if vis_query='vis5b'

SELECT b.trip_id, COUNT(*) AS num_stops
FROM BreadCrumb b
JOIN Trip t ON b.trip_id = t.trip_id
WHERE t.service_key = 'Weekday'
  AND b.tstamp::date = '2023-05-20'  -- change date
  AND b.speed = 0
GROUP BY b.trip_id
ORDER BY num_stops DESC
LIMIT 10;

\endif

-- Which weekday bus trips heading outbound from Portland crossed the Hawthorne 
-- Bridge between 7 AM and 9 AM, and what was the average speed while crossing 
-- the bridge compared to the rest of the trip?
\if vis_query='vis5c'

WITH outbound_trips AS (
    SELECT DISTINCT b.trip_id
    FROM BreadCrumb b
    JOIN Trip t ON b.trip_id = t.trip_id
    WHERE t.service_key = 'Weekday'
      AND t.direction = 'Out'
      AND b.tstamp::time BETWEEN '07:00:00' AND '09:00:00'
      AND b.latitude BETWEEN 45.5100 AND 45.5130
      AND b.longitude BETWEEN -122.6730 AND -122.6690
),
bridge_speeds AS (
    SELECT b.trip_id, AVG(b.speed) AS avg_bridge_speed
    FROM BreadCrumb b
    WHERE b.trip_id IN (SELECT trip_id FROM outbound_trips)
      AND b.latitude BETWEEN 45.5100 AND 45.5130
      AND b.longitude BETWEEN -122.6730 AND -122.6690
    GROUP BY b.trip_id
),
trip_speeds AS (
    SELECT b.trip_id, AVG(b.speed) AS avg_trip_speed
    FROM BreadCrumb b
    WHERE b.trip_id IN (SELECT trip_id FROM outbound_trips)
    GROUP BY b.trip_id
)
SELECT 
    ts.trip_id,
    ts.avg_trip_speed,
    bs.avg_bridge_speed,
    ROUND(bs.avg_bridge_speed - ts.avg_trip_speed, 2) AS speed_diff
FROM trip_speeds ts
JOIN bridge_speeds bs ON ts.trip_id = bs.trip_id
ORDER BY speed_diff DESC;

\endif