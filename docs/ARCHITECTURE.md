# Kiến trúc kỹ thuật

Trạng thái: nền tảng mã nguồn đã tồn tại; thiết kế chức năng chưa được nghiệm thu.

## Hiện trạng kiểm tra từ GitHub
Tại commit nền c1aef413bebf6220c644b6b1052862e05cb89277, repository public laphongten/echurch, nhánh main, có manage.py, config/, accounts/, requirements.txt và .github/workflows/ci.yml. Dependencies thể hiện Django 5.2, Gunicorn, psycopg. CI dùng Python 3.12 và PostgreSQL 16, chạy dependency check, Django check, migration check, migrate và test. Đây là quan sát mã nguồn, không khẳng định CI đã pass, dịch vụ VPS đang chạy hoặc production đã triển khai.

## Định hướng đã trao đổi, cần xác nhận khi thiết kế
Ứng dụng web thống nhất, Django, PostgreSQL, giao diện server-rendered; HTMX, Caddy, systemd, Ubuntu VPS và môi trường development/production là định hướng trước đó, chưa xác minh đầy đủ cấu hình thực tế. Tránh microservices và kế toán kép không cần thiết. Phải cách ly dữ liệu từng Hội Thánh, bảo vệ dữ liệu tín hữu và tài chính, không đưa bí mật lên repository.

## Chưa thiết kế
Domain model, ERD, database schema, API, quyền hạn kỹ thuật và kiến trúc triển khai chi tiết chờ BRD/SRS tương ứng. Không lấy đề xuất kỹ thuật làm quyết định đã duyệt.
