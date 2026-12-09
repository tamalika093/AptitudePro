from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import re
import os
import random
import json
import hashlib
from functools import wraps
from questions import QUESTION_BANK

app = Flask(__name__)

from datetime import datetime

@app.context_processor
def inject_current_year():
    return {"now": datetime.now()}

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "change-this-to-a-long-random-secret-key"
)

DATABASE = "aptitudepro.db"


# =====================================
# CATEGORY AND TOPIC DATA
# =====================================

CATEGORIES = {
    "quantitative": {
        "title": "Quantitative Aptitude",
        "description": "Improve your mathematical and problem-solving skills.",
        "topics": [
            {"name": "Percentage", "slug": "percentage", "icon": "percent"},
            {"name": "Profit and Loss", "slug": "profit-and-loss", "icon": "trending-up"},
            {"name": "Simple and Compound Interest", "slug": "simple-and-compound-interest", "icon": "banknote"},
            {"name": "Time and Work", "slug": "time-and-work", "icon": "clock"},
            {"name": "Speed, Time and Distance", "slug": "speed-time-distance", "icon": "gauge"},
            {"name": "Ratio and Proportion", "slug": "ratio-and-proportion", "icon": "scale"},
            {"name": "Average", "slug": "average", "icon": "calculator"}
        ]
    },

    "reasoning": {
        "title": "Logical Reasoning",
        "description": "Develop your analytical thinking and reasoning abilities.",
        "topics": [
            {"name": "Number Series", "slug": "number-series", "icon": "list-ordered"},
            {"name": "Coding-Decoding", "slug": "coding-decoding", "icon": "code"},
            {"name": "Blood Relations", "slug": "blood-relations", "icon": "users"},
            {"name": "Direction Sense", "slug": "direction-sense", "icon": "compass"},
            {"name": "Seating Arrangement", "slug": "seating-arrangement", "icon": "armchair"},
            {"name": "Syllogism", "slug": "syllogism", "icon": "git-branch"},
            {"name": "Analogy", "slug": "analogy", "icon": "shapes"}
        ]
    },

    "verbal": {
        "title": "Verbal Ability",
        "description": "Strengthen your grammar, vocabulary and reading comprehension.",
        "topics": [
            {"name": "Synonyms and Antonyms", "slug": "synonyms-and-antonyms", "icon": "book"},
            {"name": "Sentence Correction", "slug": "sentence-correction", "icon": "spell-check"},
            {"name": "Reading Comprehension", "slug": "reading-comprehension", "icon": "book-open"},
            {"name": "Tenses", "slug": "tenses", "icon": "languages"},
            {"name": "Articles and Prepositions", "slug": "articles-and-prepositions", "icon": "text"},
            {"name": "Fill in the Blanks", "slug": "fill-in-the-blanks", "icon": "text-cursor"},
            {"name": "Vocabulary", "slug": "vocabulary", "icon": "library"}
        ]
    }
}


# =====================================
# DATABASE
# =====================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn



def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            topic TEXT,
            mode TEXT NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            percentage REAL NOT NULL,
            time_taken INTEGER DEFAULT 0,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            topic TEXT,
            question TEXT NOT NULL,
            options TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT,
            difficulty TEXT DEFAULT 'medium',
            source TEXT DEFAULT 'manual',
            source_license TEXT,
            external_id TEXT,
            content_hash TEXT NOT NULL UNIQUE,
            is_active INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_questions_category_topic
        ON questions(category, topic, is_active)
    """)

    conn.commit()
    conn.close()


# =====================================
# MIGRATE STARTER QUESTIONS
# =====================================

def migrate_old_questions():
    conn = get_db_connection()

    for question in QUESTION_BANK:
        content_hash = hashlib.sha256(
            question["question"].strip().lower().encode("utf-8")
        ).hexdigest()

        conn.execute("""
            INSERT OR IGNORE INTO questions (
                category, topic, question, options,
                answer, explanation, difficulty,
                source, content_hash, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            question["category"],
            question["topic"],
            question["question"],
            json.dumps(question["options"], ensure_ascii=False),
            question["answer"],
            question["explanation"],
            "medium",
            "AptitudePro starter questions",
            content_hash,
            1
        ))

    conn.commit()
    conn.close()


# =====================================
# HOME
# =====================================

@app.route("/")
def home():
    return render_template("index.html")


# =====================================
# REGISTRATION
# =====================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        conn = get_db_connection()

        try:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "error")
            return redirect(url_for("register"))

        finally:
            conn.close()

    return render_template("register.html")


# =====================================
# LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


# =====================================
# LOGIN PROTECTION
# =====================================

def login_required():
    if "user_id" not in session:
        flash("Please log in to continue.", "error")
        return False
    return True


# =====================================
# DASHBOARD
# =====================================

@app.route("/dashboard")
def dashboard():

    if not login_required():
        return redirect(url_for("login"))

    return render_template(
        "dashboard.html",
        name=session.get("user_name")
    )


# =====================================
# CATEGORY PAGE
# =====================================

@app.route("/category/<category>")
def category_page(category):

    if not login_required():
        return redirect(url_for("login"))

    if category not in CATEGORIES:
        flash("Category not found.", "error")
        return redirect(url_for("dashboard"))

    return render_template(
        "category.html",
        category=category,
        data=CATEGORIES[category]
    )


# =====================================
# START A QUIZ
# =====================================


def get_question_template(question):
    """
    Generate a normalized question template.

    Questions with identical wording structures but different
    numerical values receive the same template key.
    """

    normalized = question.casefold()

    # Replace numerical values with a common placeholder.
    normalized = re.sub(
        r"(?<!\w)\d+(?:,\d{3})*(?:\.\d+)?(?!\w)",
        " numbertoken ",
        normalized
    )

    # Remove punctuation.
    normalized = re.sub(
        r"[^\w\s]",
        " ",
        normalized
    )

    # Standardize whitespace.
    normalized = re.sub(
        r"\s+",
        " ",
        normalized
    ).strip()

    return normalized



def start_quiz(category, mode, topic=None):

    if not login_required():
        return redirect(url_for("login"))

    if category not in CATEGORIES:
        flash("Category not found.", "error")
        return redirect(url_for("dashboard"))

    if mode == "practice":

        valid_topics = [
            item["slug"]
            for item in CATEGORIES[category]["topics"]
        ]

        if topic not in valid_topics:
            flash("Topic not found.", "error")
            return redirect(
                url_for("category_page", category=category)
            )

    conn = get_db_connection()

    try:

        if mode == "practice":

            rows = conn.execute("""
                SELECT *
                FROM questions
                WHERE category = ?
                  AND topic = ?
                  AND is_active = 1
                ORDER BY RANDOM()
            """, (category, topic)).fetchall()

        else:

            rows = conn.execute("""
                SELECT *
                FROM questions
                WHERE category = ?
                  AND is_active = 1
                ORDER BY RANDOM()
            """, (category,)).fetchall()

    finally:
        conn.close()

    selected_questions = []

    # Track question templates rather than only exact wording.
    seen_templates = set()

    for row in rows:

        template = get_question_template(
            row["question"]
        )

        # Ignore empty questions.
        if not template:
            continue

        # Skip questions using a template already selected.
        if template in seen_templates:
            continue

        seen_templates.add(template)

        try:
            options = json.loads(row["options"])
        except (json.JSONDecodeError, TypeError):
            continue

        selected_questions.append({
            "id": row["id"],
            "category": row["category"],
            "topic": row["topic"],
            "question": row["question"],
            "options": options,
            "answer": row["answer"],
            "explanation": row["explanation"]
        })

        # Maximum 15 questions per quiz.
        if len(selected_questions) >= 15:
            break

    if not selected_questions:

        flash(
            "No approved questions are available for this selection yet.",
            "error"
        )

        return redirect(
            url_for("category_page", category=category)
        )

    # Save the selected question IDs in the session.
    session["active_question_ids"] = [
        question["id"]
        for question in selected_questions
    ]

    session["quiz_category"] = category
    session["quiz_topic"] = topic
    session["quiz_mode"] = mode

    return render_template(
        "quiz.html",
        questions=selected_questions,
        category=category,
        category_title=CATEGORIES[category]["title"],
        mode=mode,
        topic=topic,
        duration=max(
            60,
            len(selected_questions) * 60
        )
    )




# TOPIC-WISE PRACTICE
@app.route("/topic-practice/<category>/<topic>")
def topic_practice(category, topic):
    return start_quiz(category, "practice", topic)


# =====================================
# COMPREHENSIVE TEST ROUTE
# =====================================

@app.route("/comprehensive-test/<category>")
def comprehensive_test(category):
    return start_quiz(category, "comprehensive")


# =====================================
# SUBMIT QUIZ
# =====================================

@app.route("/submit-quiz", methods=["POST"])
def submit_quiz():

    if not login_required():
        return redirect(url_for("login"))

    question_ids = session.get("active_question_ids")

    if not question_ids:
        flash("Your quiz session has expired. Please start again.", "error")
        return redirect(url_for("dashboard"))

    placeholders = ",".join("?" for _ in question_ids)

    conn = get_db_connection()

    rows = conn.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        question_ids
    ).fetchall()

    question_map = {row["id"]: row for row in rows}

    # Preserve the original quiz question order.
    questions = [
        question_map[qid]
        for qid in question_ids
        if qid in question_map
    ]

    if len(questions) != len(question_ids):
        conn.close()
        session.pop("active_question_ids", None)
        flash("Some quiz questions are no longer available. Please restart.", "error")
        return redirect(url_for("dashboard"))

    score = 0
    answers = []

    for index, question in enumerate(questions):

        selected = request.form.get(f"question_{index}", "")
        correct = question["answer"]
        options = json.loads(question["options"])

        is_correct = selected == correct

        if is_correct:
            score += 1

        answers.append({
            "question": question["question"],
            "options": options,
            "selected": selected,
            "answer": correct,
            "explanation": question["explanation"],
            "is_correct": is_correct
        })

    total = len(questions)
    percentage = round((score / total) * 100, 2) if total else 0

    try:
        time_taken = max(0, int(request.form.get("time_taken", 0)))
    except (ValueError, TypeError):
        time_taken = 0

    category = session.get("quiz_category")
    topic = session.get("quiz_topic")
    mode = session.get("quiz_mode")

    cursor = conn.execute("""
        INSERT INTO quiz_results (
            user_id, category, topic, mode,
            score, total_questions, percentage, time_taken
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        category,
        topic,
        mode,
        score,
        total,
        percentage,
        time_taken
    ))

    result_id = cursor.lastrowid

    conn.commit()
    conn.close()

    session.pop("active_question_ids", None)
    session.pop("quiz_category", None)
    session.pop("quiz_topic", None)
    session.pop("quiz_mode", None)

    return render_template(
        "result.html",
        score=score,
        total=total,
        percentage=percentage,
        answers=answers,
        category=category,
        category_title=CATEGORIES[category]["title"],
        mode=mode,
        result_id=result_id
    )



# =====================================
# QUIZ HISTORY
# =====================================

@app.route("/quiz-history")
def quiz_history():

    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()
    results = conn.execute("""
        SELECT * FROM quiz_results
        WHERE user_id = ?
        ORDER BY completed_at DESC
    """, (session["user_id"],)).fetchall()
    conn.close()

    return render_template("quiz_history.html", results=results)


# =====================================
# LOGOUT
# =====================================

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("home"))


# =====================================
# ADMIN ACCESS PROTECTION
# =====================================

def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            flash("Please log in to access the admin panel.", "error")
            return redirect(url_for("login"))

        conn = get_db_connection()

        admin = conn.execute("""
            SELECT is_admin
            FROM users
            WHERE id = ?
        """, (session["user_id"],)).fetchone()

        conn.close()

        if not admin or admin["is_admin"] != 1:
            flash("You do not have permission to access this page.", "error")
            return redirect(url_for("dashboard"))

        return view_function(*args, **kwargs)

    return wrapped_view


# =====================================
# ADMIN DASHBOARD
# =====================================

@app.route("/admin")
@admin_required
def admin_dashboard():

    conn = get_db_connection()

    counts = {}

    for status in ["pending", "approved", "rejected"]:
        counts[status] = conn.execute("""
            SELECT COUNT(*)
            FROM questions
            WHERE review_status = ?
        """, (status,)).fetchone()[0]

    total_questions = conn.execute("""
        SELECT COUNT(*) FROM questions
    """).fetchone()[0]

    total_users = conn.execute("""
        SELECT COUNT(*) FROM users
    """).fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        counts=counts,
        total_questions=total_questions,
        total_users=total_users
    )


# =====================================
# ADMIN QUESTION MANAGEMENT
# =====================================

@app.route("/admin/questions")
@admin_required
def admin_questions():

    status = request.args.get("status", "pending").strip().lower()
    category = request.args.get("category", "").strip().lower()
    search = request.args.get("search", "").strip()

    valid_statuses = ["pending", "approved", "rejected"]

    if status not in valid_statuses:
        status = "pending"

    valid_categories = list(CATEGORIES.keys())

    if category and category not in valid_categories:
        category = ""

    try:
        page = max(1, int(request.args.get("page", 1)))
    except (ValueError, TypeError):
        page = 1

    per_page = 20
    offset = (page - 1) * per_page

    conditions = ["review_status = ?"]
    parameters = [status]

    if category:
        conditions.append("category = ?")
        parameters.append(category)

    if search:
        conditions.append(
            "(question LIKE ? OR explanation LIKE ? OR CAST(id AS TEXT) = ?)"
        )
        search_pattern = f"%{search}%"
        parameters.extend([
            search_pattern,
            search_pattern,
            search
        ])

    where_clause = " AND ".join(conditions)

    conn = get_db_connection()

    total = conn.execute(
        f"SELECT COUNT(*) FROM questions WHERE {where_clause}",
        parameters
    ).fetchone()[0]

    questions = conn.execute(f"""
        SELECT id, category, topic, question, options,
               answer, explanation, difficulty, source,
               review_status, is_active, created_at
        FROM questions
        WHERE {where_clause}
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
    """, parameters + [per_page, offset]).fetchall()

    conn.close()

    question_items = []

    for row in questions:
        item = dict(row)

        try:
            item["options_data"] = json.loads(item["options"])
        except (ValueError, TypeError):
            item["options_data"] = {}

        question_items.append(item)

    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "admin_questions.html",
        questions=question_items,
        status=status,
        category=category,
        search=search,
        categories=CATEGORIES,
        page=page,
        total_pages=total_pages,
        total=total,
        per_page=per_page
    )


# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":
    init_db()
    migrate_old_questions()
    app.run(debug=True)
