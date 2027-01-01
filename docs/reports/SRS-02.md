# SRS-02 — Hội Thánh và cơ cấu tổ chức

Ngày 04/12/2026. COMPLETED trong phạm vi chức năng đã duyệt, theo D-093. Nguồn [BRD BA-01](../BRD.md#ba-01--cơ-cấu-tổ-chức), SRS-01 và DECISIONS. Commit gốc `d43ef0e15182f343c61bab6f7e5b72ec52fbb46f`.

Đã đặc tả 9/9 mã FR-HT-01–06, FR-MV-01–03 tại [SRS-02](../SRS.md#srs-02--đặc-tả-hội-thánh-và-cơ-cấu-tổ-chức), gồm tác nhân, dữ liệu, tiền/hậu điều kiện, luồng, ngoại lệ, quyền và 32 ca kiểm chứng dự kiến có mã riêng. Đối chiếu D-018 11 trường, D-023/D-024/D-073 đăng ký và xác minh, D-064 2 quỹ HT/1 quỹ đơn vị, D-034 không CP/BN nội bộ cơ sở, D-027 tối đa một Quản nhiệm, D-019/D-078 hạn chế tài chính. Kiểm tra tài liệu dự kiến lưu: 9/9 mã có mục chi tiết, 32/32 mã ca kiểm chứng duy nhất, 72 mã yêu cầu giữ nguyên. Không thực thi ca kiểm thử phần mềm.

Quyết định thực thi trong phạm vi SRS: đối chiếu tối thiểu tên và địa chỉ HT cho nghi trùng, chuyển xác minh chứ không tự từ chối/cấp quyền; không chốt thuật toán hoặc ngưỡng. OPEN-SRS-01/04 (xác minh đặc biệt, thông số phát hiện/bảo mật) bàn giao SRS-03/10/ARCHITECTURE; chưa coi chính sách đã chốt, SRS-11 kiểm tra điều kiện nghiệm thu. Không đặt thêm trường bắt buộc HN/DN hoặc Mục vụ ngoài căn cứ nguồn. Quyền/quan hệ/điều hành/quỹ do nhóm chủ trì tiếp nhận. Không có blocker đối với đặc tả phần đã duyệt của SRS-02; tiếp tục SRS-03 theo D-093.

## Cập nhật sau phê duyệt D-094–D-096

D-095 đã phê duyệt nguyên tắc xác minh ngoại lệ, lưu căn cứ/kết quả; chưa đủ căn cứ hoặc tranh chấp không kích hoạt/cấp quyền HT cũ. Bổ sung một ca dự kiến (33 ca tổng cộng). Tiêu chí phát hiện và hình thức chứng cứ cụ thể thuộc thiết kế theo D-095/D-096; không thay quyền hoặc quy trình kích hoạt bình thường. COMPLETED cấp đặc tả.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-129/D-130/D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Khung Home/Tổ chức, HN/DN và quỹ khởi tạo theo loại đơn vị, Quản nhiệm từ nguồn.
- Kiểm chứng bổ sung: V145-01/07 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
