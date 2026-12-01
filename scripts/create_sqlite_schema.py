"""Create the current PSU Volunteer Hub schema in a fresh SQLite database.

This creates tables only. It does not seed demo records or create user accounts.
"""
import argparse
from pathlib import Path
import sys

from flask import Flask
from sqlalchemy import inspect

# Running a file under scripts/ puts that directory, not the repository root, on sys.path.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "database",
        nargs="?",
        default="psu_local.db",
        help="SQLite database file (default: ./psu_local.db)",
    )
    args = parser.parse_args()

    database_path = Path(args.database).expanduser().resolve()
    if database_path.exists() and not database_path.is_file():
        parser.error(f"Database path is not a file: {database_path}")
    database_path.parent.mkdir(parents=True, exist_ok=True)

    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{database_path.as_posix()}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db.init_app(app)

    # Import every model module so SQLAlchemy knows the complete current schema.
    from app.models import (  # noqa: F401
        audit,
        annual_plan,
        event,
        finding_review,
        notification,
        policy,
        simple_hub,
        user,
        workspace,
    )

    with app.app_context():
        inspector = inspect(db.engine)
        if inspector.get_table_names() or inspector.get_view_names():
            parser.error(
                f"Refusing to modify a non-empty database: {database_path}"
            )
        db.create_all()
        tables = inspect(db.engine).get_table_names()

    print(f"Created {len(tables)} tables in {database_path}")


if __name__ == "__main__":
    main()
