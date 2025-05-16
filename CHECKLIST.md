### **🅰️ Stop Events Data 🚏**
> 🎯 Goal: Fetch Stop Event data for assigned bus IDs
  
- [ ] **Request StopEvents** data from:
    
    https://busdata.cs.pdx.edu/api/getStopEvents?vehicle_num=<vehicle_num>
    
- [ ] Replace <vehicle_num> with your **assigned vehicle IDs**
    
- [ ] Fetch and store **one full day’s worth** of StopEvent data per bus
    
- [ ] Confirm proper **JSON structure** and **schema understanding**
    
---
### **🅱️ New Pipeline Attributes 🛠️**
> 🎯 Goal: Make your code modular, flexible, and Cloud-ready

**Infrastructure:**
- [ ] Use **Cloud Pub/Sub** to publish/subscribe pipeline messages
    
- [ ] Set up **automated pipeline execution** (e.g., cron, Cloud Scheduler)
    
- [ ] Include **data validation** for StopEvents (missing/invalid fields)
    
- [ ] Load data into your DB (via BigQuery, Postgres, or whatever you use)
    
**OOP & Design:**
- [ ] Refactor to use **classes** (e.g., StopEventIngestor, Validator, DBLoader)
    
- [ ] Use **functions** with clear purpose & docstrings 🧼📦
    
- [ ] Apply **OOP principles**: encapsulation, single responsibility, etc.
    
- [ ] Implement at least one **design pattern** (e.g., Factory for data loaders, Strategy for validators)
    
---
### **🅲 Integrate Stop Events + Breadcrumbs 🔗**

> 🎯 Goal: Create a unified Trip view or table with data from both pipelines

Option 1: Unified Trip Table
- [ ] Ensure that both pipelines **update the Trip table** with new info (correct columns filled)
    
Option 2: SQL View
- [ ] Load StopEvent data into a **separate table**
    
- [ ] Create a **SQL View** that joins Breadcrumb + StopEvent data
    
- [ ] Confirm integrated view shows **coherent trip-level info**
---
### **🅳 Visualization 🗺️**

> 🎯 Goal: Show speed at coordinates using geoJSON on a map [using this guide](https://docs.google.com/document/d/1tMUHMDETFmGZ5kV5soPPY-elQ_U_PCw58yCSBiw-1EM/edit#heading=h.77xnwwr3x5ni).

- [ ] Query breadcrumb and trip data from your database
    
- [ ] Transform rows into **geoJSON format**
    
- [ ] Use MapboxGL **or** another mapping tool (like folium)
    
- [ ] Verify map loads and displays all points and color/speed info
    

Optional Alternative:

- [ ] If using a non-Mapbox tool, confirm visualizations are **equivalent or better**
    
---
### **📦 Submission Checklist 🧾**
#### **🔗 Codebase**

- [ ] Provide **GitHub repo link**
    
- [ ] Create a folder named 'part3' (or 'milestone3')
    
- [ ] Include all code for **Part 1 + Part 2 + new pipeline (Part 3)**
    
---
#### **📊 Reporting Table (Breadcrumb-only)**

- [ ] Create a table like:
    
```
Date       | Day of Week | # Sensor Readings | # Rows Added to DB
---------------------------------------------------------------
2023-02-15 | Wednesday   | 9000              | 8999
```
---
#### **🧮 SQL Query #1**

```
select tstamp::date, count(*)
from breadcrumb
group by tstamp::date
order by tstamp::date ASC;
```

- [ ] Run this on your DB and paste the output in your report
    
---
### **📸 Required Visualizations**

For each visualization:

> Extract (latitude, longitude, speed) tuples → display on map → take a screenshot → write a caption.

| **Vis** | **Description**                                                               | **Status** |
| ------- | ----------------------------------------------------------------------------- | ---------- |
| 1️⃣     | A single trip crossing **US-26 Tunnel** (in bounding box)                     | [ ]        |
| 2️⃣     | **All outbound trips** on **Route 65** on **a Friday between 4–6pm**          | [ ]        |
| 3️⃣     | **All PSU-bound trips** on a **Sunday morning, 9–11am**                       | [ ]        |
| 4️⃣     | The **longest trip** in dataset (by duration). Include trip ID, route #, date | [ ]        |
| 5️⃣     | **Three custom visualizations** with rationale                                | [ ]        |
