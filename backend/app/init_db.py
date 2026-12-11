"""Create tables (and optionally seed demo data).

Run from the backend folder with the virtual environment active:

    python -m app.init_db --reset --seed     # drop everything, recreate, load demo data
    python -m app.init_db                    # create missing tables only
"""
import argparse
import sys

from sqlalchemy.exc import OperationalError

import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers.auth import ensure_default_users
from app.seed import seed_database


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialise the healthcare database")
    parser.add_argument("--reset", action="store_true", help="DROP all tables first (deletes all data)")
    parser.add_argument("--seed", action="store_true", help="load fictional demo data")
    args = parser.parse_args()

    try:
        with engine.connect():
            pass
    except OperationalError as exc:
        print("ERROR: cannot connect to PostgreSQL.")
        print("  * Is the PostgreSQL service running?")
        print("  * Did you create the database/user (database/create_database.sql)?")
        print("  * Is DATABASE_URL in the project-root .env correct?")
        print(f"  Details: {str(exc.orig).strip()}")
        sys.exit(1)

    if args.reset:
        print("Dropping all tables ...")
        Base.metadata.drop_all(bind=engine)
    print("Creating tables ...")
    Base.metadata.create_all(bind=engine)
    print(f"Tables ready: {', '.join(sorted(Base.metadata.tables))}")

    with SessionLocal() as db:
        created = ensure_default_users(db, settings)
        if created:
            print(f"Created logins: {', '.join(created)} (passwords from ADMIN_/STAFF_/VIEWER_PASSWORD; "
                  "defaults admin123 / staff123 / viewer123 - change them before going public).")

    if args.seed:
        print("Seeding fictional demo data ...")
        with SessionLocal() as db:
            try:
                summary = seed_database(db)
            except RuntimeError as exc:
                print(f"ERROR: {exc}")
                sys.exit(1)
        for key, value in summary.items():
            print(f"  {key:<16} {value}")
    print("Done.")


if __name__ == "__main__":
    main()
