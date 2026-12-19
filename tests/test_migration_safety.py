import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.migrate import (
    MigrationError,
    check,
    discover_migrations,
    inspect_ledger,
    migration_is_draft,
    require_executable_migration,
    run_psql,
    validate_migration_sql,
)


ROOT = Path(__file__).resolve().parents[1]


class MigrationSafetyTests(unittest.TestCase):

    def test_psql_timeout_is_reported_as_migration_error(self):
        timeout_error = subprocess.TimeoutExpired(
            cmd="psql",
            timeout=30,
        )

        with patch("scripts.migrate.shutil.which", return_value="/usr/bin/psql"):
            with patch(
                "scripts.migrate.subprocess.run",
                side_effect=timeout_error,
            ) as mocked_run:
                with self.assertRaisesRegex(
                    MigrationError,
                    "timed out after 30 seconds",
                ):
                    run_psql("SELECT 1;", database="kenyageo")

        mocked_run.assert_called_once()
        self.assertEqual(mocked_run.call_args.kwargs["timeout"], 30)

    def test_inspect_ledger_accepts_valid_structure_and_constraints(self):
        columns = [
            "migration_id\tcharacter varying(100)\tt\t",
            "description\ttext\tt\t",
            "checksum_sha256\tcharacter varying(64)\tt\t",
            "applied_at\ttimestamp with time zone\tt\tCURRENT_TIMESTAMP",
            "execution_duration_ms\tbigint\tt\t",
            "applied_by\tname\tt\tCURRENT_USER",
        ]
        checksum = hashlib.sha256(b"example").hexdigest()

        with patch(
            "scripts.migrate.run_psql",
            side_effect=[
                "LEDGER",
                "\n".join(columns),
                "t\tt\tt",
                f"001_example\t{checksum}",
            ],
        ) as mocked_run:
            ledger = inspect_ledger(database="unused_test_database")

        self.assertEqual(ledger, {"001_example": checksum})
        self.assertEqual(mocked_run.call_count, 4)

    def test_inspect_ledger_rejects_missing_integrity_constraint(self):
        columns = [
            "migration_id\tcharacter varying(100)\tt\t",
            "description\ttext\tt\t",
            "checksum_sha256\tcharacter varying(64)\tt\t",
            "applied_at\ttimestamp with time zone\tt\tCURRENT_TIMESTAMP",
            "execution_duration_ms\tbigint\tt\t",
            "applied_by\tname\tt\tCURRENT_USER",
        ]

        with patch(
            "scripts.migrate.run_psql",
            side_effect=["LEDGER", "\n".join(columns), "t\tf\tt"],
        ) as mocked_run:
            with self.assertRaisesRegex(
                MigrationError,
                "integrity constraints are missing or invalid",
            ):
                inspect_ledger(database="unused_test_database")

        self.assertEqual(mocked_run.call_count, 3)

    def test_canonical_baseline_is_detected_as_draft(self):
        migration = ROOT / "db/migrations/001_initial_schema.sql"
        self.assertTrue(migration_is_draft(migration))

    def test_superseded_draft_migration_is_detected_as_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = Path(directory) / "002_superseded.sql"
            migration.write_text(
                "-- SUPERSEDED DRAFT — DO NOT EXECUTE.\\nSELECT 1;\\n",
                encoding="utf-8",
            )
            self.assertTrue(migration_is_draft(migration))

    def test_non_draft_migration_is_detected_correctly(self):
        with tempfile.TemporaryDirectory() as directory:
            migration = Path(directory) / "002_example.sql"
            migration.write_text(
                "-- Migration: Example\nSELECT 1;\n",
                encoding="utf-8",
            )
            self.assertFalse(migration_is_draft(migration))

    def test_execution_guard_rejects_draft(self):
        migration = {
            "migration_id": "001_initial_schema",
            "is_draft": True,
        }
        with self.assertRaisesRegex(
            MigrationError,
            "Refusing to execute draft migration",
        ):
            require_executable_migration(migration)

    def test_execution_guard_allows_non_draft(self):
        migration = {
            "migration_id": "002_example",
            "is_draft": False,
        }
        self.assertIsNone(require_executable_migration(migration))


    def write_migration(self, directory, filename):
        path = Path(directory) / filename
        path.write_text(
            f"-- Migration: {path.stem}\nSELECT 1;\n",
            encoding="utf-8",
        )
        return path

    def test_duplicate_migration_numbers_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.write_migration(directory, "001_first.sql")
            self.write_migration(directory, "001_second.sql")

            with patch("scripts.migrate.MIGRATIONS_DIR", Path(directory)):
                with self.assertRaisesRegex(
                    MigrationError,
                    "Duplicate migration number",
                ):
                    discover_migrations()

    def test_checksum_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.write_migration(directory, "001_example.sql")

            with patch("scripts.migrate.MIGRATIONS_DIR", Path(directory)):
                with patch(
                    "scripts.migrate.inspect_ledger",
                    return_value={"001_example": "0" * 64},
                ):
                    with self.assertRaisesRegex(
                        MigrationError,
                        "CHECKSUM MISMATCH",
                    ):
                        check()

    def test_out_of_order_migration_history_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.write_migration(directory, "001_first.sql")
            second = self.write_migration(directory, "002_second.sql")
            second_checksum = hashlib.sha256(second.read_bytes()).hexdigest()

            with patch("scripts.migrate.MIGRATIONS_DIR", Path(directory)):
                with patch(
                    "scripts.migrate.inspect_ledger",
                    return_value={"002_second": second_checksum},
                ):
                    with self.assertRaisesRegex(
                        MigrationError,
                        "history is out of order",
                    ):
                        check()

    def test_unknown_recorded_migration_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.write_migration(directory, "001_example.sql")

            with patch("scripts.migrate.MIGRATIONS_DIR", Path(directory)):
                with patch(
                    "scripts.migrate.inspect_ledger",
                    return_value={"999_unknown": "0" * 64},
                ):
                    with self.assertRaisesRegex(
                        MigrationError,
                        "absent from the active directory",
                    ):
                        check()


    def validate_sql_text(self, directory, content):
        path = Path(directory) / "validator_example.sql"
        path.write_text(content, encoding="utf-8")
        validate_migration_sql(path)

    def test_validator_rejects_transaction_control(self):
        commands = [
            "BEGIN;",
            "COMMIT;",
            "ROLLBACK;",
            "START TRANSACTION;",
            "SAVEPOINT example;",
        ]
        for command in commands:
            with self.subTest(command=command):
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(
                        MigrationError,
                        "Transaction-control command",
                    ):
                        self.validate_sql_text(
                            directory,
                            f"-- Migration: Example\n{command}\n",
                        )

    def test_validator_rejects_psql_meta_commands(self):
        commands = [r"\connect otherdb", r"\! echo unsafe"]
        for command in commands:
            with self.subTest(command=command):
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(
                        MigrationError,
                        "PostgreSQL client meta-command",
                    ):
                        self.validate_sql_text(
                            directory,
                            f"-- Migration: Example\n{command}\n",
                        )

    def test_validator_allows_meta_command_text_inside_sql_string(self):
        sql = (
            "-- Migration: Example\n"
            "SELECT '\n"
            "\\connect otherdb\n"
            "';\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            self.validate_sql_text(directory, sql)

    def test_validator_allows_backslash_text_inside_dollar_quote(self):
        sql = (
            "-- Migration: Example\n"
            "CREATE FUNCTION public.example_meta_text()\n"
            "RETURNS text\n"
            "LANGUAGE sql\n"
            "AS $function$\n"
            "SELECT '\n"
            "\\connect otherdb\n"
            "';\n"
            "$function$;\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            self.validate_sql_text(directory, sql)

    def test_validator_allows_begin_inside_dollar_quoted_function(self):
        sql = """-- Migration: Example
CREATE FUNCTION public.example_function()
RETURNS void
LANGUAGE plpgsql
AS $function$
BEGIN
    PERFORM 1;
END;
$function$;
"""
        with tempfile.TemporaryDirectory() as directory:
            self.validate_sql_text(directory, sql)

    def test_validator_rejects_unterminated_sql_constructs(self):
        cases = [
            ("single quote", "SELECT 'unfinished"),
            ("block comment", "SELECT 1; /* unfinished"),
            ("dollar quote", "SELECT $function$ BEGIN;"),
        ]
        for label, sql in cases:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaisesRegex(
                        MigrationError,
                        "Unterminated SQL",
                    ):
                        self.validate_sql_text(
                            directory,
                            f"-- Migration: Example\n{sql}",
                        )

    def test_validator_allows_line_comment_at_eof(self):
        sql = "-- Migration: Example\nSELECT 1;\n-- valid final comment"
        with tempfile.TemporaryDirectory() as directory:
            self.validate_sql_text(directory, sql)

    def test_validator_preserves_newlines_after_comments(self):
        sql = "-- Migration: Example\nCOMMIT;\n"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(
                MigrationError,
                "Transaction-control command COMMIT",
            ):
                self.validate_sql_text(directory, sql)


    def test_validator_detects_commit_after_standard_string(self):
        sql = "-- Migration: Example\nSELECT 'backslash\\';\nCOMMIT;\n"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(
                MigrationError,
                "Transaction-control command COMMIT",
            ):
                self.validate_sql_text(directory, sql)

    def test_validator_allows_escaped_quote_in_e_string(self):
        sql = "-- Migration: Example\nSELECT E'it\\'s safe';\nSELECT 1;\n"
        with tempfile.TemporaryDirectory() as directory:
            self.validate_sql_text(directory, sql)


if __name__ == "__main__":
    unittest.main()
