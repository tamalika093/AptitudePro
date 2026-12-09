import sqlite3

DATABASE = "aptitudepro.db"


def promote_admin():
    conn = sqlite3.connect(DATABASE)

    try:
        users = conn.execute("""
            SELECT id, name, email, is_admin
            FROM users
            ORDER BY id
        """).fetchall()

        if not users:
            print("No registered users found.")
            return

        print("\n========== REGISTERED USERS ==========")

        for user in users:
            user_id, name, email, is_admin = user
            status = "Admin" if is_admin else "Student"
            print(f"ID: {user_id} | Name: {name} | Email: {email} | Role: {status}")

        email = input(
            "\nEnter the email of your existing account: "
        ).strip().lower()

        user = conn.execute("""
            SELECT id, name, email, is_admin
            FROM users
            WHERE LOWER(email) = ?
        """, (email,)).fetchone()

        if not user:
            print("Account not found. No changes made.")
            return

        if user[3] == 1:
            print("This account is already an admin.")
            return

        print(f"\nSelected account: {user[1]} ({user[2]})")

        confirmation = input(
            "Type PROMOTE to grant this account admin access: "
        ).strip()

        if confirmation != "PROMOTE":
            print("Cancelled. No changes made.")
            return

        conn.execute("""
            UPDATE users
            SET is_admin = 1
            WHERE id = ?
        """, (user[0],))

        conn.commit()

        print("\n========== ADMIN ACCOUNT CREATED ==========")
        print("Name:", user[1])
        print("Email:", user[2])
        print("Role: Admin")
        print("Your existing account has been preserved.")

    except Exception as error:
        conn.rollback()
        print("Error:", error)

    finally:
        conn.close()


if __name__ == "__main__":
    promote_admin()
