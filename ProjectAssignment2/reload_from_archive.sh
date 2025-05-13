#!/bin/bash

# Directory with the zip archives
ARCHIVE_DIR="./Archive"

# Loop through all .zip files
for zipfile in "$ARCHIVE_DIR"/*.zip; do
    # Extract base name (e.g., bus_data_20250428_134530)
    base=$(basename "$zipfile" .zip)

    # Unzip to current directory (or use a temp dir)
    unzip -q "$zipfile" -d .

    # Find the .json file (assuming one per zip)
    jsonfile=$(unzip -l "$zipfile" | awk '/\.json$/ {print $NF}')

    # Run pipeline.sh with the .json file as argument
    if [[ -f "$jsonfile" ]]; then
        ./reload_pipeline.sh "$jsonfile"
        rm "$jsonfile"
    else
        echo "❌ No .json file found in $zipfile"
    fi
done
