import sqlite3
import json
import hashlib
import argparse
import re
import csv
from pathlib import Path
from collections import Counter

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATABASE = BASE_DIR / "aptitudepro.db"
DRAFT_FILE = BASE_DIR / "question_bank_drafts.json"
REPORT_DIR = BASE_DIR / "reports"

SOURCE_NAME = "AptitudePro curated bank"
SOURCE_LICENSE = "Original"

REPORT_DIR.mkdir(exist_ok=True)

TOPICS = {
    "quantitative": [
        "percentage",
        "profit-and-loss",
        "simple-and-compound-interest",
        "time-and-work",
        "speed-time-distance",
        "ratio-and-proportion",
        "average",
    ],
    "reasoning": [
        "number-series",
        "coding-decoding",
        "blood-relations",
        "direction-sense",
        "seating-arrangement",
        "syllogism",
        "analogy",
    ],
    "verbal": [
        "synonyms-and-antonyms",
        "sentence-correction",
        "reading-comprehension",
        "tenses",
        "articles-and-prepositions",
        "fill-in-the-blanks",
        "vocabulary",
    ],
}

# ==================================================
# HELPERS
# ==================================================

def normalize(text):
    text = str(text or "").lower().strip()
    return re.sub(r"\s+", " ", text)


def make_hash(question):
    return hashlib.sha256(
        normalize(question).encode("utf-8")
    ).hexdigest()


def validate_question(item):
    errors = []

    required = [
        "category",
        "topic",
        "question",
        "options",
        "answer",
        "explanation",
        "difficulty",
    ]

    for field in required:
        if field not in item:
            errors.append(f"Missing field: {field}")

    if errors:
        return errors

    category = str(item["category"]).strip().lower()
    topic = str(item["topic"]).strip().lower()
    question = str(item["question"]).strip()
    answer = str(item["answer"]).strip().upper()
    explanation = str(item["explanation"]).strip()
    difficulty = str(item["difficulty"]).strip().lower()

    if category not in TOPICS:
        errors.append("Invalid category.")

    elif topic not in TOPICS[category]:
        errors.append(
            f"Topic '{topic}' does not belong to '{category}'."
        )

    if len(question) < 10:
        errors.append("Question text is too short.")

    if len(explanation) < 5:
        errors.append("Explanation is missing or too short.")

    if difficulty not in {"easy", "medium", "hard"}:
        errors.append("Difficulty must be easy, medium or hard.")

    options = item.get("options")

    if not isinstance(options, dict):
        errors.append("Options must be a JSON object.")
        return errors

    if len(options) < 4 or len(options) > 5:
        errors.append("A question must have 4 or 5 options.")

    option_keys = {
        str(key).strip().upper()
        for key in options.keys()
    }

    if len(option_keys) != len(options):
        errors.append("Duplicate option keys.")

    expected_keys = (
        {"A", "B", "C", "D"}
        if len(options) == 4
        else {"A", "B", "C", "D", "E"}
    )

    if option_keys != expected_keys:
        errors.append("Options must use consecutive A-D or A-E keys.")

    for key, value in options.items():
        if not isinstance(value, str) or not value.strip():
            errors.append(f"Option {key} is empty.")

    if answer not in option_keys:
        errors.append("Correct answer does not match an option key.")

    if not item.get("question"):
        errors.append("Question is empty.")

    return errors


def load_drafts():

    if not DRAFT_FILE.exists():
        print("ERROR: question_bank_drafts.json not found.")
        return None

    try:
        with open(DRAFT_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

    except json.JSONDecodeError as error:
        print("Invalid JSON:", error)
        return None

    if not isinstance(data, list):
        print("ERROR: The JSON root must be a list.")
        return None

    return data


# ==================================================
# DATABASE CHECKS
# ==================================================

def get_existing_questions(conn):

    rows = conn.execute("""
        SELECT question, content_hash
        FROM questions
    """).fetchall()

    hashes = set()
    normalized_questions = set()

    for row in rows:
        if row["content_hash"]:
            hashes.add(row["content_hash"])

        normalized_questions.add(
            normalize(row["question"])
        )

    return hashes, normalized_questions


def check_database():

    if not DATABASE.exists():
        print("ERROR: aptitudepro.db not found.")
        return

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    try:
        result = conn.execute("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN is_active=1 THEN 1 ELSE 0 END) AS active
            FROM questions
        """).fetchone()

        print("\n========== CURRENT DATABASE ==========")
        print("Total questions:", result["total"])
        print("Active questions:", result["active"] or 0)

    finally:
        conn.close()


# ==================================================
# VALIDATE AND PREPARE
# ==================================================

def prepare_questions(drafts, conn):

    existing_hashes, existing_texts = get_existing_questions(conn)

    batch_hashes = set()
    batch_texts = set()

    valid_questions = []
    rejected_questions = []
    duplicate_count = 0

    for index, item in enumerate(drafts, start=1):

        if not isinstance(item, dict):
            rejected_questions.append({
                "Row": index,
                "Issue": "Question entry must be an object.",
                "Question": str(item),
            })
            continue

        errors = validate_question(item)

        if errors:
            rejected_questions.append({
                "Row": index,
                "Issue": " | ".join(errors),
                "Question": item.get("question", ""),
            })
            continue

        question = item["question"].strip()
        question_hash = make_hash(question)
        question_normalized = normalize(question)

        if (
            question_hash in existing_hashes
            or question_normalized in existing_texts
            or question_hash in batch_hashes
            or question_normalized in batch_texts
        ):
            duplicate_count += 1

            rejected_questions.append({
                "Row": index,
                "Issue": "Duplicate question.",
                "Question": question,
            })
            continue

        batch_hashes.add(question_hash)
        batch_texts.add(question_normalized)

        valid_questions.append({
            "category": item["category"].strip().lower(),
            "topic": item["topic"].strip().lower(),
            "question": question,
            "options": json.dumps(
                item["options"],
                ensure_ascii=False
            ),
            "answer": item["answer"].strip().upper(),
            "explanation": item["explanation"].strip(),
            "difficulty": item["difficulty"].strip().lower(),
            "content_hash": question_hash,
        })

    return valid_questions, rejected_questions, duplicate_count


# ==================================================
# REPORTS
# ==================================================

def save_rejection_report(rejected):

    report_path = REPORT_DIR / "question_bank_rejected.csv"

    with open(
        report_path,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=["Row", "Issue", "Question"]
        )

        writer.writeheader()
        writer.writerows(rejected)

    return report_path


# ==================================================
# IMPORT QUESTIONS AS INACTIVE
# ==================================================

def import_questions(questions):

    conn = sqlite3.connect(DATABASE)

    try:
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(questions)"
            ).fetchall()
        }

        required_columns = {
            "category",
            "topic",
            "question",
            "options",
            "answer",
            "explanation",
            "difficulty",
            "source",
            "source_license",
            "content_hash",
            "is_active",
        }

        if not required_columns.issubset(columns):
            raise RuntimeError(
                "Database schema does not contain all required columns."
            )

        inserted = 0

        for item in questions:

            values = {
                **item,
                "source": SOURCE_NAME,
                "source_license": SOURCE_LICENSE,
                "is_active": 0,
            }

            insert_columns = [
                column for column in values
                if column in columns
            ]

            placeholders = ", ".join(
                "?" for _ in insert_columns
            )

            sql = (
                f"INSERT INTO questions "
                f"({', '.join(insert_columns)}) "
                f"VALUES ({placeholders})"
            )

            cursor = conn.execute(
                sql,
                [values[column] for column in insert_columns]
            )

            if cursor.rowcount == 1:
                inserted += 1

        conn.commit()
        return inserted

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==================================================
# MAIN
# ==================================================

def main():

    parser = argparse.ArgumentParser(
        description="AptitudePro Question Bank Builder"
    )

    parser.add_argument(
        "--import",
        dest="apply_import",
        action="store_true",
        help="Save valid questions as inactive drafts."
    )

    args = parser.parse_args()

    print("\n" + "=" * 50)
    print("       APTITUDEPRO QUESTION BANK BUILDER")
    print("=" * 50)

    if not DATABASE.exists():
        print("Database not found.")
        return

    drafts = load_drafts()

    if drafts is None:
        return

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    try:
        valid, rejected, duplicates = prepare_questions(
            drafts,
            conn
        )
    finally:
        conn.close()

    topic_counts = Counter(
        item["topic"] for item in valid
    )

    print("\n========== VALIDATION SUMMARY ==========")
    print("Draft questions:", len(drafts))
    print("Valid new questions:", len(valid))
    print("Rejected questions:", len(rejected))
    print("Duplicates:", duplicates)

    print("\n========== VALID QUESTIONS BY TOPIC ==========")

    for topic, count in sorted(topic_counts.items()):
        print(f"{topic}: {count}")

    report_path = save_rejection_report(rejected)

    print("\nRejected report:", report_path)

    if not args.apply_import:
        print("\nDRY RUN COMPLETE.")
        print("Database unchanged.")
        print("Run with --import to save valid questions as inactive drafts.")
        return

    if not valid:
        print("\nNo valid new questions to import.")
        return

    inserted = import_questions(valid)

    print("\n========== IMPORT COMPLETE ==========")
    print("Questions inserted:", inserted)
    print("All inserted questions are INACTIVE.")
    print("They are not available to students yet.")


if __name__ == "__main__":
    main()
