#!/usr/bin/env python3
"""KenyaGeo migration checker. This version performs read-only checks."""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "db" / "migrations"
MIGRATION_PATTERN = re.compile(r"^([0-9]{3,})_([a-z0-9][a-z0-9_-]*)\.sql$")
PSQL_TIMEOUT_SECONDS = 30

REQUIRED_COLUMNS = {
    "migration_id",
    "description",
    "checksum_sha256",
    "applied_at",
    "execution_duration_ms",
    "applied_by",
}

REQUIRED_COLUMN_DEFINITIONS = {
    "migration_id": ("character varying(100)", True, ""),
    "description": ("text", True, ""),
    "checksum_sha256": ("character varying(64)", True, ""),
    "applied_at": ("timestamp with time zone", True, "CURRENT_TIMESTAMP"),
    "execution_duration_ms": ("bigint", True, ""),
    "applied_by": ("name", True, "CURRENT_USER"),
}


class MigrationError(Exception):
    pass


def read_migration_description(path):
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise MigrationError(
            f"Migration is not valid UTF-8: {path.name}"
        ) from error

    matches = re.findall(
        r"(?m)^--\s*Migration:\s*(.*?)\s*$",
        source,
    )

    if len(matches) != 1 or not matches[0]:
        raise MigrationError(
            f"{path.name} must contain exactly one non-empty "
            "'-- Migration:' header."
        )

    return matches[0]


def migration_is_draft(path):
    source = path.read_text(encoding="utf-8")
    return any(
        line.strip().startswith("-- This file is a DRAFT.")
        or line.strip().startswith("-- SUPERSEDED DRAFT")
        for line in source.splitlines()
    )


def require_executable_migration(migration):
    if migration["is_draft"]:
        raise MigrationError(
            f"Refusing to execute draft migration: "
            f"{migration['migration_id']}"
        )


def strip_sql_non_code(source, filename):
    output = list(source)
    index = 0
    length = len(source)
    state = "normal"
    block_depth = 0
    dollar_delimiter = None
    escape_string = False

    def blank(position):
        if source[position] not in "\r\n":
            output[position] = " "

    while index < length:
        char = source[index]
        following = source[index + 1] if index + 1 < length else ""

        if state == "normal":
            if char == "-" and following == "-":
                blank(index)
                blank(index + 1)
                index += 2
                state = "line_comment"
                continue

            if char == "/" and following == "*":
                blank(index)
                blank(index + 1)
                index += 2
                block_depth = 1
                state = "block_comment"
                continue

            if char == "'":
                blank(index)
                escape_string = (
                    index > 0
                    and source[index - 1] in "Ee"
                    and (
                        index < 2
                        or not (
                            source[index - 2].isalnum()
                            or source[index - 2] in "_$"
                        )
                    )
                )
                index += 1
                state = "single_quote"
                continue

            if char == '"':
                blank(index)
                index += 1
                state = "double_quote"
                continue

            if char == "$":
                match = re.match(
                    r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$",
                    source[index:],
                )
                if match:
                    dollar_delimiter = match.group(0)
                    for position in range(index, index + len(dollar_delimiter)):
                        blank(position)
                    index += len(dollar_delimiter)
                    state = "dollar_quote"
                    continue

            index += 1
            continue

        if state == "line_comment":
            blank(index)
            if char == "\n":
                state = "normal"
            index += 1
            continue

        if state == "block_comment":
            if char == "/" and following == "*":
                blank(index)
                blank(index + 1)
                block_depth += 1
                index += 2
                continue

            if char == "*" and following == "/":
                blank(index)
                blank(index + 1)
                block_depth -= 1
                index += 2
                if block_depth == 0:
                    state = "normal"
                continue

            blank(index)
            index += 1
            continue

        if state == "single_quote":
            blank(index)

            if escape_string and char == "\\" and index + 1 < length:
                blank(index + 1)
                index += 2
                continue

            if char == "'" and following == "'":
                blank(index + 1)
                index += 2
                continue

            if char == "'":
                state = "normal"
                escape_string = False

            index += 1
            continue

        if state == "double_quote":
            blank(index)

            if char == '"' and following == '"':
                blank(index + 1)
                index += 2
                continue

            if char == '"':
                state = "normal"

            index += 1
            continue

        if state == "dollar_quote":
            if source.startswith(dollar_delimiter, index):
                for position in range(index, index + len(dollar_delimiter)):
                    blank(position)
                index += len(dollar_delimiter)
                state = "normal"
                dollar_delimiter = None
                continue

            blank(index)
            index += 1

    # A line comment may legally end at EOF without a newline.
    if state == "line_comment":
        state = "normal"

    if state != "normal":
        raise MigrationError(
            f"Unterminated SQL {state.replace('_', ' ')} in {filename}."
        )

    return "".join(output)


def validate_migration_sql(path):
    source = path.read_text(encoding="utf-8")

    sql = strip_sql_non_code(source, path.name)

    for line_number, line in enumerate(sql.splitlines(), 1):
        if re.match(r"^\s*\\[^\s]", line):
            raise MigrationError(
                f"PostgreSQL client meta-command found in "
                f"{path.name}:{line_number}."
            )

    forbidden = re.compile(
        r"^\s*(BEGIN|COMMIT|END|ROLLBACK|ABORT)\b"
        r"|^\s*START\s+TRANSACTION\b"
        r"|^\s*PREPARE\s+TRANSACTION\b"
        r"|^\s*SAVEPOINT\b"
        r"|^\s*RELEASE\s+(?:SAVEPOINT\s+)?",
        re.IGNORECASE,
    )

    for statement in sql.split(";"):
        match = forbidden.match(statement)
        if match:
            command = match.group(0).strip().split()[0].upper()
            raise MigrationError(
                f"Transaction-control command {command} is not "
                f"allowed in {path.name}; the migration runner "
                "manages transactions."
            )


def run_psql(sql, database=None):
    executable = shutil.which("psql")
    if not executable:
        raise MigrationError("psql was not found in PATH.")

    command = [
        executable,
        "-X",
        "-q",
        "-A",
        "-t",
        "-F", "\t",
        "-v", "ON_ERROR_STOP=1",
    ]

    if database:
        command.extend(["-d", database])

    command.extend(["-c", sql])

    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=PSQL_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise MigrationError(
            f"PostgreSQL check timed out after "
            f"{PSQL_TIMEOUT_SECONDS} seconds."
        ) from error

    if result.returncode != 0:
        detail = result.stderr.strip() or "Unknown PostgreSQL error."
        raise MigrationError(f"PostgreSQL check failed: {detail}")

    return result.stdout.strip()


def discover_migrations():
    if not MIGRATIONS_DIR.is_dir():
        raise MigrationError(f"Migration directory not found: {MIGRATIONS_DIR}")

    migrations = []
    seen_numbers = set()

    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        match = MIGRATION_PATTERN.fullmatch(path.name)

        if not match:
            raise MigrationError(
                f"Invalid active migration filename: {path.name}"
            )

        number = int(match.group(1))

        if number in seen_numbers:
            raise MigrationError(
                f"Duplicate migration number: {number}"
            )

        seen_numbers.add(number)

        description = read_migration_description(path)
        validate_migration_sql(path)
        is_draft = migration_is_draft(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()

        migrations.append({
            "number": number,
            "migration_id": path.stem,
            "description": description,
            "is_draft": is_draft,
            "path": path,
            "checksum": digest,
        })

    if not migrations:
        raise MigrationError("No active SQL migrations were found.")

    migrations.sort(key=lambda item: item["number"])
    return migrations


def inspect_ledger(database=None):
    state = run_psql(
        "SELECT CASE "
        "WHEN to_regclass('kg_audit.schema_migrations') IS NULL "
        "THEN 'NO_LEDGER' ELSE 'LEDGER' END;",
        database,
    )

    if state == "NO_LEDGER":
        existing_schemas = run_psql(
            "SELECT nspname FROM pg_namespace "
            "WHERE nspname IN ("
            "'kg_ref', 'kg_spatial', 'kg_provenance', "
            "'kg_registry', 'kg_audit'"
            ") ORDER BY nspname;",
            database,
        )

        if existing_schemas:
            raise MigrationError(
                "Migration ledger is absent, but KenyaGeo schemas "
                "already exist: " + ", ".join(existing_schemas.splitlines())
                + ". Database state requires manual investigation."
            )

        return None

    if state != "LEDGER":
        raise MigrationError(f"Unexpected ledger inspection result: {state!r}")

    columns_output = run_psql(
        "SELECT a.attname, "
        "format_type(a.atttypid, a.atttypmod), "
        "a.attnotnull, "
        "COALESCE(pg_get_expr(d.adbin, d.adrelid), '') "
        "FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "LEFT JOIN pg_attrdef d "
        "ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
        "WHERE n.nspname = 'kg_audit' "
        "AND c.relname = 'schema_migrations' "
        "AND a.attnum > 0 AND NOT a.attisdropped "
        "ORDER BY a.attnum;",
        database,
    )

    actual_columns = {}

    for line in filter(None, columns_output.splitlines()):
        parts = line.split("\t")

        if len(parts) != 4:
            raise MigrationError(
                "Could not safely parse migration ledger column metadata."
            )

        name, data_type, not_null, default = parts

        if name in actual_columns:
            raise MigrationError(
                f"Duplicate migration ledger column metadata: {name}"
            )

        actual_columns[name] = (data_type, not_null == "t", default)

    expected_names = set(REQUIRED_COLUMN_DEFINITIONS)
    actual_names = set(actual_columns)

    missing_columns = expected_names - actual_names
    unexpected_columns = actual_names - expected_names

    if missing_columns or unexpected_columns:
        details = []

        if missing_columns:
            details.append("missing: " + ", ".join(sorted(missing_columns)))

        if unexpected_columns:
            details.append("unexpected: " + ", ".join(sorted(unexpected_columns)))

        raise MigrationError(
            "Migration ledger column structure is invalid ("
            + "; ".join(details)
            + ")."
        )

    for name, expected in REQUIRED_COLUMN_DEFINITIONS.items():
        actual = actual_columns[name]

        expected_type, expected_not_null, expected_default = expected
        actual_type, actual_not_null, actual_default = actual

        normalized_default = actual_default.strip().strip("()").upper()
        normalized_expected = expected_default.strip().strip("()").upper()

        if (
            actual_type != expected_type
            or actual_not_null != expected_not_null
            or normalized_default != normalized_expected
        ):
            raise MigrationError(
                f"Migration ledger column {name!r} has an invalid definition: "
                f"type={actual_type!r}, not_null={actual_not_null}, "
                f"default={actual_default!r}."
            )

    constraints_output = run_psql(
        "SELECT "
        "EXISTS ("
        "SELECT 1 FROM pg_constraint "
        "WHERE conrelid = 'kg_audit.schema_migrations'::regclass "
        "AND contype = 'p' "
        "AND conkey = ARRAY[("
        "SELECT attnum FROM pg_attribute "
        "WHERE attrelid = 'kg_audit.schema_migrations'::regclass "
        "AND attname = 'migration_id' "
        "AND NOT attisdropped"
        ")]::smallint[] "
        "AND convalidated"
        "), "
        "EXISTS ("
        "SELECT 1 FROM pg_constraint "
        "WHERE conrelid = 'kg_audit.schema_migrations'::regclass "
        "AND contype = 'c' AND convalidated "
        "AND translate("
        "replace(lower(pg_get_expr(conbin, conrelid)), '::text', ''), "
        "' ()', '') = 'checksum_sha256~''^[0-9a-f]{64}$'''"
        "), "
        "EXISTS ("
        "SELECT 1 FROM pg_constraint "
        "WHERE conrelid = 'kg_audit.schema_migrations'::regclass "
        "AND contype = 'c' AND convalidated "
        "AND translate("
        "replace(lower(pg_get_expr(conbin, conrelid)), '::bigint', ''), "
        "' ()', '') = 'execution_duration_ms>=0'"
        ");",
        database,
    )

    constraint_flags = constraints_output.strip().split("\t")

    if constraint_flags != ["t", "t", "t"]:
        raise MigrationError(
            "Migration ledger integrity constraints are missing or invalid "
            "(expected migration_id primary key, validated SHA-256 format "
            "check, and validated non-negative execution duration check)."
        )

    rows_output = run_psql(
        "SELECT migration_id, checksum_sha256 "
        "FROM kg_audit.schema_migrations "
        "ORDER BY migration_id;",
        database,
    )

    ledger = {}

    for line in filter(None, rows_output.splitlines()):
        parts = line.split("\t")

        if len(parts) != 2:
            raise MigrationError("Could not safely parse a migration ledger row.")

        migration_id, checksum = parts

        if migration_id in ledger:
            raise MigrationError(
                f"Duplicate migration ledger entry: {migration_id}"
            )

        ledger[migration_id] = checksum

    return ledger


def check(database=None):
    migrations = discover_migrations()
    ledger = inspect_ledger(database)

    print("\nKENYAGEO MIGRATION CHECK")
    print("=" * 60)

    if ledger is None:
        print("Database migration ledger: not present (fresh installation).")
    elif not ledger:
        print("Database migration ledger: present but empty.")
    else:
        print(f"Database migration ledger: {len(ledger)} recorded migration(s).")

    recorded = ledger if ledger is not None else {}
    active_ids = {item["migration_id"] for item in migrations}
    unknown_ids = set(recorded) - active_ids

    if unknown_ids:
        raise MigrationError(
            "Database contains migrations absent from the active directory: "
            + ", ".join(sorted(unknown_ids))
            + ". Their history must be reconciled explicitly."
        )

    pending = []
    earlier_pending = False

    for item in migrations:
        migration_id = item["migration_id"]
        checksum = item["checksum"]

        print(f"\n{migration_id}")
        print(f"  SHA-256: {checksum}")

        if item["is_draft"]:
            print("  Execution: BLOCKED (DRAFT)")

        if migration_id not in recorded:
            print("  Status: PENDING (not applied)")
            pending.append(migration_id)
            earlier_pending = True
            continue

        if earlier_pending:
            raise MigrationError(
                f"Migration history is out of order: {migration_id} "
                "is recorded as applied after an earlier pending migration."
            )

        recorded_checksum = recorded[migration_id]

        if recorded_checksum != checksum:
            raise MigrationError(
                f"CHECKSUM MISMATCH for {migration_id}. "
                "An applied migration must not be silently modified."
            )

        print("  Status: APPLIED (checksum verified)")

    print("\n" + "=" * 60)
    print(f"Active migrations: {len(migrations)}")
    print(f"Applied migrations: {len(migrations) - len(pending)}")
    print(f"Pending migrations: {len(pending)}")

    if pending:
        print("Pending order: " + ", ".join(pending))

    print("\nPASS: Read-only migration checks completed.")
    print("No migration SQL was executed.")


def main():
    parser = argparse.ArgumentParser(
        description="KenyaGeo migration integrity checker."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check migration files and database history without applying SQL.",
    )
    parser.add_argument(
        "--database",
        help="Optional PostgreSQL database name. Otherwise use libpq defaults.",
    )

    args = parser.parse_args()

    if not args.check:
        parser.error("Only --check is available in this initial version.")

    try:
        check(args.database)
    except MigrationError as error:
        print(f"\nFAIL: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
