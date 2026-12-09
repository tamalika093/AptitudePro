import sqlite3
import os

DATABASE = "aptitudepro.db"


def migrate():
    if not os.path.exists(DATABASE):
        print("ERROR: Database file not found.")
        return

    conn = sqlite3.connect(DATABASE)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        # Check existing users columns.
        user_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }

        if "is_admin" not in user_columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0
            """)
            print("Added is_admin column to users.")

        # Check existing question columns.
        question_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(questions)").fetchall()
        }

        if "review_status" not in question_columns:
            conn.execute("""
                ALTER TABLE questions
                ADD COLUMN review_status TEXT NOT NULL DEFAULT 'pending'
            """)
            print("Added review_status column to questions.")

        # Preserve all existing active questions as approved.
        conn.execute("""
            UPDATE questions
            SET review_status = 'approved'
            WHERE is_active = 1
        """)

        # Create an index for efficient admin filtering.
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_questions_review_status
            ON questions(review_status, category, topic)
        """)

        conn.commit()

        print("\n========== ADMIN MIGRATION COMPLETE ==========")

        user_count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        admin_count = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_admin = 1"
        ).fetchone()[0]

        print("Total users:", user_count)
        print("Existing admins:", admin_count)

        print("\nQuestion review status:")

        statuses = conn.execute("""
            SELECT review_status, COUNT(*)
            FROM questions
            GROUP BY review_status
            ORDER BY review_status
        """).fetchall()

        for status, count in statuses:
            print(f"{status}: {count}")

        print("\nActive questions:", conn.execute(
            "SELECT COUNT(*) FROM questions WHERE is_active = 1"
        ).fetchone()[0])

        print("\nDatabase migration successful.")

    except Exception as error:
        conn.rollback()
        print("Migration failed:", error)
        print("Database changes have been rolled back.")

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
