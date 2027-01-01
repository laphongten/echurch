# SRS-09 — Thống kê và báo cáo

Căn cứ BA-10, D-082–089/D-091/D-092. [SRS.md](../SRS.md#srs-09--đặc-tả-thống-kê-và-báo-cáo). Commit gốc 71f5e4a3116ca819ae0e83427b72e93d907879b6.

- 9/9 FR-STAT, 78 ca kiểm chứng dự kiến duy nhất; truy vết theo nguồn, phạm vi, hiệu lực, khử trùng, đối chiếu, quyền và xuất.
- Đã đặc tả 6 chỉ tiêu gia đình HT/BN, danh sách/số gia đình CP/Ngoài CP/HN/DN, báo thiếu riêng. Không tự quyết ngoại lệ gia đình OPEN-SRS-02; bổ sung kiểm chứng sau quyết định. Tỷ lệ lấy C/G theo D-091, không mẫu số thì không tính.
- Kiểm định tài liệu: phân biệt người/lượt, BCS/BTS, Ban con/Phụ Nữ, tư cách cơ sở, phạm vi tiền, quyền tổng hợp/chi tiết; không tạo thống kê giả. Không phát sinh quyết định nghiệp vụ mới.
- COMPLETED phần độc lập đã duyệt; SRS-04 còn chờ quyết định, SRS-11 kiểm tra bổ sung. Chưa chạy kiểm thử phần mềm. Chuyển SRS-10 theo D-093.

## Cập nhật sau phê duyệt D-094–D-096

D-094 đã phê duyệt và bổ sung FR-STAT-09: gia đình chờ đại diện vẫn tính duy nhất từ thành viên chính thức liên kết hợp lệ theo bộ lọc; gia đình kết thúc hiện hành không tính sau hiệu lực, tra lịch sử theo quyền. Thêm 3 ca dự kiến (81 ca tổng cộng). OPEN-SRS-02 resolved; COMPLETED cấp đặc tả. Giữ sáu chỉ tiêu, nguồn trực tiếp HT, không cộng dồn đơn vị.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-128/D-131/D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Mẫu số active/lịch sử, tân TH theo sự kiện, nhóm hôn nhân và Báp-têm theo giao diện, số liệu theo quyền.
- Kiểm chứng bổ sung: V145-01/02/05/06/07 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
