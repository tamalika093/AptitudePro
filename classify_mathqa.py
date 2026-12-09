import re
from collections import Counter

from app import get_db_connection


# ==========================================
# TOPIC RULES
# ==========================================

RULES = {
    "profit-and-loss": [
        (r"\bcost price\b", 5),
        (r"\bselling price\b", 5),
        (r"\bmarked price\b", 5),
        (r"\bprofit and loss\b", 6),
        (r"\bprofit percent\b", 5),
        (r"\bgain percent\b", 5),
        (r"\bprofit\b", 3),
        (r"\bloss\b", 3),
        (r"\bdiscount\b", 3),
        (r"\bsold at a profit\b", 5),
        (r"\bsold at a loss\b", 5),
    ],

    "percentage": [
        (r"\bwhat percent\b", 4),
        (r"\bwhat percentage\b", 4),
        (r"\bpercent of\b", 4),
        (r"\bpercentage of\b", 4),
        (r"\bpercentage\b", 3),
        (r"\bpercent\b", 2),
        (r"\b\d+\s*%", 2),
        (r"\bincreased by \d+", 3),
        (r"\bdecreased by \d+", 3),
    ],

    "simple-and-compound-interest": [
        (r"\bcompound interest\b", 7),
        (r"\bsimple interest\b", 7),
        (r"\bprincipal\b", 4),
        (r"\bper annum\b", 3),
        (r"\brate of interest\b", 5),
        (r"\binterest rate\b", 4),
        (r"\bamount due\b", 3),
    ],

    "time-and-work": [
        (r"\btime and work\b", 6),
        (r"\bcomplete the work\b", 5),
        (r"\bfinish the work\b", 5),
        (r"\bwork together\b", 5),
        (r"\bcan do the work\b", 5),
        (r"\bcan complete\b", 4),
        (r"\bpipes and cisterns\b", 6),
        (r"\bworkers\b", 3),
        (r"\bmen can do\b", 4),
    ],

    "speed-time-distance": [
        (r"\bspeed\b", 4),
        (r"\bdistance\b", 2),
        (r"\btime taken\b", 2),
        (r"\bkilometres per hour\b", 5),
        (r"\bkm/hr\b", 5),
        (r"\bkmph\b", 5),
        (r"\btrain\b", 3),
        (r"\bupstream\b", 5),
        (r"\bdownstream\b", 5),
        (r"\baverage speed\b", 7),
        (r"\bjourney\b", 3),
        (r"\bmetres per second\b", 5),
    ],

    "ratio-and-proportion": [
        (r"\bratio\b", 5),
        (r"\bproportion\b", 5),
        (r"\bin the ratio\b", 5),
        (r"\bdivided in the ratio\b", 6),
        (r"\bdirectly proportional\b", 5),
        (r"\binversely proportional\b", 5),
    ],

    "average": [
        (r"\baverage age\b", 6),
        (r"\baverage marks\b", 6),
        (r"\barithmetic mean\b", 6),
        (r"\baverage\b", 5),
    ]
}


# ==========================================
# AMBIGUOUS / OUT-OF-SYLLABUS PATTERNS
# ==========================================

GEOMETRY_PATTERNS = [
    r"\btriangle\b",
    r"\brectangle\b",
    r"\brectangular\b",
    r"\bcircle\b",
    r"\bcircumference\b",
    r"\bdiameter\b",
    r"\bradius\b",
    r"\bvolume\b",
    r"\barea\b",
    r"\bperimeter\b",
    r"\bsolid\b",
    r"\bcube\b",
    r"\bcuboid\b",
]

MIXTURE_PATTERNS = [
    r"\bmixture\b",
    r"\bsolution\b",
    r"\bsalt solution\b",
    r"\balloy\b",
    r"\bounces\b",
    r"\blitre",
    r"\bblend\b",
]

SPEED_PATTERNS = [
    r"\bspeed\b",
    r"\btrain\b",
    r"\bupstream\b",
    r"\bdownstream\b",
    r"\bkmph\b",
    r"\bkm/hr\b",
    r"\bmetres per second\b",
]

RATIO_CONFLICT_PATTERNS = [
    r"\btrain\b",
    r"\bspeed\b",
    r"\btriangle\b",
    r"\barea\b",
    r"\bgeometry\b",
]


def matches_any(text, patterns):
    return any(re.search(pattern, text) for pattern in patterns)


# ==========================================
# CLASSIFICATION FUNCTION
# ==========================================

def classify_question(question):

    text = question.lower()

    # Special cases: resolve known classification conflicts first.

    # Percentage increase in speed, without a travel calculation.
    if (
        re.search(r"\b(speed|velocity)\b", text)
        and re.search(r"\b(percent|percentage)\b", text)
        and not re.search(
            r"\b(distance|journey|train|travels|travel|kmph|km/hr|upstream|downstream)\b",
            text
        )
    ):
        return (
            "percentage",
            "high",
            "Percentage change in speed"
        )

    # Train-crossing questions belong to Speed, Time and Distance,
    # even when they ask for a ratio of speeds.
    if re.search(
        r"\b(train|telegraph post|platform)\b",
        text
    ):
        return (
            "speed-time-distance",
            "high",
            "Train and travel calculation"
        )


    # Strong topic-specific indicators take priority.

    if re.search(
        r"\b(simple interest|compound interest|principal|rate of interest)\b",
        text
    ):
        return (
            "simple-and-compound-interest",
            "high",
            "Strong interest-related terminology"
        )

    if re.search(
        r"\b(cost price|selling price|marked price|gain percent|profit percent)\b",
        text
    ):
        return (
            "profit-and-loss",
            "high",
            "Strong profit-and-loss terminology"
        )

    if re.search(
        r"\b(average speed)\b",
        text
    ):
        return (
            "speed-time-distance",
            "high",
            "Average speed is a speed-and-distance concept"
        )

    # Geometry and mixture questions are not automatically
    # classified as percentage or ratio questions.

    if matches_any(text, GEOMETRY_PATTERNS):
        return (
            None,
            "review",
            "Possible geometry question; manual review required"
        )

    if matches_any(text, MIXTURE_PATTERNS):
        return (
            None,
            "review",
            "Mixture or solution question; manual review required"
        )

    # Speed-related questions take priority over ratio/percentage
    # when speed, distance or travel is the main context.

    if matches_any(text, SPEED_PATTERNS):
        speed_score = sum(
            1 for pattern in SPEED_PATTERNS
            if re.search(pattern, text)
        )

        if speed_score >= 1:
            return (
                "speed-time-distance",
                "high" if speed_score >= 2 else "medium",
                "Speed, distance or travel terminology"
            )

    # Calculate topic scores.

    scores = {}
    reasons = {}

    for topic, patterns in RULES.items():

        score = 0
        matched = []

        for pattern, weight in patterns:

            if re.search(pattern, text):
                score += weight
                matched.append(pattern)

        scores[topic] = score
        reasons[topic] = matched

    ranked = sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    best_topic, best_score = ranked[0]
    second_score = ranked[1][1]

    # Avoid assigning ratios based on geometry or train problems.
    if best_topic == "ratio-and-proportion":
        if matches_any(text, RATIO_CONFLICT_PATTERNS):
            return (
                None,
                "review",
                "Ratio term appears in another mathematical context"
            )

    # Avoid weak or conflicting matches.
    if best_score < 4:
        return (
            None,
            "review",
            "Insufficient topic-specific evidence"
        )

    if best_score - second_score < 2:
        return (
            None,
            "review",
            "Multiple topics have similar classification scores"
        )

    if best_score >= 6:
        confidence = "high"
    else:
        confidence = "medium"

    reason = ", ".join(reasons[best_topic][:5])

    return best_topic, confidence, reason


# ==========================================
# DATABASE CLASSIFICATION
# ==========================================

def classify_mathqa():

    conn = get_db_connection()

    existing_columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(questions)"
        ).fetchall()
    }

    new_columns = {
        "suggested_topic": "TEXT",
        "classification_confidence": "TEXT",
        "classification_reason": "TEXT"
    }

    for column, data_type in new_columns.items():

        if column not in existing_columns:
            conn.execute(
                f"ALTER TABLE questions ADD COLUMN {column} {data_type}"
            )

    conn.commit()

    questions = conn.execute("""
        SELECT id, question
        FROM questions
        WHERE source = 'allenai/math_qa'
    """).fetchall()

    counts = Counter()
    topic_counts = Counter()

    print("\nRunning improved classification...")

    for question in questions:

        topic, confidence, reason = classify_question(
            question["question"]
        )

        conn.execute("""
            UPDATE questions
            SET suggested_topic = ?,
                classification_confidence = ?,
                classification_reason = ?
            WHERE id = ?
        """, (
            topic,
            confidence,
            reason,
            question["id"]
        ))

        counts[confidence] += 1

        if topic:
            topic_counts[topic] += 1

    conn.commit()

    print("\n========== CLASSIFICATION V2 ==========")

    print("Total MathQA questions:", len(questions))
    print("High confidence:", counts["high"])
    print("Medium confidence:", counts["medium"])
    print("Needs manual review:", counts["review"])

    print("\nSuggested questions by topic:")

    for topic, total in topic_counts.most_common():
        print(f"{topic}: {total}")

    # Show medium-confidence samples for inspection too.
    print("\n========== REVIEW SAMPLES ==========")

    samples = conn.execute("""
        SELECT id, question, suggested_topic,
               classification_confidence,
               classification_reason
        FROM questions
        WHERE source = 'allenai/math_qa'
          AND classification_confidence IN ('medium', 'review')
        ORDER BY classification_confidence, id
        LIMIT 20
    """).fetchall()

    for row in samples:
        print(f"\nID: {row['id']}")
        print("Question:", row["question"])
        print("Suggested topic:", row["suggested_topic"])
        print("Confidence:", row["classification_confidence"])
        print("Reason:", row["classification_reason"])

    active = conn.execute("""
        SELECT COUNT(*)
        FROM questions
        WHERE is_active = 1
    """).fetchone()[0]

    print("\nActive questions:", active)

    conn.close()

    print("\n======================================")


if __name__ == "__main__":
    classify_mathqa()
