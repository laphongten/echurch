# Kiến trúc kỹ thuật

Trạng thái: nền tảng mã nguồn đã tồn tại; thiết kế chức năng chưa được nghiệm thu.

## Hiện trạng kiểm tra từ GitHub
Tại commit nền c1aef413bebf6220c644b6b1052862e05cb89277, repository public laphongten/echurch, nhánh main, có manage.py, config/, accounts/, requirements.txt và .github/workflows/ci.yml. Dependencies thể hiện Django 5.2, Gunicorn, psycopg. CI dùng Python 3.12 và PostgreSQL 16, chạy dependency check, Django check, migration check, migrate và test. Đây là quan sát mã nguồn, không khẳng định CI đã pass, dịch vụ VPS đang chạy hoặc production đã triển khai.

## Định hướng đã trao đổi, cần xác nhận khi thiết kế
Ứng dụng web thống nhất, Django, PostgreSQL, giao diện server-rendered; HTMX, Caddy, systemd, Ubuntu VPS và môi trường development/production là định hướng trước đó, chưa xác minh đầy đủ cấu hình thực tế. Tránh microservices và kế toán kép không cần thiết. Phải cách ly dữ liệu từng Hội Thánh, bảo vệ dữ liệu tín hữu và tài chính, không đưa bí mật lên repository.

## Chưa thiết kế
Domain model, ERD, database schema, API, quyền hạn kỹ thuật và kiến trúc triển khai chi tiết chờ BRD/SRS tương ứng. Không lấy đề xuất kỹ thuật làm quyết định đã duyệt.

## Ràng buộc kiến trúc theo phạm vi MVP

Căn cứ [BRD](BRD.md#phạm-vi-sản-phẩm-và-mvp) và [SRS](SRS.md#yêu-cầu-hệ-thống-đã-có-căn-cứ-nghiệp-vụ--baseline-chưa-nghiệm-thu-srs), D-014/D-015:

- Giữ Hội Thánh là ranh giới cách ly dữ liệu; Chi Phái và Ban Ngành là phạm vi nghiệp vụ nội bộ. Không tạo tenant hoặc ứng dụng riêng cho từng Ban.
- Cơ chế xác thực và phân quyền phía server phải hỗ trợ phạm vi Hội Thánh/đơn vị, kiểm tra quyền đối với thao tác và truy vấn dữ liệu; không dựa vào ID do client gửi hoặc chỉ ẩn giao diện.
- Duy trì hồ sơ Tín Hữu chính thức dùng chung trong Hội Thánh; quan hệ Ban viên tham chiếu hồ sơ này, tránh dữ liệu trùng. Phạm vi sửa hồ sơ chung chờ nghiệp vụ được duyệt.
- Cách ly sổ, số dư và báo cáo tài chính theo đơn vị; thao tác của một đơn vị không tự động làm thay đổi sổ hoặc số dư đơn vị khác. Kiểm soát cả đọc và ghi.
- Giữ khả năng bổ sung phân hệ sau MVP mà không đặt chúng làm phụ thuộc bắt buộc, không xây sẵn schema/API/module chưa cần thiết.

Đây là ràng buộc thiết kế, không phải thiết kế chi tiết hay quyết định thay đổi kiến trúc cốt lõi. Domain model, schema, cơ chế quyền cụ thể, giao dịch, triển khai và các nội dung OPEN chờ SRS/BA tương ứng. Không thiết kế chi tiết phân hệ tạm hoãn.
