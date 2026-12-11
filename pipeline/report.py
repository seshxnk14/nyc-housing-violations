"""Small reporting toolkit shared by the audit checks.

A check returns a ``Section`` holding ``Table`` objects and plain-language
notes. The writer turns sections into one Markdown report, one JSON summary and
one CSV per table, all small enough to share.
"""
from __future__ import annotations

import csv
import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Table:
    name: str            # file-safe identifier
    title: str
    columns: list
    rows: list
    note: str = ""
    max_rows: int = 40   # rows shown in Markdown; the CSV always has all rows


@dataclass
class Section:
    key: str
    title: str
    purpose: str
    tables: list = field(default_factory=list)
    facts: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    seconds: float = 0.0

    def add(self, table: Table) -> Table:
        self.tables.append(table)
        return table


@dataclass
class Context:
    """Everything a check needs: the database and the fixed reference dates."""
    db: sqlite3.Connection
    snapshot: str
    base: str
    reference_dir: Path
    staging_summary: dict

    def query(self, sql: str, params: dict | tuple = ()) -> tuple[list, list]:
        cursor = self.db.execute(sql, params)
        return [d[0] for d in cursor.description], cursor.fetchall()

    def table(self, name: str, title: str, sql: str, params: dict | tuple = (), **kwargs) -> Table:
        columns, rows = self.query(sql, params)
        return Table(name, title, columns, rows, **kwargs)

    def scalar(self, sql: str, params: dict | tuple = ()):
        return self.db.execute(sql, params).fetchone()[0]

    @property
    def dates(self) -> dict:
        return {"snap": self.snapshot, "base": self.base}


def pivot(rows: list, row_label: str, value_fill=0) -> tuple[list, list]:
    """Turn (row_key, column_key, value) triples into a wide table."""
    column_keys = sorted({r[1] for r in rows}, key=str)
    wide: dict = {}
    for row_key, column_key, value in rows:
        wide.setdefault(row_key, {})[column_key] = value
    columns = [row_label] + [str(c) for c in column_keys]
    body = [[k] + [wide[k].get(c, value_fill) for c in column_keys] for k in sorted(wide, key=str)]
    return columns, body


def pct(part, whole, digits: int = 2):
    return round(100.0 * part / whole, digits) if whole else None


def quantile(sorted_values: list, p: float):
    if not sorted_values:
        return None
    return sorted_values[min(len(sorted_values) - 1, int(p * len(sorted_values)))]


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value).replace("|", "/").replace("\n", " ")


def _markdown_table(table: Table) -> str:
    lines = [f"**{table.title}**", ""]
    if table.note:
        lines += [table.note, ""]
    lines.append("| " + " | ".join(str(c) for c in table.columns) + " |")
    lines.append("|" + "|".join("---" for _ in table.columns) + "|")
    for row in table.rows[: table.max_rows]:
        lines.append("| " + " | ".join(_cell(v) for v in row) + " |")
    if len(table.rows) > table.max_rows:
        lines.append("")
        lines.append(f"_{len(table.rows) - table.max_rows:,} more rows in the CSV._")
    return "\n".join(lines)


def write_reports(sections: list, out_dir: Path, header: dict) -> None:
    tables_dir = out_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    summary = {"header": header, "sections": {}}
    parts = [
        "# Citywide data audit",
        "",
        f"- Snapshot date: **{header['snapshot_date']}** (local date the download began). "
        "All ages and windows are measured against it.",
        f"- Coverage base date: **{header['coverage_base_date']}** "
        "(HPD: the file starts from violations open on this date).",
        f"- Violation records staged: **{header['violation_rows']:,}**; "
        f"building records: **{header['building_rows']:,}** ({header['building_file']}).",
        "- \"Open\" and \"closed\" are the administrative statuses recorded in the snapshot. "
        "They are not evidence about the physical condition today.",
        "- Every table below is also saved as `tables/<section>__<name>.csv`.",
        "",
        "## Contents",
        "",
    ]
    parts += [f"{i}. [{s.title}](#{i}-{s.title.lower().replace(' ', '-')})" for i, s in enumerate(sections, 1)]
    for index, section in enumerate(sections, 1):
        parts += ["", f"## {index}. {section.title}", "", section.purpose, ""]
        parts += [f"- {note}" for note in section.notes]
        for table in section.tables:
            parts += ["", _markdown_table(table)]
            with (tables_dir / f"{section.key}__{table.name}.csv").open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(table.columns)
                writer.writerows(table.rows)
        parts += ["", f"_Section runtime: {section.seconds:.1f} s._"]
        summary["sections"][section.key] = {
            "title": section.title,
            "facts": section.facts,
            "notes": section.notes,
            "seconds": round(section.seconds, 1),
        }
    (out_dir / "AUDIT.md").write_text("\n".join(parts) + "\n", encoding="utf-8")
    (out_dir / "audit.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
