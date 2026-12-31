# SRS-05 — Chi Phái

Ngày 04/12/2026. COMPLETED phần độc lập đã duyệt theo D-093; SRS-04 vẫn AWAITING_APPROVAL. Commit gốc `145c6a8fc10b96358d35ccb7d2ccec07145bc9a9`. Nguồn [BA-03](../BRD.md#ba-03--chi-phái), D-040–D-046/D-060/D-062/D-069/D-076/D-084 và SRS-02/03/04. Đặc tả [SRS-05](../SRS.md#srs-05--đặc-tả-chi-phái): 3/3 mã, 21 ca kiểm chứng dự kiến; đủ 3 mục và mã TC duy nhất trên nội dung dự kiến lưu. Đối chiếu hồ sơ CP chỉ tên, phân bổ trực tiếp theo quyền, tối đa một CP, không tự chuyển theo địa chỉ, Excel, Ngoài CP, hai chức danh cơ bản không ép đủ, giới hạn kiêm nhiệm, tài chính riêng, ngừng/xóa và bảo toàn lịch sử. Không tự xử lý OPEN-SRS-02; truy xuất gia đình chỉ theo quan hệ hợp lệ và quyền. Không chạy test phần mềm. Tiếp tục SRS-06 theo D-093.

## Cập nhật sau phê duyệt D-094–D-096

D-094 đã giải quyết ngoại lệ gia đình; phần CP không thay nghiệp vụ. Tra cứu gia đình theo quan hệ nguồn hợp lệ, kể cả chờ đại diện nếu còn thành viên hợp lệ, đúng quyền. Giữ 3 mã và 21 ca dự kiến, COMPLETED cấp đặc tả.

## Bổ sung D-125 — 31/12/2026

FR-CP-01 và FR-CP-03 đã cập nhật theo quyết định D-125: nhiệm kỳ đặc trách lấy từ BCS nguồn, BĐH CP nhiệm kỳ độc lập, chuyển CP cập nhật CSDL nguồn và danh bạ cũ/mới trong giao dịch. Các ca kiểm chứng bổ sung mô tả tại SRS-05, không thay đổi 21 ca baseline hay kết quả nghiệm thu lịch sử; pending triển khai và kiểm thử Django.
