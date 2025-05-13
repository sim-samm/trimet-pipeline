#!/bin/bash

# Usage: ./check_json.sh [--fix]

FIX_MODE=false

# Parse arguments
if [[ "$1" == "--fix" ]]; then
  FIX_MODE=true
fi

echo "Scanning JSON files in ./Data (Fix mode: $FIX_MODE)"
echo

for file in /home/simsamm/cs510-repo-query-crew/Database/Data/*.json; do
  echo -n "$file: "

  if tail -n 1 "$file" | grep -q "]"; then
    echo "Valid (closing ] found)"
  else
    echo "Missing closing ]"

    if $FIX_MODE; then
      sudo echo "]" >> "$file"
      echo "Appended missing ]"

      # Safety check
      if jq empty "$file" 2>/dev/null; then
        echo "JSON now parses correctly!"
      else
        echo "Warning: File still not valid JSON!"
      fi
    else
      echo "Use --fix to auto-append the ] and validate"
    fi
  fi

  echo # newline
done
