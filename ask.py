"""Ask questions about the placement data in English.

Run: python ask.py
"""
import os

import mysql.connector
from dotenv import load_dotenv
from groq import APIConnectionError, AuthenticationError, Groq, GroqError, RateLimitError

from database import SCHEMA, connect, run_query

MODEL = "openai/gpt-oss-120b"
NO_ANSWER = "NOT IN DATA"


def build_prompt(question):
    return f"""You write MySQL 8 queries for a college placement database.

Tables:
{SCHEMA}

Rules:
- Write one SELECT query that answers the question. Reply with only the SQL.
- A student is placed if the student has at least one offer.
- When you count students, count each student once, even with many offers.
- To compare a student's package, use the student's highest offer.
- Show names, not only id numbers. Give each column a clear name.
- For "highest", "lowest" or "top" questions, include everyone who is tied.
- Do not add a condition that the question does not ask for.
- If these tables cannot answer the question, reply with only: {NO_ANSWER}

Question: {question}"""


def clean_sql(text):
    """Remove the ```sql marks that the AI sometimes adds."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("sql"):
            text = text[3:]
    return text.strip().rstrip(";").strip()


def write_sql(client, question):
    """Return the SQL for the question, or None when the data cannot answer it."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": build_prompt(question)}],
        temperature=0,
        reasoning_effort="low",
        max_completion_tokens=2000,
    )
    sql = clean_sql(response.choices[0].message.content or "")
    return None if not sql or NO_ANSWER in sql.upper() else sql


def show_table(columns, rows, more):
    if not rows:
        print("No rows found.")
        return
    table = [columns] + [["-" if value is None else str(value) for value in row] for row in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(columns))]
    for number, line in enumerate(table):
        print("  ".join(value.ljust(width) for value, width in zip(line, widths)).rstrip())
        if number == 0:
            print("  ".join("-" * width for width in widths))
    if more:
        print(f"Only the first {len(rows)} rows are shown.")


def main():
    load_dotenv()
    for name in ("READER_PASSWORD", "GROQ_API_KEY"):
        if not os.getenv(name):
            raise SystemExit(f"{name} is missing. Add it to the .env file.")
    try:
        connection = connect()
    except mysql.connector.Error as error:
        raise SystemExit(f"Could not connect to MySQL: {error}")
    client = Groq()

    print("Ask about students, companies and offers. Press Enter with no question to stop.")
    while question := input("\nQuestion: ").strip():
        try:
            sql = write_sql(client, question)
            if sql is None:
                print("The placement data cannot answer this.")
                continue
            print(f"\nSQL:\n{sql}\n")
            show_table(*run_query(connection, sql))
        except AuthenticationError:
            print("The Groq API key is wrong. Check the .env file.")
        except RateLimitError:
            print("The Groq limit is reached. Wait a minute and try again.")
        except APIConnectionError:
            print("Could not reach Groq. Check your internet.")
        except GroqError as error:
            print(f"Groq error: {error}")
        except ValueError as error:
            print(error)
        except mysql.connector.Error as error:
            print(f"The SQL did not work: {error}")
    connection.close()


if __name__ == "__main__":
    main()
