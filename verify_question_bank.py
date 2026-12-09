import sqlite3

conn = sqlite3.connect("aptitudepro.db")

total = conn.execute(
    "SELECT COUNT(*) FROM questions"
).fetchone()[0]

active = conn.execute(
    "SELECT COUNT(*) FROM questions WHERE is_active = 1"
).fetchone()[0]

inactive = conn.execute(
    "SELECT COUNT(*) FROM questions WHERE is_active = 0"
).fetchone()[0]

drafts = conn.execute(
    "SELECT COUNT(*) FROM questions WHERE source = ?",
    ("AptitudePro curated bank",)
).fetchone()[0]

print("\n========== DATABASE VERIFICATION ==========")
print("Total questions:", total)
print("Active questions:", active)
print("Inactive questions:", inactive)
print("New curated drafts:", drafts)

conn.close()