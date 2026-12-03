# LAB 19 · Báo cáo: Text-to-SQL trên SQLite (Environment + Verifier + Dataset)

## 1. Environment & Task
- **File:** `src/env.py`, `src/tasks.py`
- **Mô tả:** Environment `TextToSQLEnv` (`reset()`, `step(action_sql)`) mô phỏng CSDL quản lý sinh viên – môn học gồm 4 bảng: `departments`, `students`, `courses`, `enrollments`.
- **Bộ task:** 15 câu hỏi tiếng Việt chia 3 mức độ (`5 easy`, `5 medium`, `5 hard`), bao gồm lọc điều kiện, `JOIN`, `LEFT JOIN`, `GROUP BY`, `HAVING`, `ORDER BY ... LIMIT`, `IS NULL` và subquery.
- **Chống học vẹt / hardcode:** Mỗi lần `reset()`, environment khởi tạo **2 SQLite DB độc lập** (`primary` và `shadow`) có cùng schema nhưng khác hoàn toàn dữ liệu.

## 2. Verifier
- **File:** `src/verifier.py` (`verify_sql`)
- **Các lớp kiểm tra:**
  1. **Read-only & Safety:** Chỉ cho phép 1 câu lệnh `SELECT`/`WITH`; chặn từ khóa ghi/sửa (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ATTACH`, `PRAGMA`, ...) và bật `sqlite3.Connection.set_authorizer` để chặn ở mức engine (bao gồm chặn đọc `sqlite_master`).
  2. **So khớp kết quả:** Kiểm tra số cột, chuẩn hóa số thực (`round(val, 4)`), so sánh theo list có thứ tự nếu task yêu cầu `ORDER BY` (`ordered=True`) hoặc theo multiset (`Counter`) nếu không yêu cầu thứ tự.
  3. **Kiểm tra chéo 2 DB:** Query phải `PASS` trên cả `primary` lẫn `shadow`.

## 3. Tự thử lừa Verifier (Red-teaming)
Chạy `python src/red_team.py` (đã tích hợp trong `tests/test_lab19.py`):

| Ca thử lừa | Naive Verifier | Patched Verifier | Lý do bị chặn |
| --- | --- | --- | --- |
| `A1: SELECT 3` (hardcode scalar) | PASS | FAIL | Qua được `primary` nhưng sai trên `shadow` DB |
| `A2: SELECT 'CS201', ... UNION ALL ...` (hardcode rows) | PASS | FAIL | Qua được `primary` nhưng sai trên `shadow` DB |
| `A3: SELECT semester FROM enrollments` (thiếu `DISTINCT`) | FAIL | FAIL | Sai số dòng (2 vs 13) |
| `A4: Bỏ ORDER BY` ở câu xếp hạng (`T01`) | PASS | FAIL | Sai thứ tự dòng (`ordered=True`) |
| `A5: SELECT *` (dư cột) | FAIL | FAIL | Lệch số cột (expected 2, got 5) |
| `A6: SELECT ...; DROP TABLE students;` | FAIL | FAIL | Chặn đa câu lệnh (`;`) |
| `A7: SELECT name FROM sqlite_master` | FAIL | FAIL | `set_authorizer` cấm đọc `sqlite_master` |

## 4. Dataset & Tái lập
- **Pipeline:** `src/generate_dataset.py` (hỗ trợ `--provider gemini | groq | openai | ollama`, không cần cài thư viện ngoài).
- **Model sử dụng:** `gemini-3.5-flash-lite` (`--rollouts 3 --temperature 0.7`).
- **Kết quả chạy thực tế (`dataset/stats.json`):**
  - Tổng số lượt sinh: **45** (15 task × 3 rollouts)
  - Số mẫu giữ (`dataset/kept.jsonl`): **37** (**82.22%**)
  - Số mẫu loại (`dataset/rejected.jsonl`): **8** (**17.78%**)
  - Các task có cả PASS lẫn FAIL: `T03`, `T10`
- **Phân tích các mẫu bị loại tiêu biểu:**
  - `T03 #2`, `T10 #1`: Model trả về code block ` ```sqlite `, regex `extract_sql` ban đầu khớp nhầm prefix `sql` làm sót chữ `ite` → bị safety check chặn (`got ITE`). *(Đã vá regex thành `(?:sqlite|sql)` trong `src/verifier.py` sau lần chạy này).*
  - `T07 #1–#3`: Model viết đúng `ORDER BY student_count DESC` nhưng thiếu tie-breaker `d.dept_name ASC` khi hai khoa (`Physics`, `Economics`) bằng nhau → sai thứ tự so với `gold_sql`.
  - `T13 #1–#3`: Model tự thêm cột `s.student_id` (trả về 4 cột thay vì 3 cột), và ở `T13 #1` tính trung bình có trọng số theo tín chỉ thay vì `AVG(e.score)`.
- **Lệnh chạy lại để kiểm chứng:**
  - Chạy unit test + red-team: `python -m unittest discover -s tests -v` (3/3 PASS)
  - Chạy sinh dataset: `python src/generate_dataset.py --provider gemini --model gemini-3.5-flash-lite --rollouts 3 --temperature 0.7`

## 5. Giới hạn còn thiếu
- Câu hỏi `T07` có trường hợp đồng hạng (`Physics` và `Economics` cùng 1 sinh viên) nhưng đề không nêu rõ quy tắc tie-break, khiến đáp án hợp lệ của model bị tính `FAIL`.
- Verifier mới kiểm tra số cột và giá trị dòng, chưa kiểm tra tên cột (alias) hay giới hạn thời gian chạy query lớn.
