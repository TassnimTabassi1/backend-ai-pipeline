"""Repository: the ONLY file that talks to the database (Postgres)."""
import os

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()  # reads .env (does nothing inside Docker, where compose sets the variable)
DATABASE_URL = os.environ["DATABASE_URL"]


def get_db():
    # dict_row -> each row comes back as a dict: {"id": 1, "title": "...", "done": False}
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    """Create the table if it is missing, and seed 3 tasks only if it is empty."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                done BOOLEAN NOT NULL DEFAULT FALSE
            )
        """)
        count = conn.execute("SELECT COUNT(*) AS n FROM tasks").fetchone()["n"]
        if count == 0:
            conn.cursor().executemany(
                "INSERT INTO tasks (title, done) VALUES (%s, %s)",
                [("Buy milk", False), ("Walk the dog", False), ("Learn FastAPI", True)],
            )


def list_tasks():
    with get_db() as conn:
        return conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def get_task(task_id):
    """Returns the task as a dict, or None if it does not exist."""
    with get_db() as conn:
        return conn.execute("SELECT * FROM tasks WHERE id = %s", (task_id,)).fetchone()


def create_task(title):
    with get_db() as conn:
        return conn.execute(
            "INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING *", (title, False)
        ).fetchone()


def update_task(task_id, title, done):
    """Returns the updated task, or None if it does not exist."""
    with get_db() as conn:
        return conn.execute(
            "UPDATE tasks SET title = %s, done = %s WHERE id = %s RETURNING *",
            (title, done, task_id),
        ).fetchone()


def delete_task(task_id):
    """Returns True if a task was deleted, False if it did not exist."""
    with get_db() as conn:
        row = conn.execute("DELETE FROM tasks WHERE id = %s RETURNING id", (task_id,)).fetchone()
        return row is not None
