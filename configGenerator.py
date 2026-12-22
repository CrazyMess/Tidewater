import tomli_w
from pathlib import Path
from rich.console import Console

console = Console()
home = Path.home()

config_general = {
    "watch_folders" : [
        str(home / "Desktop" / "Tidewater_watch")
    ],
    "journal_path": "~/.local/share/tidewater/journal.log",
    "on_collision": "rename",
    "settle_seconds": 2,
    "fallback_destination" :"~/Documents/Unsorted/{year}/{month}/{ext}"
}

comments = {
    'watch_folders': 'One or more folders Tidewater monitors for new or existing files',
    'journal_path': 'Where Tidewater records every move so `tidewater undo` can reverse the last run',
    'on_collision': 'Collision policy: "rename" appends a counter (report_1.pdf), "skip" leaves it alone',
    'settle_seconds': 'Wait briefly (in seconds) after a file appears so browser/app downloads finish writing',
    'fallback_destination': 'Optional fallback destination if a file matches no rules below (leave empty to leave in place)'
}

config_rules = {
    "rules": [
        {
            "name": "example",
            "extensions": ["txt","pdf","png"],
            "regex": r".+",
            "min_size_kb": 1,
            "max_size_mb": 25,
            "min_age_days": 0,
            "destination": str(
                home / "Documents" / "Tidewater_Organized" /
                "{year}" / "{month}" / "{ext}"
            )
        }
    ]
}

def write_section (file, name: str, data: dict, section_comments: dict | None = None)-> None:
    """Write a TOML table section with comments above each key."""
    section_comments = section_comments or {}
    file.write(f"[{name}]\n\n")
    
    for key, value in data.items() :
        if key in section_comments:
            file.write(f"# {section_comments[key]}\n")
        file.write(tomli_w.dumps({key: value}))
        
        # Separate settings visually
        file.write("\n")
    
    
def generateConfig (config_path: Path) -> None:
    """Generate a starter config.toml file if one does not already exist."""
    
    config_path = Path(config_path).expanduser()
    
    watch_folder = home / "Desktop" / "Tidewater_watch"
    
    watch_folder.mkdir(parents=True, exist_ok=True)
    
    if config_path.exists():
        console.print(f"[bold red]Config file already exists at:[/bold red] {config_path}")
        return
    
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    #write each part with the comments before it
    with open(config_path, "w", encoding="utf-8") as file:
        file.write("# Tidewater Configuration File\n")
        file.write("# Edit this file to customize watched folders, destination paths, and file rules.\n")
        file.write("# Placeholders supported in destinations: {year}, {month}, {day}, {ext}, {name}\n\n")
        
        write_section(file, "general", config_general, comments)
        
        file.write("# ---------------------------------------------------------------------------\n")
        file.write("# Rules (evaluated top-to-bottom; first matching rule wins)\n")
        file.write("# Supported match keys:\n")
        file.write('#   extensions   - list of lowercase extensions without dot (e.g. ["pdf", "docx"])\n')
        file.write('#   regex        - regular expression matched against the filename (e.g. "^INV_\\d+")\n')
        file.write("#   min_size_kb  - minimum file size in kilobytes\n")
        file.write("#   max_size_mb  - maximum file size in megabytes\n")
        file.write("#   min_age_days - minimum file age in days (based on modified/created time)\n")
        file.write("#   destination  - target folder path (supports placeholders)\n")
        file.write("# ---------------------------------------------------------------------------\n\n")
        
        file.write("# Example:\n")
        file.write(tomli_w.dumps(config_rules))
        
        console.print(f"[bold green]Created starter config at:[/bold green] {config_path}")
        
        
    
    
    
