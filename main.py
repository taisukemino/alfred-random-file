#!/usr/bin/env python3

import json
import os
import subprocess
import sys
from pathlib import Path

FAVORITES_FILE = Path.home() / ".alfred_random_file_favorites.json"
BUNDLE_EXTENSIONS = {".app", ".epub", ".pkg", ".bundle", ".plugin"}


def get_search_paths():
    """Get search paths from Alfred workflow variables"""
    paths_str = os.environ.get("search_paths", "~/Dropbox,~")
    return [Path(p.strip()).expanduser() for p in paths_str.split(",") if p.strip()]


def get_priority_dirs():
    """Get priority directories from Alfred workflow variables"""
    dirs_str = os.environ.get("priority_dirs", "Videos,Books,Documents,Pictures,Music")
    return [d.strip() for d in dirs_str.split(",") if d.strip()]


def load_favorites():
    try:
        return json.loads(FAVORITES_FILE.read_text()) if FAVORITES_FILE.exists() else []
    except (json.JSONDecodeError, IOError):
        return []


def save_favorites(favorites):
    try:
        FAVORITES_FILE.write_text(json.dumps(favorites, indent=2))
        return True
    except IOError:
        return False


def make_item(path, title=None, subtitle=None, is_favorite=False):
    """Create an Alfred item with consistent structure"""
    p = Path(path)
    return {
        "uid": str(path),
        "title": f"⭐ {title or p.name}" if is_favorite else (title or p.name),
        "subtitle": subtitle or str(path),
        "arg": str(path),
        "autocomplete": f"{path}/",
        "icon": {"type": "fileicon", "path": str(path)},
        "valid": True,
    }


def make_error_item(title, subtitle):
    """Create an error/invalid item"""
    return {"title": title, "subtitle": subtitle, "valid": False}


def is_valid_directory(directory):
    """Check if directory is valid and not a bundle"""
    return (
        directory.exists()
        and directory.is_dir()
        and directory.suffix not in BUNDLE_EXTENSIONS
    )


def find_directories(base_path, query, maxdepth=3, timeout=3, limit=10):
    """Use find command to search for directories"""
    try:
        find_cmd = [
            "find", str(base_path), "-maxdepth", str(maxdepth), 
            "-type", "d", "-iname", f"*{query}*", "!", "-path", "*/.*"
        ]
        
        result = subprocess.run(
            find_cmd, capture_output=True, text=True, timeout=timeout
        )
        
        if result.returncode == 0 and result.stdout.strip():
            return [d for d in result.stdout.strip().split("\n") if d][:limit]
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError):
        pass
    return []


def search_directories_by_name(query):
    """Search for directories by name - optimized for large Dropbox folders"""
    items = []
    favorites = load_favorites()
    search_locations = get_search_paths()

    for base_path in search_locations:
        if not base_path.exists():
            continue

        # Special handling for Dropbox - search priority directories first
        if "Dropbox" in str(base_path):
            priority_dirs = get_priority_dirs()
            for subdir_name in priority_dirs:
                subdir = base_path / subdir_name
                if subdir.exists():
                    found_dirs = find_directories(subdir, query, limit=5)
                    for dir_path in found_dirs:
                        directory = Path(dir_path)
                        if is_valid_directory(directory):
                            is_fav = str(directory.resolve()) in favorites
                            if not any(item["arg"] == str(directory) for item in items):
                                items.append(make_item(directory, is_favorite=is_fav))

            # Shallow search of base if not enough results
            if len(items) < 5:
                try:
                    for child in base_path.iterdir():
                        if child.is_dir() and not child.name.startswith("."):
                            if query.lower() in child.name.lower():
                                is_fav = str(child.resolve()) in favorites
                                if not any(item["arg"] == str(child) for item in items):
                                    items.append(make_item(child, is_favorite=is_fav))
                except (OSError, PermissionError):
                    pass
        else:
            # Regular find for non-Dropbox paths
            found_dirs = find_directories(base_path, query, timeout=2)
            for dir_path in found_dirs:
                directory = Path(dir_path)
                if is_valid_directory(directory):
                    is_fav = str(directory.resolve()) in favorites
                    if not any(item["arg"] == str(directory) for item in items):
                        items.append(make_item(directory, is_favorite=is_fav))

    return items


def get_favorites_for_browse():
    """Get favorite directories for browsing"""
    items = []
    favorites = load_favorites()

    for fav_path in favorites:
        try:
            fav_dir = Path(fav_path)
            if fav_dir.exists() and fav_dir.is_dir():
                items.append(
                    make_item(
                        fav_dir, subtitle=f"Favorite: {fav_path}", is_favorite=True
                    )
                )
        except (OSError, PermissionError):
            continue
    return items


def browse_directories(query=""):
    items = []

    if not query:
        items.append(
            make_error_item(
                "Type to search for directories",
                "Try: books, videos, photos, music, documents",
            )
        )
        favs = get_favorites_for_browse()
        if favs:
            items.extend(favs)
        return {"items": items}

    try:
        if "/" not in query and not query.startswith("~"):
            items = search_directories_by_name(query)
        else:
            # Handle as path
            query_path = Path(query).expanduser().resolve()
            parent = query_path if query_path.is_dir() else query_path.parent
            filter_name = "" if query_path.is_dir() else query_path.name.lower()
            favorites = load_favorites()

            if parent.exists():
                dirs = [
                    d for d in parent.iterdir()
                    if d.is_dir() and not d.name.startswith(".")
                    and (not filter_name or filter_name in d.name.lower())
                ]

                for directory in sorted(dirs, key=lambda x: x.name.lower())[:20]:
                    is_fav = str(directory.resolve()) in favorites
                    items.append(make_item(directory, is_favorite=is_fav))

    except (OSError, PermissionError):
        return {"items": [make_error_item("Invalid path", f"Cannot access: {query}")]}

    if not items:
        items.append(make_error_item("No directories found", "Try a different search term"))

    return {"items": items}


def get_favorites_items(query="", for_removal=False):
    """Get favorites as items, optionally filtered by query"""
    favorites = load_favorites()
    if not favorites:
        return {
            "items": [
                make_error_item(
                    "No favorites to remove" if for_removal else "No favorites",
                    "Add with 'rf+'",
                )
            ]
        }

    items = []
    for fav_path in favorites:
        try:
            fav_dir = Path(fav_path)
            if query and query.lower() not in fav_dir.name.lower():
                continue

            status = "⭐" if fav_dir.exists() and fav_dir.is_dir() else "❌ (not found)"
            subtitle = (
                f"Remove from favorites: {fav_path}" if for_removal 
                else f"Favorite: {fav_path}"
            )

            items.append(
                make_item(fav_path, title=f"{status} {fav_dir.name}", subtitle=subtitle)
            )
        except (OSError, PermissionError):
            continue

    return {"items": items}


def manage_favorite(path, action):
    favorites = load_favorites()
    try:
        path_str = str(Path(path).resolve())
    except (OSError, RuntimeError):
        path_str = str(Path(path).absolute())

    if action == "add" and path_str not in favorites:
        favorites.append(path_str)
    elif action == "remove" and path_str in favorites:
        favorites.remove(path_str)

    return save_favorites(favorites)


def browse_for_directory():
    """Open Finder dialog to select a directory"""
    import subprocess
    
    try:
        # Use AppleScript to open directory picker
        script = '''
        tell application "Finder"
            activate
            set selected_folder to choose folder with prompt "Select a directory to add to favorites:"
            return POSIX path of selected_folder
        end tell
        '''
        
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0 and result.stdout.strip():
            selected_path = result.stdout.strip().rstrip('/')
            success = manage_favorite(selected_path, "add")
            status = "✅" if success else "❌"
            
            return {
                "items": [
                    {
                        "title": f"{status} Added to favorites" if success else f"{status} Failed to add",
                        "subtitle": f"Path: {selected_path}",
                        "valid": False,
                    }
                ]
            }
        else:
            return {
                "items": [
                    {
                        "title": "❌ No directory selected",
                        "subtitle": "Directory picker was cancelled",
                        "valid": False,
                    }
                ]
            }
            
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError):
        return {
            "items": [
                {
                    "title": "❌ Failed to open directory picker",
                    "subtitle": "Try typing the path manually",
                    "valid": False,
                }
            ]
        }


def handle_favorite_command(action):
    """Handle add/remove favorite commands"""
    if len(sys.argv) < 3:
        if action == "add":
            # Show option to browse for directory
            return {
                "items": [
                    {
                        "title": "📁 Browse for Directory",
                        "subtitle": "Click to open Finder and select a directory",
                        "arg": "BROWSE_DIRECTORY",
                        "valid": True,
                    },
                    make_error_item(
                        "Or type a directory path",
                        "Example: ~/Documents or /Users/name/folder",
                    )
                ]
            }
        else:
            return {
                "items": [
                    make_error_item(
                        "No path provided",
                        f"Type a directory path to {action} from favorites",
                    )
                ]
            }

    if sys.argv[2] == "BROWSE_DIRECTORY":
        return browse_for_directory()

    success = manage_favorite(sys.argv[2], action)
    status = "✅" if success else "❌"
    action_text = "Added to" if action == "add" else "Removed from"

    return {
        "items": [
            {
                "title": f"{status} {action_text} favorites"
                if success else f"{status} Failed to {action}",
                "subtitle": f"Path: {sys.argv[2]}",
                "valid": False,
            }
        ]
    }


if __name__ == "__main__":
    commands = {
        "browse": lambda: browse_directories(sys.argv[2] if len(sys.argv) > 2 else ""),
        "removelist": lambda: get_favorites_items(
            sys.argv[2] if len(sys.argv) > 2 else "", for_removal=True
        ),
        "add": lambda: handle_favorite_command("add"),
        "remove": lambda: handle_favorite_command("remove"),
    }

    if len(sys.argv) < 2:
        print(json.dumps(browse_directories()))
    else:
        cmd = sys.argv[1]
        result = commands.get(cmd, lambda: browse_directories(cmd))()
        if isinstance(result, dict):
            print(json.dumps(result))