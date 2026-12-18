# STATUS

## Built

- Python 3 stdlib CLI with `watch`, `report --week`, and `export --json`
- Recursive file-mtime polling with a 2-minute idle session gap
- Local JSON Lines storage under `~/.codetime`
- Project and language reporting
- Session merging for nearby activity
- MIT license, README, Makefile, launcher, and unittest coverage

## Passed

- `python3 -m unittest discover -s tests -v`
- 8 unittest cases pass

## Unverified

- Long-running watcher behavior was not exercised interactively.
- macOS HOME launcher installation was not run.
