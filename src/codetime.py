"""Local-only coding time tracker."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator, Sequence


IDLE_SECONDS = 120

LANGUAGES = {
    ".py": "Python", ".pyw": "Python",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript",
    ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "CSS",
    ".json": "JSON", ".jsonl": "JSON",
    ".md": "Markdown", ".markdown": "Markdown",
    ".c": "C", ".h": "C", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".hxx": "C++", ".hpp": "C++",
    ".cs": "C#", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".kts": "Kotlin", ".swift": "Swift",
    ".rb": "Ruby", ".php": "PHP", ".sh": "Shell", ".bash": "Shell",
    ".zsh": "Shell", ".fish": "Shell", ".ps1": "PowerShell",
    ".sql": "SQL", ".yaml": "YAML", ".yml": "YAML",
    ".toml": "TOML", ".xml": "XML", ".vue": "Vue",
    ".svelte": "Svelte", ".lua": "Lua", ".r": "R",
}


@dataclass
class Session:
    project: str
    start: float
    end: float
    languages: dict[str, float] | None = None

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


def infer_language(path: str | Path) -> str:
    name = Path(path).name
    if name.lower() in ("dockerfile",):
        return "Docker"
    if name.lower().startswith("makefile"):
        return "Makefile"
    return LANGUAGES.get(Path(path).suffix.lower(), "Other")


def data_directory() -> Path:
    override = os.environ.get("CODETIME_HOME")
    if override:
        return Path(override).expanduser()
    return Path(os.environ.get("HOME", "~")).expanduser() / ".codetime"


def append_session(session: Session) -> Path:
    directory = data_directory()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "sessions.jsonl"
    record = asdict(session)
    record["languages"] = session.languages or {}
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return target


def read_sessions(directory: str | Path | None = None) -> list[Session]:
    source = Path(directory) if directory is not None else data_directory()
    if source.is_dir():
        source = source / "sessions.jsonl"
    if not source.exists():
        return []
    sessions: list[Session] = []
    with source.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                if "start" not in record or "end" not in record:
                    continue
                sessions.append(Session(
                    project=str(record.get("project", "Unknown")),
                    start=float(record["start"]),
                    end=float(record["end"]),
                    languages=dict(record.get("languages") or {}),
                ))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue
    return sessions


def merge_sessions(
    sessions: Iterable[Session],
    gap_seconds: float = IDLE_SECONDS,
) -> list[Session]:
    """Merge nearby sessions only when project and idle gap are compatible."""
    ordered = sorted(sessions, key=lambda item: (item.project, item.start))
    merged: list[Session] = []
    for session in ordered:
        if not merged:
            merged.append(Session(session.project, session.start, session.end,
                                  dict(session.languages or {})))
            continue
        previous = merged[-1]
        if (previous.project == session.project
                and session.start - previous.end <= gap_seconds
                and session.start >= previous.start):
            previous.end = max(previous.end, session.end)
            languages = previous.languages or {}
            for language, seconds in (session.languages or {}).items():
                languages[language] = languages.get(language, 0.0) + float(seconds)
            previous.languages = languages
        else:
            merged.append(Session(session.project, session.start, session.end,
                                  dict(session.languages or {})))
    return merged


def _iter_files(directory: Path) -> Iterator[tuple[Path, float]]:
    ignored = {".git", ".hg", ".svn", "__pycache__", "node_modules", ".venv", "venv"}
    for root, dirs, files in os.walk(directory):
        dirs[:] = [name for name in dirs if name not in ignored]
        for name in files:
            path = Path(root) / name
            try:
                yield path, path.stat().st_mtime
            except (FileNotFoundError, PermissionError, OSError):
                continue


class Watcher:
    def __init__(self, directory: str | Path, poll_seconds: float = 1.0,
                 idle_seconds: float = IDLE_SECONDS,
                 now=None, writer=append_session):
        self.directory = Path(directory).expanduser().absolute()
        self.poll_seconds = poll_seconds
        self.idle_seconds = idle_seconds
        self.now = now or time.time
        self.writer = writer
        self.snapshots = dict(_iter_files(self.directory))
        self.session_start: float | None = None
        self.session_end: float | None = None
        self.languages: dict[str, float] = {}

    def check_once(self) -> list[Path]:
        current = dict(_iter_files(self.directory))
        changed = [
            path for path, mtime in current.items()
            if path not in self.snapshots or mtime != self.snapshots[path]
        ]
        removed = [path for path in self.snapshots if path not in current]
        self.snapshots = current
        timestamp = float(self.now())

        if removed:
            # A file deletion is coding activity too, and is reported as Other.
            changed = changed + removed

        if changed:
            if self.session_start is None:
                self.session_start = timestamp
            self.session_end = timestamp
            for path in changed:
                language = infer_language(path)
                self.languages[language] = self.languages.get(language, 0.0) + 1.0

        if (self.session_start is not None and self.session_end is not None
                and timestamp - self.session_end >= self.idle_seconds):
            self.finish()
        return changed

    def finish(self) -> Session | None:
        if self.session_start is None or self.session_end is None:
            return None
        session = Session(
            project=self.directory.name,
            start=self.session_start,
            end=self.session_end,
            languages=dict(self.languages),
        )
        self.writer(session)
        self.session_start = None
        self.session_end = None
        self.languages = {}
        return session


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes = _ = divmod(remainder, 60)[0]
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def _week_cutoff(now: float) -> float:
    return now - 7 * 24 * 60 * 60


def report_table(sessions: Iterable[Session], now: float | None = None,
                 week: bool = False) -> str:
    sessions = list(sessions)
    cutoff = _week_cutoff(float(now or time.time())) if week else None
    if cutoff is not None:
        sessions = [item for item in sessions if item.end >= cutoff]
    sessions = merge_sessions(sessions)

    projects: dict[str, float] = {}
    languages: dict[str, float] = {}
    for session in sessions:
        projects[session.project] = projects.get(session.project, 0.0) + session.duration
        for language, seconds in (session.languages or {}).items():
            languages[language] = languages.get(language, 0.0) + float(seconds)

    lines = ["Project             Time", "-----------------   --------"]
    for name in sorted(projects, key=lambda item: (-projects[item], item)):
        lines.append(f"{name:<19} {format_duration(projects[name]):>8}")
    lines.extend(["", "Language            Time", "-----------------   --------"])
    language_times = {
        name: sum(session.duration * float(seconds) / max(
            sum((session.languages or {}).values()), 1.0)
                  for session in sessions)
        for name, seconds in []
    }
    # The watch format stores language event counts. For report duration,
    # allocate session duration proportionally among languages.
    language_times = {}
    for session in sessions:
        counts = session.languages or {}
        total = sum(float(count) for count in counts.values())
        for language, count in counts.items():
            language_times[language] = (
                language_times.get(language, 0.0)
                + session.duration * float(count) / max(total, 1.0)
            )
    for name in sorted(language_times, key=lambda item: (-language_times[item], item)):
        lines.append(f"{name:<19} {format_duration(language_times[name]):>8}")
    return "\n".join(lines)


def export_sessions_json(sessions: Iterable[Session]) -> str:
    records = [asdict(session) for session in merge_sessions(sessions)]
    return json.dumps(records, indent=2, sort_keys=True)


def export_sessions(sessions: Iterable[Session]) -> str:
    return export_sessions_json(sessions)


def watch(directory: str, poll_seconds: float = 1.0,
          idle_seconds: float = IDLE_SECONDS) -> int:
    directory_path = Path(directory).expanduser()
    if not directory_path.is_dir():
        print(f"codetime: directory not found: {directory}", file=sys.stderr)
        return 1
    watcher = Watcher(directory_path, poll_seconds=poll_seconds,
                      idle_seconds=idle_seconds)
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    print(f"Watching {watcher.directory}")
    try:
        while not stopping:
            watcher.check_once()
            time.sleep(watcher.poll_seconds)
    finally:
        watcher.finish()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codetime",
        description="Track local coding time without network access.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    watch_parser = subcommands.add_parser("watch", help="watch a project directory")
    watch_parser.add_argument("directory")
    watch_parser.add_argument("--poll", type=float, default=1.0,
                              help=argparse.SUPPRESS)

    report_parser = subcommands.add_parser("report", help="print coding-time tables")
    report_parser.add_argument("--week", action="store_true")

    export_parser = subcommands.add_parser("export", help="export tracked sessions")
    export_parser.add_argument("--json", action="store_true",
                               dest="json_output", help="write JSON")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "watch":
        return watch(args.directory, poll_seconds=args.poll)
    sessions = read_sessions()
    if args.command == "report":
        print(report_table(sessions, week=args.week))
        return 0
    if args.command == "export":
        if args.json_output:
            print(export_sessions_json(sessions))
            return 0
        print(export_sessions_json(sessions))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
