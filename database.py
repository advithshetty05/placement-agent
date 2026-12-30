"""Connect to placement_db and run SELECT queries."""
import os

import mysql.connector
from mysql.connector.constants import ClientFlag

DATABASE = "placement_db"
READER = "placement_reader"
MAX_ROWS = 50

# The AI reads this to know the tables.
SCHEMA = """
students(student_id, name, branch, cgpa, backlogs, graduation_year)
  branch is one of: CSE, ISE, AIDS, ECE, ME, CV
  graduation_year is 2025 or 2026
companies(company_id, name, industry, city, minimum_cgpa)
  industry is one of: Software, Analytics, IT Services, Banking, Electronics,
  Automobile, Construction, Healthcare, E-commerce
offers(offer_id, student_id, company_id, role, package_lpa, offer_date)
  one row for each offer; a student can have many offers or none
  package_lpa is the yearly package in lakhs of rupees
""".strip()


def connect():
    """Connect as the read-only user, never as root."""
    return mysql.connector.connect(
        host="localhost",
        user=READER,
        password=os.getenv("READER_PASSWORD"),
        database=DATABASE,
        # Run one statement at a time, so nothing can hide behind a SELECT.
        client_flags=[-ClientFlag.MULTI_STATEMENTS],
    )


def run_query(connection, sql):
    """Run one SELECT query. Return the column names, the rows, and whether rows were left out."""
    words = sql.split()
    if not words or words[0].upper() not in ("SELECT", "WITH"):
        raise ValueError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise ValueError("Only one query is allowed at a time.")
    cursor = connection.cursor(buffered=True)
    # In a read-only transaction, MySQL refuses to change the data.
    cursor.execute("START TRANSACTION READ ONLY")
    try:
        cursor.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        return list(cursor.column_names), rows[:MAX_ROWS], len(rows) > MAX_ROWS
    finally:
        cursor.close()
        connection.rollback()
