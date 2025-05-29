#!/bin/bash

# 🎯 Set your archive directory (change this to your actual path)
ARCHIVE_DIR="./Archive"

# 🚀 Loop over each file in the archive directory
for file in "$ARCHIVE_DIR"/*; do
    # 🛡️ Skip if it's not a regular file
    [ -f "$file" ] || continue

    echo "📦 Processing: $(basename "$file")"

    # 🧙‍♂️ Run publisher.py with the file as an argument
    if python archive_pipeline.py "$file"; then
        echo "🗑️ Deleting: $(basename "$file")"
        rm "$file"
    else
        echo "❌ Failed to process: $(basename "$file")"
    fi
done
