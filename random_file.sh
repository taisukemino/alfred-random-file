#!/bin/bash

directory="$1"

if [ ! -d "$directory" ]; then
    echo "Directory not found: $directory" >&2
    exit 1
fi

# Find a random file (limit to 10 seconds to avoid hanging)
random_file=$(timeout 10 find "$directory" -type f -print0 2>/dev/null | shuf -n1 -z | tr -d '\0')

if [ -z "$random_file" ]; then
    echo "No files found or operation timed out in: $directory" >&2
    exit 1
fi

# Reveal the file in Finder (don't open it)
open -R "$random_file"

echo "Selected: $random_file"