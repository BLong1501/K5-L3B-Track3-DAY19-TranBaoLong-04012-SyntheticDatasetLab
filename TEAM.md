# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `TranBaoLong04012`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): Repo `K5-L3B-Track3-DAY19-TranBaoLong-04012-SyntheticDatasetLab` ([SUBMISSION.md](SUBMISSION.md), `src/`, `dataset/`, `tests/`)
- Task nhóm chọn: Text-to-SQL trên SQLite (CSDL quản lý sinh viên 4 bảng, kiểm tra chéo 2 DB primary/shadow)

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Trần Bảo Long | 2A202604012 | Toàn bộ (Environment, Verifier, Red-team, Dataset & Báo cáo) |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## TranBaoLong-2A202604012

### Phần việc phụ trách

Cả Phần 1 (Environment `src/env.py`, `src/tasks.py`; Verifier `src/verifier.py`; Red-team `src/red_team.py`) và Phần 2 (Pipeline sinh & lọc dataset `src/generate_dataset.py`, kết quả trong `dataset/`, test `tests/test_lab19.py`, báo cáo `SUBMISSION.md`).

### Đóng góp cụ thể

- **Task & Environment:** Tạo `TextToSQLEnv` trên SQLite với 4 bảng (`departments`, `students`, `courses`, `enrollments`), 15 task tiếng Việt (`5 easy`, `5 medium`, `5 hard`) kèm `primary` DB và `shadow` DB khác dữ liệu.
- **Verifier & Tự thử lừa:** `verify_sql` ép read-only (`SELECT`/`WITH`, chặn từ khóa nguy hiểm và bật `sqlite3.set_authorizer`), so khớp cột/multiset/thứ tự trên cả 2 DB. Đã chạy 7 ca thử lừa (`src/red_team.py`): Naive Verifier bị lừa 3/7 ca (`A1` hardcode scalar, `A2` hardcode rows, `A4` bỏ `ORDER BY`), Patched Verifier chặn 7/7 ca.
- **Dataset:** Dùng `gemini-3.5-flash-lite` (`--rollouts 3 --temperature 0.7`) sinh **45** mẫu, giữ **37** mẫu (`dataset/kept.jsonl`, 82.22%), loại **8** mẫu (`dataset/rejected.jsonl`, 17.78%) kèm lý do cụ thể (`got ITE` do fence ```` ```sqlite ````, thiếu tie-breaker ở `T07`, dư cột ở `T13`).
- **AI coding assistant:** Có sử dụng AI coding assistant để hỗ trợ thiết kế, viết code, kiểm thử và tổng hợp báo cáo.

### Bằng chứng

- Code & báo cáo: `src/env.py`, `src/tasks.py`, `src/verifier.py`, `src/red_team.py`, `src/generate_dataset.py`, `tests/test_lab19.py`, `dataset/stats.json`, `SUBMISSION.md`.
- Lệnh kiểm chứng unit test & red-team: `python -m unittest discover -s tests -v` (3/3 PASS).
- Lệnh sinh & lọc lại dataset: `python src/generate_dataset.py --provider gemini --model gemini-3.5-flash-lite --rollouts 3 --temperature 0.7`.
