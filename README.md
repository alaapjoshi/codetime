# codetime

> A local-only coding time tracker for macOS and Linux.

**Status:** Experimental. Built and self-tested; GUI behavior checked by launch smoke test only. Bug reports welcome.

## About

`codetime` records coding activity while it is watching a project directory.
It polls file modification times, ends a session after two minutes without
detected activity, and stores JSON Lines data only under `~/.codetime`.
It makes no network requests.

## Features

- Watch a project directory for file changes.
- End sessions after a configurable internal 2-minute idle gap.
- Report time by project and programming language.
- Export merged sessions as JSON.
- Use only the Python 3 standard library.

## Install

After first release: `brew install --cask alaapjoshi/tap/codetime`

For a local install:

```sh
make install
```

The launcher is copied to `~/.local/bin/codetime`; add that directory to your
`PATH` if needed.

## Usage

```sh
codetime watch ./my-project
codetime report
codetime report --week
codetime export --json
```

Press Ctrl-C to stop a watcher. A session is written to
`~/.codetime/sessions.jsonl` when it finishes. Set `CODETIME_HOME` to use a
different local data directory, such as a temporary directory in tests.

## How It Works

The watcher snapshots file modification times and repeatedly compares them.
A changed or deleted file starts or continues a session. Sessions separated
by no more than 120 seconds are merged into project totals in reports.
Extensions infer language names; unknown extensions are grouped as Other.
Report and export commands read only the local JSONL file.

## Limitations

Polling detects mtime changes, but cannot know whether a change is a save,
an IDE-generated edit, or a manual edit. File systems and rapid test changes
may have limited timestamp resolution. It does not track editors, terminal
commands, commits, or time spent outside watched directories. Reports use
detected session spans, not a guarantee of continuous typing.

This is a local alternative to the paid WakaTime ($) service. Unlike the paid
alternative, data is not sent to a server and no account or API key is used.

## Contributing

Run the test suite with `make test`. Standard-library Python changes only.

## Author

Alaap Joshi - Computer Science + Data Science, Rutgers University-New Brunswick

## License

MIT
