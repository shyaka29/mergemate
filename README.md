# MergeMate

MergeMate reconciles two CSV exports using a key column you choose. It preserves the base file's row order, appends new records, fills blank cells, and reports disagreements explicitly. It is designed for data exports that need review before a merge, not for blindly concatenating files.

## Install

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -e .
```

## Example

```powershell
mergemate contacts-old.csv contacts-new.csv --key email --output contacts-merged.csv
mergemate contacts-old.csv contacts-new.csv --key email --output contacts-merged.csv --on-conflict error --json-report
```

Conflict policies:

- `keep-existing` (default): retain the base value and report the disagreement.
- `prefer-incoming`: use the incoming value and report the disagreement.
- `error`: stop without writing output if any non-empty values disagree.

The key must be unique and non-empty in both files. Column order starts with the base header and adds new incoming columns at the end. Output is written atomically to reduce the risk of a partial file.

Run local checks with `python -m unittest discover -s tests -v`. CI checks Python 3.11 through 3.13 and builds a wheel.

## Current scope and roadmap

The current version uses Python's standard CSV parser and works with UTF-8 or UTF-8-with-BOM input. Planned work includes configurable normalization, a visual conflict review mode, multi-file merge plans, and a reusable mapping profile format.

This is an AI-assisted project under active development. Review and understand the code before presenting it as your work.

## License

No license has been selected yet. Ask the maintainer before redistributing or reusing this code.
