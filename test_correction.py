"""Give the agent a wrong query for each question and see if it corrects the query.

Run: python test_correction.py
"""
from groq import GroqError

from ask import explain_groq_error, show_result, start_agent

# question, wrong query, correct answer
TESTS = [
    ("What is the highest package?", "SELECT MAX(salary) FROM offers", "30.70"),
    ("How many students are in AIDS?", "SELECT COUNT(*) FROM student WHERE branch = 'AIDS'", "50"),
    ("How many students are placed?", "SELECT COUNT(DISTINCT student_id FROM offers", "145"),
]


def main():
    agent = start_agent()
    corrected = 0
    for question, wrong_sql, answer in TESTS:
        print(f"\n{'=' * 60}\nQuestion: {question}")
        try:
            result = agent.invoke({"question": question, "sql": wrong_sql})
        except GroqError as error:
            raise SystemExit(explain_groq_error(error))
        show_result(result)
        corrected += any(answer in map(str, row) for row in result.get("rows", []))
    print(f"\nCorrected {corrected} of {len(TESTS)} wrong queries.")


if __name__ == "__main__":
    main()
