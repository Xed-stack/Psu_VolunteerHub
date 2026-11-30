"""Isolated Phase D migration rehearsal on a disposable legacy SQLite file.

Never opens psu_local_hub.db or any configured/operational database. The real
``migrate-consolidated-design`` CLI is invoked through a minimal Flask app whose
only extension is SQLAlchemy, so create_app() startup seeding cannot pre-create
the schema under test.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine.url import make_url

PROJECT = Path(__file__).resolve().parents[2]
TEMP = Path(r"C:\Users\arlro\AppData\Local\Temp\opencode")
DB_PATH = TEMP / "phase_d_rehearsal.db"
CLI_MODULE = TEMP / "phase_d_rehearsal_cli_app.py"
PYTHON = PROJECT / ".venv" / "Scripts" / "python.exe"

# Pre-Phase-A Simple Hub shape: the 11 base tables the migration requires,
# legacy column names, and one sample row per legacy-bearing table.
LEGACY_TABLES = {
    "campuses": "(id INTEGER PRIMARY KEY, name TEXT, code TEXT)",
    "users": "(id INTEGER PRIMARY KEY, name TEXT, email TEXT, role TEXT, campus_id INTEGER)",
    "events": "(id INTEGER PRIMARY KEY, title TEXT, date TEXT, campus_id INTEGER, lifecycle_status TEXT)",
    "hub_call_memoranda": "(id INTEGER PRIMARY KEY, title TEXT, planning_reference_title TEXT, "
                          "planning_reference_identifier TEXT, university_activity_target INTEGER)",
    "hub_proposal_calls": "(id INTEGER PRIMARY KEY, title TEXT, commitment INTEGER)",
    "hub_department_proposals": "(id INTEGER PRIMARY KEY, title TEXT, correction_deadline TEXT)",
    "hub_masterlists": "(id INTEGER PRIMARY KEY, name TEXT)",
    "hub_approval_records": "(id INTEGER PRIMARY KEY, approval_reference TEXT, approval_date TEXT, "
                            "proposal_version INTEGER, approval_document_id INTEGER)",
    "hub_activity_links": "(id INTEGER PRIMARY KEY, activity_id INTEGER, cycle_year INTEGER)",
    "hub_reports": "(id INTEGER PRIMARY KEY, reference TEXT, year INTEGER)",
    "hub_report_items": "(id INTEGER PRIMARY KEY, report_id INTEGER, indicator_codes TEXT)",
}

LEGACY_ROWS = {
    "campuses": (1, "Lingayen", "LINGAYEN"),
    "users": (1, "Legacy Coordinator", "legacy@example.test", "coordinator", 1),
    "events": (1, "Legacy Activity", "2026-12-20 09:00:00", 1, "approved"),
    "hub_call_memoranda": (1, "Legacy Call", "Legacy Planning Title", "LEG-2026-01", 12),
    "hub_proposal_calls": (1, "Legacy Proposal Call", 5),
    "hub_department_proposals": (1, "Legacy Department Proposal", "2026-11-30 17:00:00"),
    "hub_masterlists": (1, "Legacy Masterlist"),
    "hub_approval_records": (1, "APR-LEG-1", "2026-11-01", 2, 9),
    "hub_activity_links": (1, 1, 2026),
    "hub_reports": (1, "RPT-LEG-1", 2026),
    "hub_report_items": (1, 1, "EDU,ENV"),
}

EXPECTED_COLUMNS = {
    "hub_call_memoranda": ("planning_reference", "planning_reference_id", "university_target"),
    "hub_proposal_calls": ("campus_commitment",),
    "hub_department_proposals": ("college", "department", "unit_verified", "uncatalogued", "return_deadline"),
    "hub_approval_records": ("approval_identifier", "decision_date", "covered_revision", "batch_document_id"),
    "hub_activity_links": ("campus", "unit", "annual_cycle", "participant_clearance", "calendar_reference"),
    "hub_reports": ("supersedes_id", "reporting_deadline_reference", "ovprei_receipt_reference",
                    "ovprei_receipt_at", "exclusions", "consolidated"),
    "hub_report_items": ("category_codes", "beneficiary_encounters", "distinct_person_supported"),
}

BACKFILLS = {
    "hub_call_memoranda": {"planning_reference": "Legacy Planning Title",
                           "planning_reference_id": "LEG-2026-01", "university_target": 12},
    "hub_proposal_calls": {"campus_commitment": 5},
    "hub_department_proposals": {"return_deadline": "2026-11-30 17:00:00"},
    "hub_approval_records": {"approval_identifier": "APR-LEG-1", "decision_date": "2026-11-01",
                             "covered_revision": 2, "batch_document_id": 9},
    "hub_activity_links": {"annual_cycle": 2026},
    "hub_report_items": {"category_codes": "EDU,ENV"},
}


def build_legacy_schema(path: Path) -> None:
    if path.exists():
        path.unlink()
    connection = sqlite3.connect(path)
    try:
        for name, definition in LEGACY_TABLES.items():
            connection.execute(f"CREATE TABLE {name} {definition}")
            placeholders = ", ".join("?" for _ in LEGACY_ROWS[name])
            connection.execute(f"INSERT INTO {name} VALUES ({placeholders})", LEGACY_ROWS[name])
        connection.commit()
    finally:
        connection.close()


def write_cli_module(database: str) -> None:
    uri = "sqlite:///" + database
    CLI_MODULE.write_text(
        "from flask import Flask\n"
        "from app.models import db\n"
        "from app.commands import register_commands\n"
        f"app = Flask(__name__)\n"
        f"app.config.update(SQLALCHEMY_DATABASE_URI={uri!r}, SECRET_KEY='phase-d-rehearsal')\n"
        "db.init_app(app)\n"
        "register_commands(app)\n",
        encoding="utf-8",
    )


def invoke(database: str, *flags: str) -> str:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join((str(TEMP), str(PROJECT), env.get("PYTHONPATH", "")))
    command = [str(PYTHON), "-m", "flask", "--app", CLI_MODULE.stem,
               "migrate-consolidated-design", "--database", database, *flags]
    result = subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, text=True)
    print("$", " ".join(command))
    print(result.stdout.rstrip() or result.stderr.rstrip())
    if result.returncode != 0:
        raise SystemExit(f"CLI failed with exit {result.returncode}")
    return result.stdout


def inspect_schema(path: Path) -> dict:
    connection = sqlite3.connect(path)
    try:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        columns = {table: {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
                   for table in sorted(tables)}
        rows = {table: connection.execute(f"SELECT * FROM {table}").fetchall()
                for table in sorted(LEGACY_TABLES)}
        legacy_intact = all(any(value in rows[table][0] for value in LEGACY_ROWS[table])
                            for table in LEGACY_ROWS)
        backfilled = {}
        for table, mapping in BACKFILLS.items():
            names = [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]
            values = dict(zip(names, rows[table][0]))
            backfilled[table] = {column: values.get(column) == expected
                                 for column, expected in mapping.items()}
        return {
            "table_count": len(tables),
            "new_tables": sorted(tables - set(LEGACY_TABLES)),
            "columns_added": {table: [column for column in expected
                                      if column in columns[table]]
                              for table, expected in EXPECTED_COLUMNS.items()},
            "legacy_row_count": {table: len(rows[table]) for table in LEGACY_ROWS},
            "legacy_values_intact": legacy_intact,
            "backfills_correct": backfilled,
        }
    finally:
        connection.close()


def main() -> None:
    build_legacy_schema(DB_PATH)
    uri = "sqlite:///" + DB_PATH.as_posix()
    database = make_url(uri).database
    print("Disposable database:", DB_PATH)
    print("Exact --database value:", database)
    write_cli_module(database)

    dry = invoke(database, "--dry-run")
    before = inspect_schema(DB_PATH)
    apply_first = invoke(database)
    after_first = inspect_schema(DB_PATH)
    apply_second = invoke(database)
    after_second = inspect_schema(DB_PATH)

    def count(output: str) -> int:
        for line in reversed(output.splitlines()):
            if "schema changes" in line:
                return int(line.rsplit(":", 1)[1].split()[0])
        return -1

    report = {
        "dry_run_changes": count(dry),
        "legacy_before": {"table_count": before["table_count"],
                          "rows": before["legacy_row_count"]},
        "first_apply_changes": count(apply_first),
        "second_apply_changes": count(apply_second),
        "schema_after_first": after_first,
        "schema_unchanged_on_rerun": after_first == after_second,
    }
    print("\nREHEARSAL REPORT")
    print(json.dumps(report, indent=2))

    assert report["dry_run_changes"] > 0
    assert before["table_count"] == len(LEGACY_TABLES)
    assert report["first_apply_changes"] == report["dry_run_changes"]
    assert report["second_apply_changes"] == 0
    assert after_first["legacy_values_intact"]
    assert all(all(matches.values()) for matches in after_first["backfills_correct"].values())
    assert all(len(columns) == len(expected)
               for columns, expected in zip(after_first["columns_added"].values(),
                                            EXPECTED_COLUMNS.values()))
    assert report["schema_unchanged_on_rerun"]
    print("PASS: additive migration upgraded the legacy file, retained rows, and was idempotent.")


if __name__ == "__main__":
    main()
