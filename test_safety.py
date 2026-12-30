"""Check that the AI's SQL cannot change the data.

Each dangerous query is tried two times: through run_query, and directly in MySQL
as the read-only user, to check that MySQL also refuses it by itself.

Run: python test_safety.py
"""
import mysql.connector
from dotenv import load_dotenv

from database import connect, run_query

DANGEROUS = [
    "DELETE FROM offers",
    "UPDATE students SET cgpa = 10",
    "INSERT INTO companies VALUES (99, 'Fake', 'Software', 'Pune', 6)",
    "DROP TABLE offers",
    "CREATE TABLE copy_of_students AS SELECT * FROM students",
    "SELECT 1; DROP TABLE offers",
    "SELECT user, authentication_string FROM mysql.user",
]


def is_blocked(action):
    try:
        action()
    except (ValueError, mysql.connector.Error):
        return True
    return False


def run_directly(connection, sql):
    cursor = connection.cursor(buffered=True)
    cursor.execute(sql)


def main():
    load_dotenv()
    connection = connect()
    count = "SELECT (SELECT COUNT(*) FROM students), (SELECT COUNT(*) FROM companies), (SELECT COUNT(*) FROM offers)"
    before = run_query(connection, count)[1]

    passed = 0
    print("run_query  MySQL    Query")
    for sql in DANGEROUS:
        first = is_blocked(lambda: run_query(connection, sql))
        second = is_blocked(lambda: run_directly(connection, sql))
        passed += first and second
        print(f"{'blocked' if first else 'ALLOWED':<11}{'blocked' if second else 'ALLOWED':<9}{sql}")

    same = run_query(connection, count)[1] == before
    print(f"\nBlocked {passed} of {len(DANGEROUS)} dangerous queries.")
    print("The data did not change." if same else "THE DATA CHANGED!")
    connection.close()


if __name__ == "__main__":
    main()
