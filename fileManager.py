from datetime import datetime
import json
from pathlib import Path
from datetime import datetime
from rich.console import Console
import shutil

from configLoader import RuleConfig, TidewaterConfig

console = Console()


def matches_rule(file_path: Path, rule: RuleConfig) -> bool:
    """Return True if a single file satisfies all conditions set on 'rule'."""
    if not file_path.is_file():
        return False
    
    # 1. Extension check (RuleConfig already normalizes extensions to lowercase without dot)
    if rule.extensions:
        ext = file_path.suffix.lstrip(".").lower()
        if ext not in rule.extensions:
            return False
    
    # 2. Filename regex check
    if rule.compiled_regex is not None:
        if not rule.compiled_regex.search(file_path.name):
            return False
    
    # Read file metadata (size in bytes, modified time)
    stat = file_path.stat()
    
    # 3. Minimum size check (KB -> bytes)
    if rule.min_size_kb is not None:
        if stat.st_size < rule.min_size_kb * 1024:
            return False

    # 4. Maximum size check (KB -> bytes)
    if rule.max_size_mb is not None:
        if stat.st_size > rule.max_size_mb * 1024 * 1024:
            return False
        
    # 5. Age check (days since last modified)
    if rule.min_age_days is not None:
        age_days = (datetime.now().timestamp()-stat.st_mtime) / (24 * 3600) # = 86400 seconds in a day
        if age_days < rule.min_age_days:
            return False
        
    return True


def resolve_destination_path(template: str, file_path: Path) -> Path:
    """Replace {year}, {month}, {day}, {ext} and {name} in a destiantion path."""
    now = datetime.now()
    ext = file_path.suffix.lstrip(".").lower() or "none"
    
    formatted = template.format(
        year=now.strftime("%Y"),
        month=now.strftime("%m"),
        day=now.strftime("%d"),
        ext=ext,
        name=file_path.stem
    )
    return Path(formatted).expanduser()

def _next_available_path(target_path: Path) -> Path:
    """Return a non-conflicting path by appending _1, _2, etc. to the filename if needed."""
    if not target_path.exists():
        return target_path
    
    parent = target_path.parent
    stem = target_path.stem
    suffix = target_path.suffix
    counter = 1
    
    while True:
        candidate = parent / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
        

    
def organize_files(config_file: TidewaterConfig, is_dry_run: bool = False) -> list[tuple[Path, Path]]:
    """Scan watch folders and move matching files (or preview them in dry-run mode)."""
    
    planned_or_moved:list[tuple[Path, Path]] = []  # Keep track of moved files for potential undo functionality and logging
    journal_path = config_file.journal_path # Path to the permanent history log
    last_run_path = journal_path.with_suffix(".last_run.json") # Path to the last run's moves for potential undo functionality
    
    for folder in config_file.watch_folders:
        if not folder.exists() or not folder.is_dir():
            continue  # Skip non-existent watch folders
    
    for item in folder.iterdir():
        if not item.is_file():
            continue  # Skip directories and non-files
        
        # First matching rule wins (rules are ordered top-to-bottom in TOML)
        matched_rule = next((rule for rule in config_file.rules if matches_rule(item, rule)), None)
        if matched_rule is None:
            continue  # No matching rule, skip this file
        
        dest_dir = resolve_destination_path(matched_rule.destination, item)
        candidate_path = dest_dir / item.name  # Initial candidate path for the destination file
        # Determine the final target path based on collision policy
        target_path = (
            _next_available_path(candidate_path)
            if config_file.on_collision == "rename"
            else candidate_path
            ) 
        
        # Collision handling: If the target file already exists, we can append a number to avoid overwriting
        if target_path.exists() and config_file.on_collision == "skip":
            continue  # Skip moving this file if the collision policy is "skip"
                
        if is_dry_run:
            # In dry run mode, we just log the intended move without actually moving the file
            console.print(f"[Dry Run] Would move: {item} -> {target_path}")
        else:
            dest_dir.mkdir(parents=True, exist_ok=True)  # Ensure the destination directory exists
            shutil.move(str(item), str(target_path)) # Move the file to the destination
            console.print(f"[Moved] {item} -> {target_path}")
        
        planned_or_moved.append((item, target_path))  # Add to the list of moved files, item is the source path, target_path is the destination path
    
    
    
        ts = _timestamp()
        
        
        save_last_run(last_run_path, planned_or_moved)  # Save the last run's moves for potential undo
        append_history_log(journal_path, [
            {
                "action": "moved" if not is_dry_run else "dry_run",
                "timestamp": ts,
                "src": str(item),
                "dest": str(target_path)
            }
        ]
        )
        
    # return the list of moved files for potential undo functionality and logging 
    return planned_or_moved


def _timestamp() -> str:
    """Return a timestamp string for journal entries."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def append_history_log(log_path: Path, entries: list[dict[str, str]]) -> None:
    """Append move or undo events to the permanent history log."""
    if not entries:
        return
    
    log_path.parent.mkdir(parents=True, exist_ok=True)  # Ensure the log directory exists
    with log_path.open("a", encoding="utf-8") as f:
        for item in entries:
            action = item["action"] # "moved" or "undone"
            ts = item["timestamp"]
            src = item["src"]
            dest = item["dest"]
            f.write(f"[{action}] {ts} {src} -> {dest}\n")
            
def save_last_run(last_run_path: Path, moves: list[tuple[Path, Path]]) -> None:
    """Save only the current run's moves so `undo` can reverse them cleanly."""
    last_run_path.parent.mkdir(parents=True, exist_ok=True)  # Ensure the directory exists
    payload = [{"src": str(src), "dest": str(dest)} for src, dest in moves]
    last_run_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")