"""Ask questions about the placement data in English.

Run: python ask.py
"""
import os
import re

import mysql.connector
from dotenv import load_dotenv
from groq import APIConnectionError, AuthenticationError, Groq, GroqError, RateLimitError

from agent import build_agent
from database import connect


def start_agent():
    """Read .env, connect to MySQL and Groq, and return the agent."""
    load_dotenv()
    for name in ("READER_PASSWORD", "GROQ_API_KEY"):
        if not os.getenv(name):
            raise SystemExit(f"{name} is missing. Add it to the .env file.")
    try:
        connection = connect()
    except mysql.connector.Error as error:
        raise SystemExit(f"Could not connect to MySQL: {error}")
    return build_agent(Groq(), connection)


def explain_groq_error(error):
    if isinstance(error, AuthenticationError):
        return "The Groq API key is wrong. Check the .env file."
    if isinstance(error, RateLimitError):
        wait = re.search(r"try again in ([\dhms.]+\w)", str(error))
        return f"The Groq limit is reached. Try again in {wait[1] if wait else 'a few minutes'}."
    if isinstance(error, APIConnectionError):
        return "Could not reach Groq. Check your internet."
    return f"Groq error: {error}"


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


def show_result(result):
    for number, (sql, error) in enumerate(result.get("tries", []), start=1):
        print(f"\nQuery {number}:\n{sql}")
        if error:
            print(f"Error: {error}")
    print()
    if result["sql"] is None:
        print("The placement data cannot answer this.")
    elif result["error"]:
        print("The agent could not write a correct query. Try asking in another way.")
    else:
        show_table(result["columns"], result["rows"], result["more"])


def main():
    agent = start_agent()
    print("Ask about students, companies and offers. Press Enter with no question to stop.")
    while question := input("\nQuestion: ").strip():
        try:
            show_result(agent.invoke({"question": question}))
        except GroqError as error:
            print(explain_groq_error(error))


if __name__ == "__main__":
    main()
