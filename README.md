# TriMet bus data pipeline

A data pipeline that collects GPS "breadcrumbs" and stop events from Portland's TriMet buses, checks them, and loads them into PostgreSQL for querying and mapping.

Team project for CS 510 Data Engineering at Portland State, spring 2025 (April to May).

## Team
- Chris Sloggett
- Jonah Pattison
- Simeon Sammons
- Taylor Pettingill

This is a copy of our team's repo (originally `cs510-repo-query-crew`), shared with the full commit history so everyone's work stays credited.

## How it works
1. **Publish:** pull each bus's breadcrumbs and stop events from PSU's bus-data API and send them to Google Cloud Pub/Sub.
2. **Subscribe:** receive the messages on a VM running as a service.
3. **Validate:** check every record before it's stored: missing values, GPS accuracy (HDOP), coordinates within Portland, time gaps, and speed worked out from odometer readings.
4. **Load:** transform the clean records and load them into PostgreSQL.
5. **Visualize:** SQL queries export GeoJSON, mapped with Mapbox (`Visualization-part3/`).

## Layout
| Folder | What's in it |
|---|---|
| `Pub-Sub/` | Main pipeline: publisher, subscriber, asserter, loader, tests |
| `Part-2-Revisions/`, `Part-3-Submission/` | The pipeline as submitted at each stage |
| `Publisher2/`, `Services/` | Publisher scripts and the systemd services that ran them |
| `Database/` | Schema, queries and reload scripts |
| `Visualization-part3/` | Map of bus routes and speeds |

## Running it
Needs Python 3, PostgreSQL and a Google Cloud project with Pub/Sub. Install with `pip install -r requirements.txt`. Database passwords and the Mapbox token are placeholders (`YOUR_DB_PASSWORD`, `YOUR_MAPBOX_TOKEN`); put your own in.

The raw bus data archives were left out of this copy to keep it small.
