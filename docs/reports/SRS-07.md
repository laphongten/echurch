# SRS-07 — Nhân sự điều hành

Ngày 04/12/2026. COMPLETED phần độc lập đã duyệt theo D-093. Commit gốc `08dcd28aebe6e48ba86c9accde662e0ba673aa69`. Nguồn [BA-06](../BRD.md#ba-06--điều-hành), D-057–D-062, D-019/D-027/D-046/D-052/D-077/D-079/D-087. Đặc tả [SRS-07](../SRS.md#srs-07--đặc-tả-nhân-sự-điều-hành) 6/6 mã, 41 ca kiểm chứng dự kiến. Kiểm tra dự kiến lưu đủ 6 mục chi tiết, 41/41 mã TC duy nhất. Đối chiếu BCS/BTS nguồn và tập con, chức danh cố định/trống, nhiệm kỳ dự kiến khác hiệu lực, kiêm nhiệm, cảnh báo không tự đổi quyền/chức vụ, nhân sự cơ sở, trách nhiệm/chuyển giao và tài chính độc lập. Không thêm nghiệp vụ hoặc kiểm thử ứng dụng. Cơ chế kỹ thuật bàn giao ARCHITECTURE. Tiếp tục SRS-08.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-129 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Term, BTS, phân công, Công Việc, họp, thư ký dropdown, PDF và bảo toàn lịch sử.
- Kiểm chứng bổ sung: V145-04 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
