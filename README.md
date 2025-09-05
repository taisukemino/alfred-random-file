# Random File - Alfred Workflow

Browse directories and randomly select a file from them.

## Commands

- `rf` - Browse directories and pick a random file
- `rf+` - Add directory to favorites (with visual folder picker!)
- `rf-` - Remove directory from favorites

## How it works

1. Type `rf` in Alfred
2. Search or select a directory 
3. Random file opens in Finder

Favorites show at the top with ⭐ when using `rf`.

## Easy Configuration

After installing:

1. Right-click the workflow in Alfred Preferences → "Configure Workflow"
2. To set search paths (directories where the workflow will look for files):
   - Drag folders from Finder to get their full paths
   - Copy and paste into the "search_paths" field (comma-separated)
3. To set priority folders (folders that appear first in search results):
   - Add folder names to "priority_dirs" field (comma-separated)
   - These must be folder names that exist within your search_paths
   - Example: If `~/Documents/Movies` is in search_paths, use categories like `SciFi`, `Drama`, `Comedy`
