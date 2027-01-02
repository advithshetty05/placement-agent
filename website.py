"""The website for the placement agent.

Run: streamlit run website.py
"""
from decimal import Decimal

import mysql.connector
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import GroqError

from ask import explain_groq_error, start_agent
from database import connect, run_query

EXAMPLES = {
    "Placed in each branch": "What percentage of students are placed in each branch?",
    "Top 5 companies": "Which 5 companies gave the most offers?",
    "Highest packages": "Who got the highest package in each branch?",
}
SUMMARY = """SELECT (SELECT COUNT(*) FROM students),
                    (SELECT COUNT(DISTINCT student_id) FROM offers),
                    (SELECT COUNT(*) FROM companies),
                    (SELECT MAX(package_lpa) FROM offers)"""


@st.cache_data(ttl=600)
def read_summary():
    connection = connect()
    try:
        return run_query(connection, SUMMARY)[1][0]
    finally:
        connection.close()


def make_table(columns, rows):
    """Turn the rows into a pandas table, with numbers that a chart can use."""
    names = [f"{name} ({i})" if columns.index(name) != i else name for i, name in enumerate(columns)]
    rows = [[float(value) if isinstance(value, Decimal) else value for value in row] for row in rows]
    return pd.DataFrame(rows, columns=names)


def can_be_chart(table):
    """A bar chart needs one column of different names and one column of numbers."""
    if table.shape[1] != 2 or not 2 <= len(table) <= 20:
        return False
    label, number = table.columns
    return (table[label].is_unique and not pd.api.types.is_numeric_dtype(table[label])
            and pd.api.types.is_numeric_dtype(table[number]))


def show_answer(question, result):
    st.subheader(question)
    tries = result.get("tries", [])
    if result["sql"] is None:
        st.info("The placement data cannot answer this.")
    elif result["error"]:
        st.warning("The agent could not write a correct query. Try asking in another way.")
    elif not result["rows"]:
        st.info("No rows found.")
    else:
        table = make_table(result["columns"], result["rows"])
        if table.shape == (1, 1):
            st.metric(table.columns[0].replace("_", " "), str(result["rows"][0][0]))
        else:
            if can_be_chart(table):
                st.bar_chart(table, x=table.columns[0], y=table.columns[1],
                             color="#0f766e", sort=False)
            st.dataframe(table, hide_index=True)
        if result["more"]:
            st.caption(f"Only the first {len(table)} rows are shown.")

    if tries:
        title = "SQL" if len(tries) == 1 else f"SQL ({len(tries)} queries)"
        with st.expander(title):
            for sql, error in tries:
                st.code(sql, language="sql")
                if error:
                    st.error(error)


load_dotenv()
st.set_page_config(page_title="Placement Data Agent", page_icon="🎓")
st.title("Placement Data Agent")
st.write("Ask about students, companies and offers in English. All data is made up.")

try:
    students, placed, companies, highest = read_summary()
except mysql.connector.Error as error:
    st.error(f"Could not connect to MySQL: {error}")
    st.stop()
for box, label, value in zip(st.columns(4), ["Students", "Placed", "Companies", "Highest LPA"],
                             [students, placed, companies, highest]):
    box.metric(label, str(value))

with st.form("ask", clear_on_submit=True):
    question = st.text_input("Question", max_chars=300, placeholder="How many CSE students are placed?")
    asked = st.form_submit_button("Ask", type="primary")
for box, (label, example) in zip(st.columns(3), EXAMPLES.items()):
    if box.button(label, width="stretch"):
        question, asked = example, True

if asked and question.strip():
    try:
        with st.spinner("Writing the SQL..."):
            answer = start_agent().invoke({"question": question.strip()})
        st.session_state.last = (question.strip(), answer)
    except GroqError as error:
        st.session_state.pop("last", None)
        st.error(explain_groq_error(error))
    except SystemExit as error:
        st.error(str(error))
if "last" in st.session_state:
    show_answer(*st.session_state.last)
