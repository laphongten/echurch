# SRS-08 — Tài chính

Căn cứ: BRD BA-07, D-064–071/D-078–080, SRS-01–07. Đặc tả tại [SRS.md](../SRS.md#srs-08--đặc-tả-tài-chính). Commit gốc 936bc72ceee4ac944aef778136872edbbc58c92d.

- 11/11 mã FR-FIN; 87 ca kiểm chứng dự kiến, mã duy nhất. Kiểm tra truy vết mã, phạm vi, quyền Quản nhiệm, quỹ độc lập, công thức tồn, hủy/sửa/khóa, chuyển đồng thời, quyết toán và báo cáo.
- Làm rõ luồng đối chiếu/mở kỳ chịu ảnh hưởng trước khi làm đổi kỳ khóa theo D-067; không tự mở kỳ hoặc thêm duyệt giao dịch. Tồn đầu, khởi tạo, biến động có hiệu lực tách đúng D-070.
- Bàn giao thông số kỹ thuật file/lưu giữ/nhất quán/hiệu năng SRS-10 và ARCHITECTURE, không đặt giá trị chưa phê duyệt. Không phát sinh quyết định nghiệp vụ mới.
- Kết quả: COMPLETED phần đã duyệt, kiểm định tài liệu; chưa chạy ca kiểm thử phần mềm. Chuyển SRS-09 theo D-093.
