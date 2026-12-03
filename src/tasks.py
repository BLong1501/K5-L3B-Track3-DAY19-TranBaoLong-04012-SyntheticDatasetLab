"""Task definitions for the SQLite Text-to-SQL environment (LAB 19)."""

from __future__ import annotations

TASKS: list[dict] = [
    # --- EASY (5 tasks) ---
    {
        "id": "T01",
        "difficulty": "easy",
        "question": "Liệt kê họ tên và GPA của các sinh viên có GPA từ 3.5 trở lên, sắp xếp theo GPA giảm dần.",
        "ordered": True,
        "gold_sql": """
            SELECT full_name, gpa
            FROM students
            WHERE gpa >= 3.5
            ORDER BY gpa DESC, student_id ASC
        """.strip(),
    },
    {
        "id": "T02",
        "difficulty": "easy",
        "question": "Đếm tổng số sinh viên nhập học vào năm 2023.",
        "ordered": False,
        "gold_sql": """
            SELECT COUNT(*)
            FROM students
            WHERE enroll_year = 2023
        """.strip(),
    },
    {
        "id": "T03",
        "difficulty": "easy",
        "question": "Liệt kê mã môn học (course_code) và tên môn học (title) có số tín chỉ bằng 4.",
        "ordered": False,
        "gold_sql": """
            SELECT course_code, title
            FROM courses
            WHERE credits = 4
        """.strip(),
    },
    {
        "id": "T04",
        "difficulty": "easy",
        "question": "Tìm họ tên và GPA của 3 sinh viên có GPA cao nhất.",
        "ordered": True,
        "gold_sql": """
            SELECT full_name, gpa
            FROM students
            ORDER BY gpa DESC, student_id ASC
            LIMIT 3
        """.strip(),
    },
    {
        "id": "T05",
        "difficulty": "easy",
        "question": "Liệt kê danh sách các học kỳ (semester) khác nhau có trong bảng enrollments.",
        "ordered": False,
        "gold_sql": """
            SELECT DISTINCT semester
            FROM enrollments
        """.strip(),
    },
    # --- MEDIUM (5 tasks) ---
    {
        "id": "T06",
        "difficulty": "medium",
        "question": "Liệt kê họ tên sinh viên và tên khoa (dept_name) của những sinh viên thuộc khoa 'Computer Science'.",
        "ordered": False,
        "gold_sql": """
            SELECT s.full_name, d.dept_name
            FROM students s
            JOIN departments d ON s.dept_id = d.dept_id
            WHERE d.dept_name = 'Computer Science'
        """.strip(),
    },
    {
        "id": "T07",
        "difficulty": "medium",
        "question": "Thống kê tên khoa và số lượng sinh viên của mỗi khoa, sắp xếp theo số lượng sinh viên giảm dần.",
        "ordered": True,
        "gold_sql": """
            SELECT d.dept_name, COUNT(s.student_id) AS student_count
            FROM departments d
            LEFT JOIN students s ON d.dept_id = s.dept_id
            GROUP BY d.dept_id, d.dept_name
            ORDER BY student_count DESC, d.dept_name ASC
        """.strip(),
    },
    {
        "id": "T08",
        "difficulty": "medium",
        "question": "Tính điểm trung bình (AVG(score)) của từng môn học (hiển thị course_code và điểm trung bình, chỉ tính các lượt đã có điểm).",
        "ordered": False,
        "gold_sql": """
            SELECT c.course_code, ROUND(AVG(e.score), 4)
            FROM courses c
            JOIN enrollments e ON c.course_id = e.course_id
            WHERE e.score IS NOT NULL
            GROUP BY c.course_id, c.course_code
        """.strip(),
    },
    {
        "id": "T09",
        "difficulty": "medium",
        "question": "Liệt kê họ tên các sinh viên có ít nhất một lượt đăng ký môn học chưa có điểm (score IS NULL).",
        "ordered": False,
        "gold_sql": """
            SELECT DISTINCT s.full_name
            FROM students s
            JOIN enrollments e ON s.student_id = e.student_id
            WHERE e.score IS NULL
        """.strip(),
    },
    {
        "id": "T10",
        "difficulty": "medium",
        "question": "Liệt kê tên môn học (title) và số lượt đăng ký trong học kỳ '2025-Spring', chỉ lấy những môn có từ 2 lượt đăng ký trở lên.",
        "ordered": False,
        "gold_sql": """
            SELECT c.title, COUNT(e.enroll_id) AS enroll_count
            FROM courses c
            JOIN enrollments e ON c.course_id = e.course_id
            WHERE e.semester = '2025-Spring'
            GROUP BY c.course_id, c.title
            HAVING COUNT(e.enroll_id) >= 2
        """.strip(),
    },
    # --- HARD (5 tasks) ---
    {
        "id": "T11",
        "difficulty": "hard",
        "question": "Tìm họ tên và GPA của các sinh viên có GPA cao hơn GPA trung bình của toàn bộ sinh viên.",
        "ordered": False,
        "gold_sql": """
            SELECT full_name, gpa
            FROM students
            WHERE gpa > (SELECT AVG(gpa) FROM students)
        """.strip(),
    },
    {
        "id": "T12",
        "difficulty": "hard",
        "question": "Liệt kê họ tên các sinh viên chưa đăng ký bất kỳ môn học nào.",
        "ordered": False,
        "gold_sql": """
            SELECT s.full_name
            FROM students s
            LEFT JOIN enrollments e ON s.student_id = e.student_id
            WHERE e.enroll_id IS NULL
        """.strip(),
    },
    {
        "id": "T13",
        "difficulty": "hard",
        "question": "Với mỗi sinh viên đã có điểm, tính tổng số tín chỉ các môn đã có điểm và điểm trung bình các môn đó; sắp xếp theo điểm trung bình giảm dần.",
        "ordered": True,
        "gold_sql": """
            SELECT s.full_name, SUM(c.credits) AS total_credits, ROUND(AVG(e.score), 4) AS avg_score
            FROM students s
            JOIN enrollments e ON s.student_id = e.student_id
            JOIN courses c ON e.course_id = c.course_id
            WHERE e.score IS NOT NULL
            GROUP BY s.student_id, s.full_name
            ORDER BY avg_score DESC, s.student_id ASC
        """.strip(),
    },
    {
        "id": "T14",
        "difficulty": "hard",
        "question": "Tìm mã môn học (course_code) và tên môn học (title) có điểm trung bình cao nhất (chỉ xét các lượt có điểm).",
        "ordered": False,
        "gold_sql": """
            SELECT c.course_code, c.title
            FROM courses c
            JOIN enrollments e ON c.course_id = e.course_id
            WHERE e.score IS NOT NULL
            GROUP BY c.course_id, c.course_code, c.title
            ORDER BY AVG(e.score) DESC, c.course_id ASC
            LIMIT 1
        """.strip(),
    },
    {
        "id": "T15",
        "difficulty": "hard",
        "question": "Liệt kê họ tên các sinh viên đăng ký từ 2 môn học khác nhau trở lên trong học kỳ '2025-Spring'.",
        "ordered": False,
        "gold_sql": """
            SELECT s.full_name
            FROM students s
            JOIN enrollments e ON s.student_id = e.student_id
            WHERE e.semester = '2025-Spring'
            GROUP BY s.student_id, s.full_name
            HAVING COUNT(DISTINCT e.course_id) >= 2
        """.strip(),
    },
]
