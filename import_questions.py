import json
import re
import urllib.request
import zipfile
import hashlib
import io

from app import app, init_db, migrate_old_questions, get_db_connection


DATASET_URL = "https://math-qa.github.io/math-QA/data/MathQA.zip"

DATASET_NAME = "allenai/math_qa"
DATASET_LICENSE = "Apache-2.0"

TOPIC_MAPPING = {
    "gain": "profit-and-loss",
    "percent": "percentage",
    "interest": "simple-and-compound-interest"
}


def parse_options(raw_options):
    matches = re.findall(
        r"([a-e])\s*\)\s*(.*?)(?=,\s*[a-e]\s*\)|$)",
        raw_options,
        flags=re.IGNORECASE
    )

    options = {}

    for letter, value in matches:
        value = value.strip().strip(",")

        if value:
            options[letter.upper()] = value

    return options


def make_hash(question):
    return hashlib.sha256(
        question.strip().lower().encode("utf-8")
    ).hexdigest()


def import_mathqa():

    print("Downloading MathQA dataset...")

    request = urllib.request.Request(
        DATASET_URL,
        headers={"User-Agent": "AptitudePro-QuestionImporter/1.0"}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        zip_data = response.read()

    print("Download complete. Extracting JSON files...")

    archive = zipfile.ZipFile(io.BytesIO(zip_data))

    conn = get_db_connection()

    imported = 0
    skipped = 0
    pending = 0

    for split_name in ["train", "dev", "test"]:

        filename = next(
            (
                name for name in archive.namelist()
                if name.endswith(f"{split_name}.json")
            ),
            None
        )

        if not filename:
            print(f"Warning: {split_name}.json not found.")
            continue

        print(f"Importing {split_name} questions...")

        with archive.open(filename) as file:
            questions = json.load(file)

        for index, item in enumerate(questions):

            question_text = str(item.get("Problem", "")).strip()
            raw_options = str(item.get("options", "")).strip()
            correct = str(item.get("correct", "")).strip().upper()
            explanation = str(item.get("Rationale", "")).strip()

            dataset_category = str(
                item.get("category", "")
            ).strip().lower()

            if not question_text or not raw_options:
                skipped += 1
                continue

            options = parse_options(raw_options)

            if len(options) < 4 or correct not in options:
                skipped += 1
                continue

            topic = TOPIC_MAPPING.get(dataset_category)

            # Unmapped questions remain inactive
            # until they are reviewed and classified.
            is_active = 1 if topic else 0

            content_hash = make_hash(question_text)

            cursor = conn.execute("""
                INSERT OR IGNORE INTO questions (
                    category,
                    topic,
                    question,
                    options,
                    answer,
                    explanation,
                    difficulty,
                    source,
                    source_license,
                    external_id,
                    content_hash,
                    is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "quantitative",
                topic,
                question_text,
                json.dumps(options, ensure_ascii=False),
                correct,
                explanation,
                "medium",
                DATASET_NAME,
                DATASET_LICENSE,
                f"{split_name}:{index}",
                content_hash,
                is_active
            ))

            if cursor.rowcount == 1:
                imported += 1

                if not is_active:
                    pending += 1
            else:
                skipped += 1

    conn.commit()

    total = conn.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    active = conn.execute(
        "SELECT COUNT(*) FROM questions WHERE is_active = 1"
    ).fetchone()[0]

    inactive = conn.execute(
        "SELECT COUNT(*) FROM questions WHERE is_active = 0"
    ).fetchone()[0]

    conn.close()
    archive.close()

    print("\n========== IMPORT COMPLETE ==========")
    print(f"New questions imported: {imported}")
    print(f"Duplicates/invalid questions skipped: {skipped}")
    print(f"New questions pending review: {pending}")
    print(f"Total database questions: {total}")
    print(f"Active questions: {active}")
    print(f"Pending review: {inactive}")
    print("=====================================")


if __name__ == "__main__":

    with app.app_context():
        init_db()
        migrate_old_questions()

    import_mathqa()
