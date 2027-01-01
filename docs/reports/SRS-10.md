# SRS-10 — Yêu cầu phi chức năng

Căn cứ D-074–080/D-089, AGENTS và ARCHITECTURE; [SRS.md](../SRS.md#srs-10--yêu-cầu-phi-chức-năng). Commit gốc eaecba62f6cc9b8d1ef881da9915274ceb4889f6.

- 2/2 NFR-ISO/SEC hiện hành có đặc tả, 28 ca kiểm chứng dự kiến duy nhất. Đã kiểm tra truy vết cách ly, quyền server, giới hạn Quản nhiệm, 2FA, phiên, tệp, log, bảo toàn nghiệp vụ, backup/khôi phục.
- OPEN-SRS-01/04/05: xác minh đặc biệt, ngưỡng bảo mật/phiên/liên kết, chính sách lưu giữ và giới hạn file, mục tiêu hiệu năng/khả dụng/RPO/RTO. Bảng đề xuất không phải phê duyệt hay cấu hình; thiếu căn cứ quy mô để xác lập SLA. Không chốt công nghệ/chi phí/chính sách pháp lý.
- Kết quả tại mốc ban đầu: AWAITING_APPROVAL, chỉ rà soát độc lập ở SRS-11; đã xử lý ở mục cập nhật dưới đây. TC chưa chạy trên ứng dụng.

## Cập nhật sau phê duyệt D-094–D-096

D-095/D-096 đã phê duyệt nguyên tắc và mốc bàn giao; 2/2 NFR, 28 ca dự kiến giữ nguyên. OPEN-SRS-04/05 DEFERRED sang ARCHITECTURE theo D-096, phải chốt thông số/chính sách và tiêu chí đo kiểm trước triển khai tương ứng, đầy đủ trước production. Không duyệt các giá trị dự thảo, SLA, chi phí/công nghệ, không thay đổi hạ tầng. OPEN-SRS-01 resolved nguyên tắc xác minh D-095; hình thức chứng cứ/tiêu chí phát hiện cụ thể bàn giao thiết kế. COMPLETED cấp đặc tả theo điều kiện được duyệt; chưa kiểm thử phần mềm.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-129–D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Quyền/tenant/audit/file private, quota hiện hành không tự đổi; bảo vệ dữ liệu nhập batch, transaction/backup.
- Kiểm chứng bổ sung: V145-08 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
