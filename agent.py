"""The agent: write SQL, run it, and correct it when MySQL gives an error.

    write_sql --> run_sql --> finished
        ^            |
        +-- error ---+   (at most MAX_TRIES queries)
"""
from typing import TypedDict

import mysql.connector
from langgraph.graph import END, START, StateGraph

from database import SCHEMA, run_query

MODEL = "openai/gpt-oss-120b"
NO_ANSWER = "NOT IN DATA"
MAX_TRIES = 3


class State(TypedDict, total=False):
    """What the agent remembers while it works on one question."""
    question: str
    sql: str | None      # None when the data cannot answer the question
    error: str | None    # The last MySQL error
    tries: list          # Every query that was run, with its error
    columns: list
    rows: list
    more: bool


def build_prompt(question, sql=None, error=None):
    prompt = f"""You write MySQL 8 queries for a college placement database.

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
    if error:
        prompt += f"\n\nYour last query failed.\nQuery:\n{sql}\nError: {error}\nWrite a corrected query."
    return prompt


def clean_sql(text):
    """Remove the ```sql marks that the AI sometimes adds."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("sql"):
            text = text[3:]
    return text.strip().rstrip(";").strip()


def ask_ai(client, prompt):
    """Return the SQL, or None when the data cannot answer the question."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        reasoning_effort="low",
        max_completion_tokens=2000,
    )
    sql = clean_sql(response.choices[0].message.content or "")
    return None if not sql or NO_ANSWER in sql.upper() else sql


def build_agent(client, connection):
    def write_sql(state):
        prompt = build_prompt(state["question"], state.get("sql"), state.get("error"))
        return {"sql": ask_ai(client, prompt)}

    def run_sql(state):
        tries = state.get("tries", [])
        try:
            columns, rows, more = run_query(connection, state["sql"])
        except (ValueError, mysql.connector.Error) as error:
            return {"error": str(error), "tries": tries + [(state["sql"], str(error))]}
        return {"error": None, "tries": tries + [(state["sql"], None)],
                "columns": columns, "rows": rows, "more": more}

    def after_write(state):
        return "run_sql" if state["sql"] else END

    def after_run(state):
        return "write_sql" if state["error"] and len(state["tries"]) < MAX_TRIES else END

    graph = StateGraph(State)
    graph.add_node("write_sql", write_sql)
    graph.add_node("run_sql", run_sql)
    # A question normally starts at write_sql. When a query is given, it starts at run_sql.
    graph.add_conditional_edges(START, lambda state: "run_sql" if state.get("sql") else "write_sql",
                                ["write_sql", "run_sql"])
    graph.add_conditional_edges("write_sql", after_write, ["run_sql", END])
    graph.add_conditional_edges("run_sql", after_run, ["write_sql", END])
    return graph.compile()
