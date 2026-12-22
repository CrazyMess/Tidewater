import shutil
import json
import typer
import time
import os

from pathlib import Path

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.live import Live
from rich.prompt import Prompt
from rich.prompt import Confirm

from configLoader import load_config, ConfigError
from fileManager import _timestamp, append_history_log, organize_files
from stats import show_stats
from configGenerator import generateConfig

from version import __version__

console = Console()
app = typer.Typer()

DEFAULT_CONFIG_PATH= Path(
    os.environ.get("TIDEWATER_CONFIG", Path.home() / "Tidewater" / "config.toml")
).expanduser().resolve()

def version_callback(value: bool):
    if value:
        typer.echo(f"Tidewater version {__version__}")
        raise typer.Exit()

def show_config_location(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Print the full, unwrapped config path"""
    status = "[green]found[/green]" if config_path.exists() else "[yellow]not created yet, run 'init'[/yellow]"
    console.print(
        f"[dim]Config:[/dim] [cyan]{config_path}[/cyan] ({status})",
        soft_wrap=True,
        highlight=False,
    )

def show_startup_status(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Load config, show animated dots for ~1.5s, then clear before welcome."""
    try:
        cfg = load_config(config_path)
    except ConfigError as exc:
        console.print(f"[bold red]Config error:[/bold red] {exc}")
        raise typer.Exit(code=1)

    header = f"✓ Config loaded ({len(cfg.rules)} rules, {len(cfg.watch_folders)} watch folder(s))"
    lines = [header]

    # transient=True erases the whole temporary status line once the block finishes
    with Live(Text("\n".join(lines), style="bold green"), console=console, transient=True) as live:
        for _ in range(4):
            time.sleep(0.5)
            lines.append(".")
            live.update(Text("\n".join(lines), style="bold green"))
            
    
def print_welcome() -> str:
    """Display the Tidewater CLI welcome screen."""
    console.print()
    console.print(
            Panel.fit(
                "[bold cyan]Welcome to Tidewater CLI[/bold cyan]\n"
                "[dim]Organize your files your way with watch folders and rules.[/dim]",
                border_style="cyan",
                padding=(0, 2),
            )
        )
    
    table = Table(
            title="Available Commands",
            title_style="bold",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold magenta",
        )
    table.add_column("#", style="dim", justify="right", width=3)
    table.add_column("Command", style="bold green", no_wrap=True)
    table.add_column("Description", style="white")
    
    commands = [
            ("init", "Create a starter config.toml file with example rules"),
            ("run", "Organize existing files in watched folders once"),
            ("watch", "Monitor watched folders continuously for new files"),
            ("dry-run", "Preview which files would move without changing anything"),
            ("undo", "Revert all file moves from the last run"),
            ("stats", "Show summary statistics of organized files"),
        ]
    
    for idx, (cmd, desc) in enumerate(commands, start=1):
            table.add_row(str(idx), cmd, desc)
    
    console.print(table)
    show_config_location()
    
    valid_choices = [str(i) for i in range(1, len(commands) + 1)]
    
    choice = Prompt.ask(
        "\nChoose a command 1-6 (or press Enter to exit)",
        choices=valid_choices + ([""] if True else []),
        default="",
        show_choices=False,
    )
    console.print()    
    return choice   


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
        version: bool = typer.Option(
            None,
            "--version",
            callback=version_callback,
            is_eager=True,
            help="Show Tidewater version and exit"
        )
    ) -> None:
    """Default entry point when running `tidewater`."""
    
    if ctx.invoked_subcommand is not None:
        return
    
    if not DEFAULT_CONFIG_PATH.exists():
      console.print(f"[yellow]No config found at:[/yellow] [cyan]{DEFAULT_CONFIG_PATH}[/cyan]", soft_wrap=True, highlight=False)
      if Confirm.ask("Create a starter config now?", default=True):
          ctx.invoke(init)
      else:
          console.print("[dim]Okay. You can create one later with the 'init' command.[/dim]")
          raise typer.Exit()
      
      show_startup_status()

    command_map = {
        "1": init,
        "2": run,
        "3": watch,
        "4": dry_run,
        "5": undo,
        "6": stats,
    }

    while True:
        choice = print_welcome()
        if choice == "":
            break

        selected_fn = command_map.get(choice)
        if selected_fn is not None:
            try:
                ctx.invoke(selected_fn)
            except KeyboardInterrupt:
                console.print("\n[yellow]Action interrupted.[/yellow]")
            except typer.Exit as exc:
                if exc.exit_code != 0:
                    console.print(f"[red]Command exited with code {exc.exit_code}.[/red]")
        return_to_menu = Confirm.ask(
            "\nReturn to the command menu?",
            default=True,
        )
        if not return_to_menu:
            break
        
@app.command()
def init(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Create a starter config.toml file with example rules."""
    show_config_location(config_path)
    generateConfig(config_path)
         
    
@app.command()
def run(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Organize files once using configured rules."""
    show_config_location(config_path)
    console.print("[bold blue]Running Tidewater to organize files...[/bold blue]")
    config_file = load_config(config_path)
    organize_files(config_file, is_dry_run = False)  # Call the function to organize files based on the loaded config
    
    # Success message after organizing files if the function completes without errors
    console.print("\n[bold green]File organization complete![/bold green]")
    
    
@app.command()
def watch(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Continuously monitor watched folders and organize new files."""
    show_config_location(config_path)
    config_file = load_config(config_path)
    console.print("[bold green]Watching folders for new files...[/bold green]")
    while True:
        organize_files(config_file, is_dry_run=False)
        time.sleep(5)  # Check for new files every 5 seconds
        
@app.command()
def dry_run(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Preview which files would move without changing anything."""
    show_config_location(config_path)
    config_file= load_config(config_path)
    console.print("[bold yellow]Dry run mode: No files will be moved.[/bold yellow]")
    organize_files(config_file, is_dry_run=True)  # Call the function with dry_run=True. it will simulate the file organization without making any changes.
   
def _load_or_exit(config_path: Path):
       try:
           return load_config(config_path)
       except ConfigError as exc:
           console.print(f"[bold red]Config error:[/bold red] {exc}")
           raise typer.Exit(code=1)
    
@app.command()
def undo(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Revert all file moves from the last run."""
    show_config_location(config_path)
    undo_log_entries: list[dict[str, str]] = []
    ts = _timestamp()
   
    config_file = _load_or_exit(config_path)
    last_run_path = config_file.journal_path.with_suffix(".last_run.json")
    if not last_run_path.exists():
        console.print("[bold yellow]No last run found—nothing to undo.[/bold yellow]")
        return
    
    last_moves = json.loads(last_run_path.read_text(encoding="utf-8"))
    if not last_moves:
        console.print("[bold yellow]Last run is empty—nothing to undo.[/bold yellow]")
        return
    
    reverted = 0
    for entry in reversed(last_moves):
        src = Path(entry["src"])
        dest = Path(entry["dest"])
        
        if not dest.exists():
            console.print(f"[bold red]Missing moved file, skipped:[/bold red] {dest}")
            continue
        
        src.parent.mkdir(parents=True, exist_ok=True)  # Ensure the original directory exists
        shutil.move(str(dest), str(src))  # Move the file back to its original location
        undo_log_entries.append(
            {
                "action": "undone",
                "timestamp": ts,
                "src": str(dest),
                "dest": str(src)
            }
        )
        reverted += 1
    
    # Clear the journal after undoing so a second 'undo' won't replay old entries
    append_history_log(config_file.journal_path, undo_log_entries)
    last_run_path.write_text("[]", encoding="utf-8")
    console.print(f"[bold cyan]Undo complete: {reverted} file(s) restored.[/bold cyan]")
    
    
@app.command()
def stats(config_path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Show summary statistics of organized files."""
    show_config_location(config_path)
    config_file = _load_or_exit(config_path)
    log_path = config_file.journal_path
    
    show_stats(log_path)
    


if __name__ == "__main__":
    app()