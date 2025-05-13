#!/bin/bash
WORK_DIR="/home/simsamm/cs510-repo-query-crew/Database"

# Get latest file
# Optional: user-provided latest file
if [[ -n "$1" && -f "$1" ]]; then
    latest_file="$1"
    echo "Using user-provided file: $latest_file"
else
	# Get non-empty files
	files=$(find "$WORK_DIR"/Data/ -type f -name 'bus_data_*.json' ! -size 0c)

	# Extract just the date from filenames
	dates=$(echo "$files" | sed -E 's|.*bus_data_([0-9]{8})_[0-9]{6}\.json|\1|' | sort | uniq)

	# Find the latest date
	latest_date=$(echo "$dates" | sort -nr | head -n1)

	# From that date, get all matching non-empty files
	latest_files=$(echo "$files" | grep "$latest_date")

	# Pick the latest file (by timestamp in filename)
	latest_file=$(echo "$latest_files" | sort | tail -n1)

	# Ensure a file was found
	if [[ ! -f "$latest_file" ]]; then
		echo "No valid file found. Exiting!" >&2
		exit 1
	fi

	echo "Latest usable file: $latest_file"
fi

#Run assertions
to_load="$WORK_DIR/tl_${latest_file##*/}"
"$WORK_DIR"/env/bin/python "$WORK_DIR"/assertions.py "$latest_file" "$to_load" || {
	echo "Assertions failed. Exiting!" 
	exit 2
}

#Calculate Lines Removed
original_lines=$(wc -l < "$latest_file")
new_lines=$(wc -l < "$to_load")
echo "Records removed: $(( original_lines - new_lines ))"

#Run transform and load
"$WORK_DIR"/env/bin/python "$WORK_DIR"/transform_load.py -d "$to_load" || {
	echo "Load failed. Exiting!" 
	exit 2
}

#Removing temp load file
echo "Removing temporary load file: $to_load"
rm "$to_load"

#Compress and move zip file then remove original
zip_name=$(basename "$latest_file" .json).zip
echo "Compressing $latest_file"
if zip -j "$zip_name" "$latest_file" -9; then
	mv "$zip_name" "$WORK_DIR"/Archive/
    rm "$latest_file"
    echo "Removed original $latest_file"
    echo "Moved ${latest_file}.zip to Archive/"
else
    echo "Zip failed. Original file preserved."
fi
