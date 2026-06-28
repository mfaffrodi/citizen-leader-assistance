#!/usr/bin/env python3
"""Initialize PostgreSQL database for WargaKita."""

import subprocess
import sys

DB_NAME = "wargakita"
DB_USER = "wargakita"
DB_PASS = "wargakita"


def run_sql(sql: str, db: str = "postgres") -> None:
    subprocess.run(["sudo", "-u", "postgres", "psql", "-d", db, "-c", sql], check=True)


def main():
    try:
        run_sql(f"SELECT 1 FROM pg_roles WHERE rolname='{DB_USER}'")
    except subprocess.CalledProcessError:
        pass

    result = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-tAc", f"SELECT 1 FROM pg_roles WHERE rolname='{DB_USER}'"],
        capture_output=True, text=True,
    )
    if result.stdout.strip() != "1":
        run_sql(f"CREATE USER {DB_USER} WITH PASSWORD '{DB_PASS}';")

    result = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-tAc", f"SELECT 1 FROM pg_database WHERE datname='{DB_NAME}'"],
        capture_output=True, text=True,
    )
    if result.stdout.strip() != "1":
        run_sql(f"CREATE DATABASE {DB_NAME} OWNER {DB_USER};")

    run_sql("CREATE EXTENSION IF NOT EXISTS postgis;", db=DB_NAME)
    run_sql(f"GRANT ALL PRIVILEGES ON DATABASE {DB_NAME} TO {DB_USER};", db="postgres")
    print(f"Database {DB_NAME} ready with PostGIS extension.")


if __name__ == "__main__":
    main()
