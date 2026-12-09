import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

SOURCE_DB = BASE_DIR / "aptitudepro.db"
OUTPUT_DB = BASE_DIR / "aptitudepro_questions_only_export.db"


def export_questions():

    if not SOURCE_DB.exists():
        print("ERROR: Original database not found.")
        return

    if OUTPUT_DB.exists():
        print("ERROR: Export file already exists.")
        print("Rename or move the existing export before running again.")
        return

    source = sqlite3.connect(
        f"file:{SOURCE_DB.as_posix()}?mode=ro",
        uri=True
    )

    destination = sqlite3.connect(OUTPUT_DB)

    try:
        schema = source.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'questions'
        """).fetchone()

        if not schema:
            print("ERROR: Questions table not found.")
            return

        destination.execute(schema[0])

        rows = source.execute(
            "SELECT * FROM questions"
        ).fetchall()

        columns = [
            row[1]
            for row in source.execute(
                "PRAGMA table_info(questions)"
            ).fetchall()
        ]

        column_names = ", ".join(
            '"' + name.replace('"', '""') + '"'
            for name in columns
        )

        placeholders = ", ".join(
            "?" for _ in columns
        )

        destination.executemany(
            f"""
            INSERT INTO questions ({column_names})
            VALUES ({placeholders})
            """,
            rows
        )

        indexes = source.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'index'
              AND tbl_name = 'questions'
              AND sql IS NOT NULL
        """).fetchall()

        for index in indexes:
            destination.execute(index[0])

        destination.commit()

        print("\n========== EXPORT COMPLETE ==========")
        print("Questions exported:", len(rows))
        print("Output:", OUTPUT_DB.name)
        print("User accounts: NOT INCLUDED")
        print("Quiz history: NOT INCLUDED")
        print("Original database: UNCHANGED")
        print("=====================================")

    except Exception as error:
        destination.rollback()
        print("Export failed:", error)

    finally:
        source.close()
        destination.close()


if __name__ == "__main__":
    export_questions()
