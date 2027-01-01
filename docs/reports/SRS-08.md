# SRS-08 — Tài chính

Căn cứ: BRD BA-07, D-064–071/D-078–080, SRS-01–07. Đặc tả tại [SRS.md](../SRS.md#srs-08--đặc-tả-tài-chính). Commit gốc 936bc72ceee4ac944aef778136872edbbc58c92d.

- 11/11 mã FR-FIN; 87 ca kiểm chứng dự kiến, mã duy nhất. Kiểm tra truy vết mã, phạm vi, quyền Quản nhiệm, quỹ độc lập, công thức tồn, hủy/sửa/khóa, chuyển đồng thời, quyết toán và báo cáo.
- Làm rõ luồng đối chiếu/mở kỳ chịu ảnh hưởng trước khi làm đổi kỳ khóa theo D-067; không tự mở kỳ hoặc thêm duyệt giao dịch. Tồn đầu, khởi tạo, biến động có hiệu lực tách đúng D-070.
- Bàn giao thông số kỹ thuật file/lưu giữ/nhất quán/hiệu năng SRS-10 và ARCHITECTURE, không đặt giá trị chưa phê duyệt. Không phát sinh quyết định nghiệp vụ mới.
- Kết quả: COMPLETED phần đã duyệt, kiểm định tài liệu; chưa chạy ca kiểm thử phần mềm. Chuyển SRS-09 theo D-093.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-130 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Đa quỹ HN/DN, chuyển nội bộ, gộp, xóa, kỳ và Excel, giữ quỹ cũ không mất sổ.
- Kiểm chứng bổ sung: V145-07 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
