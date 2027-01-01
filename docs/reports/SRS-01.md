# SRS-01 — Chuẩn hóa yêu cầu và ma trận truy vết

Ngày 04/12/2026. COMPLETED — cấp chuẩn hóa danh mục, theo D-093 và Auto-Approval. Đầu vào: BA MVP đã nghiệm thu, 70 mã baseline tại commit `59fb8a99577f9103aa3728049ced1afc59353aa3`. Đối chiếu [BRD](../BRD.md), [DECISIONS](../DECISIONS.md), [SRS](../SRS.md), [ROADMAP](../ROADMAP.md). Không nghiệm thu đặc tả hoặc phần mềm.

## Kết quả

- Giữ 70 mã gốc; thêm FR-HT-06 theo D-018 (hồ sơ HT 11 trường) và FR-CP-03 theo D-041 (chuyển CP), yêu cầu có nghiệp vụ nguồn đã duyệt, không tạo chức năng mới.
- Ma trận 72 mã, 9 nhóm chủ trì SRS-02–10, tham chiếu quyết định nguồn; SRS-11 kiểm định tổng thể. Chi tiết và OPEN lưu trực tiếp [SRS-01](../SRS.md#srs-01--danh-mục-yêu-cầu-và-ma-trận-truy-vết).
- Kiểm tra dự kiến lưu: 72/72 mã duy nhất, đủ 70 mã cũ, 72/72 thuộc đúng một nhóm chủ trì, FR-TH-03 không tái sử dụng; D-018/D-041 và D-093 đã có quyết định. 5 nhóm OPEN chuyển đúng task; chưa tự duyệt chính sách. Không có blocker chuẩn hóa. Kiểm tra cấp văn bản, không phải kiểm thử phần mềm.

## Bàn giao

SRS-02 bắt đầu trong phạm vi D-093, không xin duyệt lại. Các nhóm đặc tả sau áp dụng danh mục và kiểm định task lớn, chỉ dừng phần phụ thuộc quyết định mới. Không thiết kế schema/API hoặc code.

## Cập nhật sau phê duyệt D-094–D-096

D-094/D-095/D-096 được duyệt ngày 04/12/2026. 72 mã và ma trận giữ nguyên danh mục, cập nhật truy vết nguồn quyết định; OPEN-SRS-01/02/03 đã resolved cấp đặc tả, OPEN-SRS-04/05 deferred có điều kiện sang thiết kế theo D-096. Kết quả chi tiết tại báo cáo SRS-11.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-125–D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Truy vết 65 mục A01–G08 vào 8 nhóm kiểm chứng bổ sung; không tăng số đếm đã nghiệm thu lịch sử.
- Kiểm chứng bổ sung: V145-01–08 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
