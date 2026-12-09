import argparse
import csv
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "aptitudepro.db"
DEFAULT_CSV = BASE_DIR / "mathqa_review_batch_002_reviewed.csv"

ALLOWED_TOPICS = {
    "percentage",
    "profit-and-loss",
    "simple-and-compound-interest",
    "time-and-work",
    "speed-time-distance",
    "ratio-and-proportion",
    "average",
}


def normalize(value):
    return " ".join(str(value or "").strip().lower().split())


def main():
    parser = argparse.ArgumentParser(
        description="Validate and approve reviewed MathQA Batch 2 questions."
    )
    parser.add_argument(
        "--csv",
        default=str(DEFAULT_CSV),
        help="Path to the reviewed CSV file."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually activate approved questions. Without this flag, only preview."
    )
    args = parser.parse_args()

    csv_path = Path(args.csv).resolve()

    if not DATABASE.exists():
        raise SystemExit(
            f"Database not found: {DATABASE}\n"
            "Place this script in the AptitudePro project folder."
        )

    if not csv_path.exists():
        raise SystemExit(
            f"Reviewed CSV not found: {csv_path}\n"
            "Place the reviewed CSV in the AptitudePro project folder "
            "or pass its path with --csv."
        )

    with csv_path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required = {
            "ID", "Question", "Options", "Correct Answer", "Approved Topic"
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"CSV is missing required columns: {sorted(missing)}")
        rows = list(reader)

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    try:
        approved = []
        skipped_blank = []
        already_active = []
        errors = []

        for csv_row in rows:
            raw_id = (csv_row.get("ID") or "").strip()
            approved_topic = (csv_row.get("Approved Topic") or "").strip()

            if not raw_id:
                errors.append("A CSV row has no ID.")
                continue

            try:
                question_id = int(raw_id)
            except ValueError:
                errors.append(f"Invalid question ID: {raw_id}")
                continue

            if not approved_topic:
                skipped_blank.append(question_id)
                continue

            if approved_topic not in ALLOWED_TOPICS:
                errors.append(
                    f"ID {question_id}: invalid Approved Topic "
                    f"'{approved_topic}'."
                )
                continue

            db_row = conn.execute(
                """
                SELECT id, category, topic, question, options, answer,
                       source, is_active
                FROM questions
                WHERE id = ?
                """,
                (question_id,)
            ).fetchone()

            if db_row is None:
                errors.append(f"ID {question_id}: not found in the database.")
                continue

            if db_row["source"] != "allenai/math_qa":
                errors.append(
                    f"ID {question_id}: source is not allenai/math_qa."
                )
                continue

            if db_row["is_active"]:
                already_active.append(question_id)
                continue

            if normalize(db_row["question"]) != normalize(csv_row.get("Question")):
                errors.append(
                    f"ID {question_id}: CSV question does not match database."
                )
                continue

            try:
                db_options = json.loads(db_row["options"])
                csv_options = json.loads(csv_row.get("Options") or "{}")
            except (TypeError, json.JSONDecodeError):
                errors.append(f"ID {question_id}: options are not valid JSON.")
                continue

            if db_options != csv_options:
                errors.append(
                    f"ID {question_id}: CSV options do not match database."
                )
                continue

            db_answer = str(db_row["answer"]).strip().upper()
            csv_answer = str(csv_row.get("Correct Answer") or "").strip().upper()

            if db_answer != csv_answer:
                errors.append(
                    f"ID {question_id}: CSV answer does not match database."
                )
                continue

            if not isinstance(db_options, dict) or len(db_options) < 4:
                errors.append(
                    f"ID {question_id}: fewer than four valid options."
                )
                continue

            if db_answer not in db_options:
                errors.append(
                    f"ID {question_id}: correct answer is not an option key."
                )
                continue

            if not normalize(db_row["question"]):
                errors.append(f"ID {question_id}: question text is empty.")
                continue

            approved.append((question_id, approved_topic))

        print("\n========== MATHQA BATCH 2 VALIDATION ==========")
        print("CSV rows:", len(rows))
        print("Ready to approve:", len(approved))
        print("Left inactive (blank topic):", len(skipped_blank))
        print("Already active:", len(already_active))
        print("Validation errors:", len(errors))

        if approved:
            print("\nApproved topic counts:")
            counts = {}
            for _, topic in approved:
                counts[topic] = counts.get(topic, 0) + 1
            for topic, count in sorted(counts.items()):
                print(f"  {topic}: {count}")

        if errors:
            print("\nERRORS — nothing has been changed:")
            for error in errors:
                print(" -", error)
            print("\nFix the CSV/database mismatch before applying.")
            return

        if not args.apply:
            print("\nDRY RUN ONLY — database has NOT been changed.")
            print("If these numbers look correct, run:")
            print("python approve_mathqa_batch.py --apply")
            return

        if not approved:
            print("\nNo new questions to approve. Database unchanged.")
            return

        conn.execute("BEGIN")
        conn.executemany(
            """
            UPDATE questions
            SET category = 'quantitative',
                topic = ?,
                is_active = 1
            WHERE id = ?
              AND source = 'allenai/math_qa'
              AND is_active = 0
            """,
            [(topic, question_id) for question_id, topic in approved]
        )
        conn.commit()

        print("\nSUCCESS: Batch 2 approved and activated.")
        print("Questions activated:", len(approved))
        print("The original users and quiz history were not changed.")

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
