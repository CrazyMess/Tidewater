from dataclasses import dataclass, field
from pathlib import Path
import re
import tomllib
from typing import Literal

CollisionPolicy = Literal["rename", "skip"]


class ConfigError(ValueError):
    """Raised when Tidewater's TOML configuration is missing or invalid."""


@dataclass(frozen=True)
class RuleConfig:
    name: str
    destination: str
    extensions: tuple[str, ...] = ()
    regex: str | None = None
    compiled_regex: re.Pattern[str] | None = field(default=None, repr=False, compare=False)
    min_size_kb: float | None = None
    max_size_mb: float | None = None
    min_age_days: float | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ConfigError("Every [[rules]] entry must have a non-empty 'name'.")
        if not self.destination.strip():
            raise ConfigError(f"Rule '{self.name}' is missing a 'destination'.")

        if self.min_size_kb is not None and self.min_size_kb < 0:
            raise ConfigError(f"Rule '{self.name}': 'min_size_kb' cannot be negative.")
        if self.max_size_mb is not None and self.max_size_mb <= 0:
            raise ConfigError(f"Rule '{self.name}': 'max_size_mb' must be greater than 0.")
        if self.min_age_days is not None and self.min_age_days < 0:
            raise ConfigError(f"Rule '{self.name}': 'min_age_days' cannot be negative.")

        if self.regex is not None:
            try:
                compiled = re.compile(self.regex)
            except re.error as exc:
                raise ConfigError(
                    f"Rule '{self.name}' has an invalid regex '{self.regex}': {exc}"
                ) from exc
            object.__setattr__(self, "compiled_regex", compiled)


@dataclass(frozen=True)
class TidewaterConfig:
    watch_folders: tuple[Path, ...]
    journal_path: Path
    on_collision: CollisionPolicy = "rename"
    settle_seconds: float = 2.0
    fallback_destination: str | None = None
    rules: tuple[RuleConfig, ...] = ()


def _expand_path(raw: str) -> Path:
    return Path(raw).expanduser()


def _parse_rules(raw_rules: object) -> tuple[RuleConfig, ...]:
    if raw_rules is None:
        return ()
    if not isinstance(raw_rules, list):
        raise ConfigError("'[[rules]]' must be a list of rule tables.")

    parsed: list[RuleConfig] = []
    for index, entry in enumerate(raw_rules, start=1):
        if not isinstance(entry, dict):
            raise ConfigError(f"Rule #{index} must be a TOML table.")

        raw_exts = entry.get("extensions", [])
        if not isinstance(raw_exts, list) or not all(isinstance(e, str) for e in raw_exts):
            raise ConfigError(f"Rule #{index} 'extensions' must be a list of strings.")
        normalized_exts = tuple(ext.lstrip(".").lower().strip() for ext in raw_exts if ext.strip())

        raw_regex = entry.get("regex")
        if raw_regex is not None and not isinstance(raw_regex, str):
            raise ConfigError(f"Rule '{entry.get('name', index)}' 'regex' must be a string.")

        destination = entry.get("destination")
        if not isinstance(destination, str):
            raise ConfigError(f"Rule '{entry.get('name', index)}' 'destination' must be a string.")

        name = entry.get("name", f"Rule {index}")
        if not isinstance(name, str):
            raise ConfigError(f"Rule #{index} 'name' must be a string.")

        parsed.append(
            RuleConfig(
                name=name,
                destination=destination,
                extensions=normalized_exts,
                regex=raw_regex,
                min_size_kb=entry.get("min_size_kb"),
                max_size_mb=entry.get("max_size_mb"),
                min_age_days=entry.get("min_age_days"),
            )
        )

    return tuple(parsed)


def load_config(config_path: Path) -> TidewaterConfig:
    resolved_path = _expand_path(str(config_path))
    if not resolved_path.is_file():
        raise ConfigError(f"Config file not found: {resolved_path}")

    try:
        with resolved_path.open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML syntax in {resolved_path}: {exc}") from exc

    general = data.get("general")
    if not isinstance(general, dict):
        raise ConfigError("Missing required '[general]' section in config.toml.")

    raw_folders = general.get("watch_folders")
    if not isinstance(raw_folders, list) or not raw_folders:
        raise ConfigError("'[general].watch_folders' must be a non-empty list of folder paths.")
    if not all(isinstance(p, str) and p.strip() for p in raw_folders):
        raise ConfigError("Every entry in '[general].watch_folders' must be a non-empty string.")
    watch_folders = tuple(_expand_path(p) for p in raw_folders)

    raw_journal = general.get("journal_path", "~/.local/share/tidewater/journal.json")
    if not isinstance(raw_journal, str) or not raw_journal.strip():
        raise ConfigError("'[general].journal_path' must be a non-empty string.")
    journal_path = _expand_path(raw_journal)

    on_collision = general.get("on_collision", "rename")
    if on_collision not in ("rename", "skip"):
        raise ConfigError(
            f"'[general].on_collision' must be 'rename' or 'skip', got {on_collision!r}."
        )

    settle_seconds = general.get("settle_seconds", 2.0)
    if isinstance(settle_seconds, bool) or not isinstance(settle_seconds, (int, float)) or settle_seconds < 0:
        raise ConfigError("'[general].settle_seconds' must be a non-negative number.")

    raw_fallback = general.get("fallback_destination")
    fallback_destination: str | None = None
    if raw_fallback is not None:
        if not isinstance(raw_fallback, str):
            raise ConfigError("'[general].fallback_destination' must be a string.")
        fallback_destination = raw_fallback.strip() or None

    rules = _parse_rules(data.get("rules"))
    
    # Return the fully constructed TidewaterConfig object
    return TidewaterConfig(
        watch_folders=watch_folders,
        journal_path=journal_path,
        on_collision=on_collision,
        settle_seconds=float(settle_seconds),
        fallback_destination=fallback_destination,
        rules=rules,
    )