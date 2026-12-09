from app import get_db_connection

conn = get_db_connection()

mathqa_count = conn.execute("""
    SELECT COUNT(*)
    FROM questions
    WHERE source = 'allenai/math_qa'
    AND is_active = 1
""").fetchone()[0]

starter_count = conn.execute("""
    SELECT COUNT(*)
    FROM questions
    WHERE source = 'AptitudePro starter questions'
    AND is_active = 1
""").fetchone()[0]

print("\n========== ACTIVE QUESTION REPORT ==========")
print("Active MathQA questions:", mathqa_count)
print("Active starter questions:", starter_count)
print("Total active questions:", mathqa_count + starter_count)
print("============================================")

conn.close()
