# Roadmap — Kế hoạch và tiến độ thực tế

## Kế hoạch công việc

Khung kế hoạch: Product Discovery → Business Analysis → Requirements Specification → System Design → UX/UI → Development Planning → Implementation → Testing & Acceptance → Deployment → Continuous Improvement. Có thể lặp theo nhóm chức năng; không bỏ qua điều kiện đầu vào.

| Task | Nội dung | Trạng thái |
|---|---|---|
| SETUP-01 | Khởi tạo bộ tài liệu nguồn | COMPLETED |
| BA-01 | Cơ cấu tổ chức Hội Thánh | IN_PROGRESS |
| BA-02 | Quản lý tín hữu | NOT_STARTED |
| BA-03 | Quản lý Chi Phái | NOT_STARTED |
| BA-04 | Quản lý Ban Ngành | PARTIAL |
| BA-05 | Quản lý Ban Chuyên Trách | NOT_STARTED |
| BA-06 | Ban Chấp Sự, Ban Trị Sự | PARTIAL |
| BA-07 | Tài chính | PARTIAL |
| BA-08 | Cơ Đốc Giáo Dục | PARTIAL |
| BA-09 | Người dùng và quyền hạn | NOT_STARTED |
| BA-10 | Thống kê và báo cáo | NOT_STARTED |

PARTIAL: đã có một số quy tắc, chưa nghiệm thu task. NOT_STARTED: chưa mở task chính thức, có thể đã thảo luận. Product Discovery đã có định hướng, chưa đánh dấu nghiệm thu riêng. Các task SRS/thiết kế/lập trình chi tiết chưa lập khi BRD chưa chốt. SETUP-01 là mã khởi tạo quản trị tài liệu, không thay đổi thứ tự BA.

## Hiện trạng và tiến độ thực tế

- Repository: laphongten/echurch (public), main.
- Nền tảng trước khi khởi tạo tài liệu: commit c1aef413bebf6220c644b6b1052862e05cb89277 có Django, accounts, config và CI. Không xác nhận kết quả test hay trạng thái VPS từ việc đọc mã.
- SETUP-01: tại mốc khởi tạo đã ghi và đọc lại 9 tài liệu gốc + 1 báo cáo trên main; commit khởi tạo 743d3f70f9d8c23d3435826b1ebf1be384e6102b chỉ chứa 10 file tài liệu. Không kiểm thử ứng dụng vì không sửa mã; CI/VPS chưa xác minh. Cơ cấu nguồn hiện hành là 7 file theo D-012; xem bảng trạng thái và báo cáo SETUP-01.
- Business Analysis: trạng thái từng task lấy từ bảng kế hoạch trên; các yêu cầu đã trao đổi hoặc chốt một phần xem BRD và DECISIONS. Chưa nghiệm thu toàn bộ các task BA.
- SRS, thiết kế chi tiết, triển khai các phân hệ: chưa xác nhận hoàn thành.
- Điều hướng công việc: xem WORKFLOW.md. Báo cáo chi tiết: [SETUP-01](reports/SETUP-01.md).
