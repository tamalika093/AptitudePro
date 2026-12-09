from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import random
import json
import hashlib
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

def start_quiz(category, mode, topic=None):

    if not login_required():
        return redirect(url_for("login"))

    if category not in CATEGORIES:
        flash("Category not found.", "error")
        return redirect(url_for("dashboard"))

    if mode == "practice":
        valid_topics = [
            item["slug"] for item in CATEGORIES[category]["topics"]
        ]

        if topic not in valid_topics:
            flash("Topic not found.", "error")
            return redirect(url_for("category_page", category=category))

    conn = get_db_connection()

    if mode == "practice":
        rows = conn.execute("""
            SELECT * FROM questions
            WHERE category = ?
              AND topic = ?
              AND is_active = 1
            ORDER BY RANDOM()
            LIMIT 15
        """, (category, topic)).fetchall()

    else:
        rows = conn.execute("""
            SELECT * FROM questions
            WHERE category = ?
              AND is_active = 1
            ORDER BY RANDOM()
            LIMIT 15
        """, (category,)).fetchall()

    conn.close()

    if not rows:
        flash(
            "No approved questions are available for this selection yet.",
            "error"
        )
        return redirect(url_for("category_page", category=category))

    selected_questions = []

    for row in rows:
        selected_questions.append({
            "id": row["id"],
            "category": row["category"],
            "topic": row["topic"],
            "question": row["question"],
            "options": json.loads(row["options"]),
            "answer": row["answer"],
            "explanation": row["explanation"]
        })

    # Store only IDs in the session, not the complete questions.
    session["active_question_ids"] = [
        question["id"] for question in selected_questions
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
        duration=max(60, len(selected_questions) * 60)
    )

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
# RUN APPLICATION
# =====================================

if __name__ == "__main__":
    init_db()
    migrate_old_questions()
    app.run(debug=True)
