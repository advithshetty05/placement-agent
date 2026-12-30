"""Create the placement_db database, fill it with made-up data and add a read-only user.

Run: python create_database.py
Running it again deletes placement_db and makes the same data again.
"""
import os
import random
from datetime import date, timedelta

import mysql.connector
from dotenv import load_dotenv

from database import DATABASE, READER

STUDENTS_PER_BRANCH = {"CSE": 60, "ISE": 50, "AIDS": 50, "ECE": 45, "ME": 30, "CV": 25}

FIRST_NAMES = [
    "Aarav", "Aditi", "Akash", "Ananya", "Bhavana", "Chetan", "Deepika", "Farhan", "Gagan", "Harini",
    "Ishaan", "Jaya", "Karthik", "Kavya", "Lavanya", "Manoj", "Meera", "Nikhil", "Pooja", "Pranav",
    "Rahul", "Riya", "Sahana", "Sanjay", "Sneha", "Tarun", "Usha", "Varun", "Vidya", "Yash",
]
LAST_NAMES = [
    "Bhat", "Desai", "Gowda", "Hegde", "Iyer", "Joshi", "Kulkarni", "Menon", "Naik", "Patil",
    "Pinto", "Rao", "Reddy", "Shah", "Sharma", "Varma",
]

# name, industry, city, minimum CGPA, lowest package, highest package (LPA)
COMPANIES = [
    ("BluePeak Software", "Software", "Bengaluru", 8.0, 14, 24),
    ("Nimbus Cloud Labs", "Software", "Hyderabad", 8.5, 18, 32),
    ("DataMango Analytics", "Analytics", "Bengaluru", 7.5, 9, 16),
    ("Kaveri Tech Services", "IT Services", "Mysuru", 6.0, 3.5, 5),
    ("Orbit Infosystems", "IT Services", "Pune", 6.0, 4, 6.5),
    ("SafeVault Bank Tech", "Banking", "Mumbai", 7.5, 10, 18),
    ("PixelNest Studios", "Software", "Chennai", 7.0, 6, 11),
    ("VoltEdge Electronics", "Electronics", "Bengaluru", 7.0, 6, 12),
    ("Sahyadri Motors", "Automobile", "Pune", 6.5, 5, 9),
    ("GreenBuild Infra", "Construction", "Bengaluru", 6.0, 4, 7),
    ("HealthBridge Systems", "Healthcare", "Hyderabad", 7.0, 7, 13),
    ("QuickCart Online", "E-commerce", "Bengaluru", 8.0, 12, 22),
]

SOFTWARE_ROLES = ["Software Engineer", "Data Analyst", "Backend Developer", "Test Engineer"]
ROLES = {
    "Electronics": ["Embedded Engineer", "Hardware Engineer"],
    "Automobile": ["Design Engineer", "Production Engineer"],
    "Construction": ["Site Engineer", "Planning Engineer"],
}
# These industries take only these branches. All other companies take every branch.
BRANCHES = {"Electronics": ["ECE"], "Automobile": ["ME"], "Construction": ["CV"]}

TABLES = [
    """CREATE TABLE students (
        student_id INT PRIMARY KEY,
        name VARCHAR(60) NOT NULL,
        branch VARCHAR(10) NOT NULL,
        cgpa DECIMAL(4,2) NOT NULL,
        backlogs INT NOT NULL,
        graduation_year INT NOT NULL
    )""",
    """CREATE TABLE companies (
        company_id INT PRIMARY KEY,
        name VARCHAR(60) NOT NULL,
        industry VARCHAR(30) NOT NULL,
        city VARCHAR(30) NOT NULL,
        minimum_cgpa DECIMAL(4,2) NOT NULL
    )""",
    """CREATE TABLE offers (
        offer_id INT PRIMARY KEY,
        student_id INT NOT NULL,
        company_id INT NOT NULL,
        role VARCHAR(40) NOT NULL,
        package_lpa DECIMAL(5,2) NOT NULL,
        offer_date DATE NOT NULL,
        UNIQUE (student_id, company_id),
        FOREIGN KEY (student_id) REFERENCES students (student_id),
        FOREIGN KEY (company_id) REFERENCES companies (company_id)
    )""",
]


def make_students():
    names = [f"{first} {last}" for first in FIRST_NAMES for last in LAST_NAMES]
    random.shuffle(names)
    students = []
    for branch, count in STUDENTS_PER_BRANCH.items():
        for _ in range(count):
            cgpa = round(min(9.8, max(5.5, random.gauss(7.6, 0.9))), 2)
            backlogs = random.choice([0, 0, 1, 2]) if cgpa < 6.8 else 0
            year = random.choice([2025, 2026])
            students.append((len(students) + 1, names.pop(), branch, cgpa, backlogs, year))
    return students


def make_companies():
    return [(number, *company[:4]) for number, company in enumerate(COMPANIES, start=1)]


def make_offers(students):
    offers = []
    for student_id, _, branch, cgpa, backlogs, year in students:
        if backlogs > 0:
            continue
        for company_id, company in enumerate(COMPANIES, start=1):
            _, industry, _, minimum_cgpa, low, high = company
            if cgpa < minimum_cgpa or branch not in BRANCHES.get(industry, STUDENTS_PER_BRANCH):
                continue
            # A company that takes only this branch gives it more offers.
            if random.random() > (0.45 if industry in BRANCHES else 0.12):
                continue
            role = random.choice(ROLES.get(industry, SOFTWARE_ROLES))
            package = round(random.uniform(low, high), 1)
            # Offers come from August to March, before the student graduates.
            offer_date = date(year - 1, 8, 1) + timedelta(days=random.randint(0, 230))
            offers.append((len(offers) + 1, student_id, company_id, role, package, offer_date))
    return offers


def main():
    load_dotenv()
    for name in ("MYSQL_PASSWORD", "READER_PASSWORD"):
        if not os.getenv(name):
            raise SystemExit(f"{name} is missing. Add it to the .env file.")

    random.seed(7)  # The same data every time
    students = make_students()
    companies = make_companies()
    offers = make_offers(students)

    try:
        connection = mysql.connector.connect(
            host="localhost",
            user=os.getenv("MYSQL_USER", "root"),
            password=os.getenv("MYSQL_PASSWORD"),
        )
    except mysql.connector.Error as error:
        raise SystemExit(f"Could not connect to MySQL: {error}")

    cursor = connection.cursor()
    cursor.execute(f"DROP DATABASE IF EXISTS {DATABASE}")
    cursor.execute(f"CREATE DATABASE {DATABASE}")
    cursor.execute(f"USE {DATABASE}")
    for table in TABLES:
        cursor.execute(table)
    cursor.executemany("INSERT INTO students VALUES (%s, %s, %s, %s, %s, %s)", students)
    cursor.executemany("INSERT INTO companies VALUES (%s, %s, %s, %s, %s)", companies)
    cursor.executemany("INSERT INTO offers VALUES (%s, %s, %s, %s, %s, %s)", offers)
    connection.commit()

    # The AI uses this user. It can read placement_db and nothing else.
    cursor.execute(f"DROP USER IF EXISTS '{READER}'@'localhost'")
    cursor.execute(f"CREATE USER '{READER}'@'localhost' IDENTIFIED BY %s", (os.getenv("READER_PASSWORD"),))
    cursor.execute(f"GRANT SELECT ON {DATABASE}.* TO '{READER}'@'localhost'")

    print(f"Created {DATABASE}: {len(students)} students, {len(companies)} companies, {len(offers)} offers.\n")
    cursor.execute(
        """SELECT s.branch, COUNT(DISTINCT s.student_id), COUNT(DISTINCT o.student_id), MAX(o.package_lpa)
           FROM students s LEFT JOIN offers o ON o.student_id = s.student_id
           GROUP BY s.branch ORDER BY s.branch"""
    )
    print("Branch  Students  Placed  Highest LPA")
    for branch, total, placed, highest in cursor:
        print(f"{branch:<8}{total:<10}{placed:<8}{highest}")
    connection.close()
    print(f"\nCreated the read-only user {READER}.")


if __name__ == "__main__":
    main()
