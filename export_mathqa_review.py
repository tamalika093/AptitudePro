import csv
from app import get_db_connection

# Review one batch at a time.
BATCH_SIZE = 100
BATCH_OFFSET = 100

def export_review():

    conn = get_db_connection()

    rows = conn.execute("""
        SELECT
            id,
            question,
            options,
            answer,
            explanation,
            source_category,
            suggested_topic,
            classification_confidence,
            classification_reason
        FROM questions
        WHERE source = 'allenai/math_qa'
          AND is_active = 0
          AND suggested_topic IS NOT NULL
          AND classification_confidence = 'high'
        ORDER BY suggested_topic, id
        LIMIT ? OFFSET ?
    """, (BATCH_SIZE, BATCH_OFFSET)).fetchall()

    filename = f"mathqa_review_batch_{BATCH_OFFSET // BATCH_SIZE + 1:03d}.csv"

    with open(filename, "w", newline="", encoding="utf-8-sig") as file:

        writer = csv.writer(file)

        writer.writerow([
            "ID",
            "Question",
            "Options",
            "Correct Answer",
            "Explanation",
            "Original Category",
            "Suggested Topic",
            "Confidence",
            "Classification Reason",
            "Approved Topic"
        ])

        for row in rows:

            writer.writerow([
                row["id"],
                row["question"],
                row["options"],
                row["answer"],
                row["explanation"],
                row["source_category"],
                row["suggested_topic"],
                row["classification_confidence"],
                row["classification_reason"],
                ""
            ])

    print("\n========== REVIEW EXPORT ==========")
    print("Questions exported:", len(rows))
    print("File created:", filename)
    print("Batch size:", BATCH_SIZE)
    print("Batch offset:", BATCH_OFFSET)
    print("===================================")

    conn.close()


if __name__ == "__main__":
    export_review()
