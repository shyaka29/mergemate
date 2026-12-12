"""Deterministic CSV reconciliation with explicit conflict policies."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import csv
import json
import os
from pathlib import Path
import tempfile
from typing import Literal


Policy = Literal["keep-existing", "prefer-incoming", "error"]


class MergeError(ValueError):
    """Input data cannot be reconciled safely."""


@dataclass(frozen=True, slots=True)
class Conflict:
    key: str
    column: str
    existing: str
    incoming: str


@dataclass(frozen=True, slots=True)
class MergeResult:
    columns: tuple[str, ...]
    rows: tuple[dict[str, str], ...]
    added: int
    updated: int
    unchanged: int
    conflicts: tuple[Conflict, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "added": self.added,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "conflict_count": len(self.conflicts),
            "columns": list(self.columns),
            "conflicts": [asdict(item) for item in self.conflicts],
        }


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            if not reader.fieldnames:
                raise MergeError(f"{path}: CSV must include a header row")
            headers = list(reader.fieldnames)
            if any(not name.strip() for name in headers):
                raise MergeError(f"{path}: column names cannot be blank")
            if len(set(headers)) != len(headers):
                raise MergeError(f"{path}: duplicate column names are not supported")
            rows: list[dict[str, str]] = []
            for line, row in enumerate(reader, 2):
                if None in row:
                    raise MergeError(f"{path}:{line}: row has more values than the header")
                if any(value is None for value in row.values()):
                    raise MergeError(f"{path}:{line}: row has fewer values than the header")
                rows.append({name: value or "" for name, value in row.items()})
            return headers, rows
    except (OSError, UnicodeError, csv.Error) as exc:
        raise MergeError(f"{path}: could not read CSV: {exc}") from exc


def _index(rows: list[dict[str, str]], key: str, path: Path) -> dict[str, dict[str, str]]:
    indexed: dict[str, dict[str, str]] = {}
    for row_number, row in enumerate(rows, 2):
        value = row.get(key, "")
        normalized = value.strip()
        if not normalized:
            raise MergeError(f"{path}:{row_number}: key column '{key}' cannot be blank")
        if normalized in indexed:
            raise MergeError(f"{path}:{row_number}: duplicate key '{normalized}' in '{key}'")
        indexed[normalized] = row
    return indexed


def reconcile(base_path: Path, incoming_path: Path, key: str, policy: Policy = "keep-existing") -> MergeResult:
    """Merge incoming rows into a base table without silently discarding conflicts."""
    base_columns, base_rows = _read_csv(base_path)
    incoming_columns, incoming_rows = _read_csv(incoming_path)
    if key not in base_columns or key not in incoming_columns:
        raise MergeError(f"key column '{key}' must exist in both CSV headers")
    columns = tuple(base_columns + [name for name in incoming_columns if name not in base_columns])
    base_by_key = _index(base_rows, key, base_path)
    incoming_by_key = _index(incoming_rows, key, incoming_path)
    merged = [dict(row) for row in base_rows]
    row_by_key = {row[key].strip(): row for row in merged}
    conflicts: list[Conflict] = []
    added = updated = unchanged = 0

    for incoming_key, incoming in incoming_by_key.items():
        existing = row_by_key.get(incoming_key)
        if existing is None:
            merged.append({column: incoming.get(column, "") for column in columns})
            added += 1
            continue
        changed = False
        for column in incoming_columns:
            new_value = incoming.get(column, "")
            old_value = existing.get(column, "")
            if not new_value or new_value == old_value:
                continue
            if not old_value:
                existing[column] = new_value
                changed = True
                continue
            conflict = Conflict(incoming_key, column, old_value, new_value)
            conflicts.append(conflict)
            if policy == "prefer-incoming":
                existing[column] = new_value
                changed = True
        if changed:
            updated += 1
        else:
            unchanged += 1

    return MergeResult(columns, tuple(merged), added, updated, unchanged, tuple(conflicts))


def write_csv(path: Path, result: MergeResult) -> None:
    """Write atomically so an interrupted run does not leave a partial output."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            writer = csv.DictWriter(stream, fieldnames=result.columns, extrasaction="ignore", lineterminator="\n")
            writer.writeheader()
            writer.writerows(result.rows)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    except OSError as exc:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise MergeError(f"Could not write {path}: {exc}") from exc


def format_report(result: MergeResult) -> str:
    lines = [
        "# MergeMate report",
        "",
        f"- Added: {result.added}",
        f"- Updated: {result.updated}",
        f"- Unchanged: {result.unchanged}",
        f"- Conflicts: {len(result.conflicts)}",
    ]
    if result.conflicts:
        lines.extend(["", "## Conflicts", ""])
        lines.extend(f"- Key `{item.key}`, column `{item.column}`: `{item.existing}` → `{item.incoming}`" for item in result.conflicts)
    return "\n".join(lines) + "\n"

