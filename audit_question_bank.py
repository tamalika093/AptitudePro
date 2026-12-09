import sqlite3
import json
import csv
import re
from pathlib import Path
from collections import Counter, defaultdict

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "aptitudepro.db"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(exist_ok=True)

EXPECTED_TOPICS = {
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

# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def normalize_question(question):
    """Normalize text to detect likely duplicate questions."""
    return re.sub(
        r"\s+",
        " ",
        str(question or "").strip().lower()
    )


def parse_options(raw_options):
    """Read options safely from the database."""
    try:
        options = json.loads(raw_options)
    except (TypeError, json.JSONDecodeError):
        return None

    if not isinstance(options, dict):
        return None

    return options


def get_value(row, column, default=None):
    """Safely read a column that may not exist."""
    return row[column] if column in row.keys() else default


# --------------------------------------------------
# MAIN AUDIT
# --------------------------------------------------

def run_audit():

    if not DATABASE.exists():
        print("ERROR: aptitudepro.db was not found.")
        print("Run this script from your AptitudePro project folder.")
        return

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    try:
        table = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'questions'
        """).fetchone()

        if not table:
            print("ERROR: questions table does not exist.")
            return

        rows = conn.execute("""
            SELECT *
            FROM questions
            ORDER BY id
        """).fetchall()

        if not rows:
            print("No questions found in the database.")
            return

        columns = set(rows[0].keys())

        total = len(rows)
        active = [r for r in rows if r["is_active"] == 1]
        inactive = [r for r in rows if r["is_active"] != 1]

        print("\n" + "=" * 55)
        print("          APTITUDEPRO QUESTION BANK AUDIT")
        print("=" * 55)

        print("\n========== DATABASE SUMMARY ==========")
        print("Total questions:", total)
        print("Active questions:", len(active))
        print("Inactive questions:", len(inactive))

        # ------------------------------------------
        # SOURCE DISTRIBUTION
        # ------------------------------------------

        print("\n========== SOURCE DISTRIBUTION ==========")

        source_counts = Counter(
            (get_value(r, "source") or "Unknown")
            for r in rows
        )

        for source, count in sorted(source_counts.items()):
            print(f"{source}: {count}")

        # ------------------------------------------
        # ACTIVE TOPIC DISTRIBUTION
        # ------------------------------------------

        print("\n========== ACTIVE QUESTIONS BY TOPIC ==========")

        topic_counts = Counter(
            (r["topic"] or "UNASSIGNED")
            for r in active
        )

        for category, topics in EXPECTED_TOPICS.items():
            print(f"\n{category.upper()}")

            for topic in topics:
                print(f"  {topic}: {topic_counts.get(topic, 0)}")

        unrecognized_topics = {
            topic: count
            for topic, count in topic_counts.items()
            if topic not in {
                t for topic_list in EXPECTED_TOPICS.values()
                for t in topic_list
            }
        }

        if unrecognized_topics:
            print("\nOther / unassigned active topics:")
            for topic, count in sorted(unrecognized_topics.items()):
                print(f"  {topic}: {count}")

        # ------------------------------------------
        # CATEGORY DISTRIBUTION
        # ------------------------------------------

        print("\n========== ACTIVE QUESTIONS BY CATEGORY ==========")

        category_counts = Counter(
            (r["category"] or "UNASSIGNED")
            for r in active
        )

        for category, count in sorted(category_counts.items()):
            print(f"{category}: {count}")

        # ------------------------------------------
        # DIFFICULTY DISTRIBUTION
        # ------------------------------------------

        print("\n========== ACTIVE DIFFICULTY DISTRIBUTION ==========")

        difficulty_counts = Counter(
            (get_value(r, "difficulty") or "UNSPECIFIED").lower()
            for r in active
        )

        for difficulty in ["easy", "medium", "hard", "unspecified"]:
            print(f"{difficulty}: {difficulty_counts.get(difficulty, 0)}")

        for difficulty, count in sorted(difficulty_counts.items()):
            if difficulty not in {"easy", "medium", "hard", "unspecified"}:
                print(f"{difficulty}: {count}")

        # ------------------------------------------
        # VALIDATION
        # ------------------------------------------

        issues = []
        active_errors = 0
        active_warnings = 0

        for row in rows:

            question_id = row["id"]
            question = str(row["question"] or "").strip()
            is_active = row["is_active"] == 1

            def add_issue(issue_type, severity, details):
                nonlocal active_errors, active_warnings

                issues.append({
                    "ID": question_id,
                    "Active": "Yes" if is_active else "No",
                    "Severity": severity,
                    "Issue": issue_type,
                    "Details": details,
                    "Topic": get_value(row, "topic") or "",
                    "Source": get_value(row, "source") or "",
                    "Question": question,
                })

                if is_active:
                    if severity == "ERROR":
                        active_errors += 1
                    elif severity == "WARNING":
                        active_warnings += 1

            if not question:
                add_issue(
                    "EMPTY_QUESTION",
                    "ERROR",
                    "Question text is empty."
                )

            options = parse_options(row["options"])

            if options is None:
                add_issue(
                    "INVALID_OPTIONS_JSON",
                    "ERROR",
                    "Options are not valid JSON or are not an object."
                )
            else:
                if len(options) < 2:
                    add_issue(
                        "TOO_FEW_OPTIONS",
                        "ERROR",
                        "Fewer than two answer options were found."
                    )

                answer = str(row["answer"] or "").strip()

                option_keys = {
                    str(key).strip().upper()
                    for key in options.keys()
                }

                if not answer:
                    add_issue(
                        "MISSING_ANSWER",
                        "ERROR",
                        "Correct answer is empty."
                    )
                elif answer.upper() not in option_keys:
                    add_issue(
                        "ANSWER_NOT_IN_OPTIONS",
                        "ERROR",
                        f"Answer '{answer}' does not match an option key."
                    )

            explanation = str(
                get_value(row, "explanation") or ""
            ).strip()

            if not explanation:
                add_issue(
                    "MISSING_EXPLANATION",
                    "WARNING",
                    "No explanation is provided."
                )

            topic = str(get_value(row, "topic") or "").strip()

            if is_active and not topic:
                add_issue(
                    "ACTIVE_WITHOUT_TOPIC",
                    "ERROR",
                    "Active question has no assigned topic."
                )

            difficulty = str(
                get_value(row, "difficulty") or ""
            ).strip().lower()

            if is_active and difficulty not in {"easy", "medium", "hard"}:
                add_issue(
                    "INVALID_DIFFICULTY",
                    "WARNING",
                    f"Difficulty is '{difficulty or 'blank'}'."
                )

        # ------------------------------------------
        # DUPLICATE DETECTION
        # ------------------------------------------

        duplicate_groups = defaultdict(list)

        for row in rows:
            normalized = normalize_question(row["question"])

            if normalized:
                duplicate_groups[normalized].append(row)

        duplicate_groups = {
            question: matches
            for question, matches in duplicate_groups.items()
            if len(matches) > 1
        }

        duplicate_question_count = sum(
            len(matches)
            for matches in duplicate_groups.values()
        )

        duplicate_active_count = sum(
            1
            for matches in duplicate_groups.values()
            for row in matches
            if row["is_active"] == 1
        )

        for matches in duplicate_groups.values():
            ids = [str(row["id"]) for row in matches]
            active_matches = [
                row for row in matches if row["is_active"] == 1
            ]

            for row in matches:
                if row["is_active"] == 1:
                    issues.append({
                        "ID": row["id"],
                        "Active": "Yes",
                        "Severity": "WARNING",
                        "Issue": "POSSIBLE_DUPLICATE",
                        "Details": "Similar normalized question IDs: "
                                   + ", ".join(ids),
                        "Topic": get_value(row, "topic") or "",
                        "Source": get_value(row, "source") or "",
                        "Question": row["question"],
                    })
                    active_warnings += 1

        # ------------------------------------------
        # ORIGINAL MATHQA CATEGORY DISTRIBUTION
        # ------------------------------------------

        if "source_category" in columns:
            print("\n========== ORIGINAL MATHQA CATEGORIES ==========")

            original_counts = Counter(
                (get_value(r, "source_category") or "UNASSIGNED")
                for r in rows
                if get_value(r, "source") == "allenai/math_qa"
            )

            for category, count in sorted(original_counts.items()):
                print(f"{category}: {count}")

        # ------------------------------------------
        # FINAL VALIDATION SUMMARY
        # ------------------------------------------

        print("\n========== VALIDATION SUMMARY ==========")
        print("Active questions with errors:", active_errors)
        print("Active questions with warnings:", active_warnings)
        print("Possible duplicate groups:", len(duplicate_groups))
        print("Questions in duplicate groups:", duplicate_question_count)
        print("Active questions in duplicate groups:", duplicate_active_count)

        # ------------------------------------------
        # EXPORT ISSUE REPORT
        # ------------------------------------------

        report_path = REPORT_DIR / "question_bank_audit_report.csv"

        with open(
            report_path,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            fieldnames = [
                "ID",
                "Active",
                "Severity",
                "Issue",
                "Details",
                "Topic",
                "Source",
                "Question",
            ]

            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames
            )

            writer.writeheader()
            writer.writerows(issues)

        print("\n========== REPORT ==========")
        print("Total issue records:", len(issues))
        print("Report saved to:", report_path)
        print("\nAUDIT COMPLETE.")
        print("No database records were modified.")
        print("=" * 55)

    finally:
        conn.close()


if __name__ == "__main__":
    run_audit()
