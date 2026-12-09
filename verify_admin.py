import sqlite3

conn = sqlite3.connect("aptitudepro.db")

users = conn.execute("""
    SELECT id, name, email, is_admin
    FROM users
""").fetchall()

print("\n========== ADMIN VERIFICATION ==========")

for user in users:
    print("ID:", user[0])
    print("Name:", user[1])
    print("Email:", user[2])
    print("Admin:", "YES" if user[3] == 1 else "NO")
    print("------------------------------")

conn.close()
