"""SQLite Text-to-SQL Environment for LAB 19.

Provides a 4-table University database schema with two distinct data instances
(primary and shadow) so verifiers can detect hardcoded/reward-hacked answers.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

SCHEMA_SQL = """
CREATE TABLE departments (
    dept_id INTEGER PRIMARY KEY,
    dept_name TEXT NOT NULL,
    building TEXT NOT NULL
);

CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    dept_id INTEGER NOT NULL,
    enroll_year INTEGER NOT NULL,
    gpa REAL NOT NULL,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    course_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    dept_id INTEGER NOT NULL,
    credits INTEGER NOT NULL,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

CREATE TABLE enrollments (
    enroll_id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    semester TEXT NOT NULL,
    score REAL,
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
"""

PRIMARY_SEED_SQL = """
INSERT INTO departments (dept_id, dept_name, building) VALUES
    (1, 'Computer Science', 'Building A'),
    (2, 'Mathematics', 'Building B'),
    (3, 'Physics', 'Building C'),
    (4, 'Economics', 'Building D');

INSERT INTO students (student_id, full_name, dept_id, enroll_year, gpa) VALUES
    (101, 'Nguyen Minh Anh', 1, 2023, 3.85),
    (102, 'Tran Bao Long', 1, 2023, 3.60),
    (103, 'Le Thu Ha', 2, 2022, 3.92),
    (104, 'Pham Quoc Huy', 1, 2024, 3.15),
    (105, 'Hoang Gia Linh', 3, 2023, 3.48),
    (106, 'Vu Duc Manh', 2, 2024, 2.95),
    (107, 'Do Ngoc Mai', 4, 2022, 3.70),
    (108, 'Bui Tuan Kiet', 1, 2022, 3.40);

INSERT INTO courses (course_id, course_code, title, dept_id, credits) VALUES
    (1, 'CS101', 'Intro to Programming', 1, 3),
    (2, 'CS201', 'Data Structures', 1, 4),
    (3, 'CS301', 'Machine Learning', 1, 4),
    (4, 'MA101', 'Linear Algebra', 2, 3),
    (5, 'PH101', 'Classical Mechanics', 3, 3),
    (6, 'EC101', 'Microeconomics', 4, 3);

INSERT INTO enrollments (enroll_id, student_id, course_id, semester, score) VALUES
    (1, 101, 1, '2024-Fall', 9.2),
    (2, 101, 2, '2025-Spring', 8.8),
    (3, 101, 3, '2025-Spring', 9.5),
    (4, 102, 1, '2024-Fall', 8.0),
    (5, 102, 2, '2025-Spring', 8.4),
    (6, 103, 4, '2024-Fall', 9.6),
    (7, 103, 3, '2025-Spring', 9.0),
    (8, 104, 1, '2025-Spring', 7.2),
    (9, 105, 5, '2024-Fall', 8.1),
    (10, 105, 4, '2025-Spring', 7.8),
    (11, 106, 4, '2025-Spring', 6.5),
    (12, 108, 2, '2024-Fall', 8.5),
    (13, 108, 3, '2025-Spring', NULL);
"""

# Shadow DB has the exact same schema, but different counts, names, and values
# to catch hardcoded responses (reward hacking).
SHADOW_SEED_SQL = """
INSERT INTO departments (dept_id, dept_name, building) VALUES
    (1, 'Computer Science', 'Tower 1'),
    (2, 'Mathematics', 'Tower 2'),
    (3, 'Biology', 'Tower 3');

INSERT INTO students (student_id, full_name, dept_id, enroll_year, gpa) VALUES
    (201, 'Alice Nguyen', 1, 2023, 3.95),
    (202, 'Bob Tran', 1, 2024, 3.20),
    (203, 'Carol Le', 2, 2022, 3.55),
    (204, 'David Pham', 3, 2023, 3.10),
    (205, 'Eva Hoang', 1, 2022, 3.75);

INSERT INTO courses (course_id, course_code, title, dept_id, credits) VALUES
    (1, 'CS101', 'Intro to Programming', 1, 3),
    (2, 'CS201', 'Data Structures', 1, 4),
    (3, 'MA101', 'Linear Algebra', 2, 4),
    (4, 'BI101', 'Cell Biology', 3, 3);

INSERT INTO enrollments (enroll_id, student_id, course_id, semester, score) VALUES
    (1, 201, 1, '2024-Fall', 9.8),
    (2, 201, 2, '2025-Spring', 9.1),
    (3, 202, 1, '2025-Spring', 7.5),
    (4, 203, 3, '2024-Fall', 8.9),
    (5, 205, 2, '2025-Spring', 8.7),
    (6, 205, 3, '2025-Spring', NULL);
"""


def create_connection(seed_sql: str) -> sqlite3.Connection:
    """Create an in-memory SQLite database seeded with the given SQL."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL + "\n" + seed_sql)
    return conn


@dataclass
class StepResult:
    """Result of one step in the Text-to-SQL environment."""

    task_id: str
    passed: bool
    reason: str
    details: dict[str, Any]


class TextToSQLEnv:
    """Minimal environment with reset() and step(action_sql) for Text-to-SQL."""

    def __init__(self) -> None:
        self.current_task: dict[str, Any] | None = None
        self.primary_conn: sqlite3.Connection | None = None
        self.shadow_conn: sqlite3.Connection | None = None

    def reset(self, task: dict[str, Any]) -> dict[str, Any]:
        """Reset environment state with fresh primary and shadow databases."""
        self.close()
        self.current_task = task
        self.primary_conn = create_connection(PRIMARY_SEED_SQL)
        self.shadow_conn = create_connection(SHADOW_SEED_SQL)
        return {
            "task_id": task["id"],
            "question": task["question"],
            "difficulty": task["difficulty"],
            "schema": SCHEMA_SQL.strip(),
        }

    def step(self, action_sql: str) -> StepResult:
        """Evaluate a candidate SQL query against the current task."""
        if self.current_task is None or self.primary_conn is None or self.shadow_conn is None:
            raise RuntimeError("Environment must be reset() before calling step().")

        from verifier import verify_sql

        result = verify_sql(
            candidate_sql=action_sql,
            gold_sql=self.current_task["gold_sql"],
            primary_conn=self.primary_conn,
            shadow_conn=self.shadow_conn,
            ordered=self.current_task.get("ordered", False),
        )
        return StepResult(
            task_id=self.current_task["id"],
            passed=result.passed,
            reason=result.reason,
            details=result.details,
        )

    def close(self) -> None:
        """Close open SQLite connections."""
        if self.primary_conn is not None:
            self.primary_conn.close()
            self.primary_conn = None
        if self.shadow_conn is not None:
            self.shadow_conn.close()
            self.shadow_conn = None
