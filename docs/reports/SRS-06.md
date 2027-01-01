# SRS-06 — Ban Ngành và Tiễn–Đón

Ngày 04/12/2026. COMPLETED phần đặc tả độc lập đã duyệt theo D-093; SRS-04 vẫn AWAITING_APPROVAL. Commit gốc `ade927cc8723e6857fee1291f4ae1f1d6f152dff`. Nguồn [BA-04](../BRD.md#ba-04--ban-ngành), D-048–D-055/D-060/D-062/D-069/D-076/D-077/D-085. Đã đặc tả [SRS-06](../SRS.md#srs-06--đặc-tả-ban-ngành-và-tiễnđón) 10/10 mã, 59 ca kiểm chứng dự kiến. Kiểm tra dự kiến lưu: đủ 10 mục, 59/59 mã TC duy nhất. Đối chiếu Ban linh hoạt, một tầng Ban con, tuổi bao phủ/không chồng lấn, Phụ Nữ bổ sung, ngoại lệ tạm, lịch chung và tuổi tại ngày giới hạn, dự kiến/thực tế/lỗi, không chuyển sớm/đếm trùng, người giữ chức vụ, quyền, quỹ và ngừng/xóa. Quy ước đặc tả tuổi nguyên/min-max gồm hai đầu phục vụ kiểm chứng biên; không đặt tuổi/ngày cụ thể. Cơ chế kỹ thuật lịch/thông báo/retry/hiệu lực thuộc ARCHITECTURE; không kiểm thử ứng dụng. Không xử lý OPEN-SRS-02. Tiếp tục SRS-07.

## Cập nhật sau phê duyệt D-094–D-096

D-094 đã giải quyết ngoại lệ gia đình; Tiễn–Đón không thay liên kết gia đình hoặc tư cách; thống kê lấy thành viên hợp lệ kể cả gia đình chờ đại diện. Giữ 10 mã và 59 ca dự kiến, COMPLETED cấp đặc tả.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-126/D-131 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Roster thực tế độc lập, mốc/term/role tập trung, đặc thù nhân sự trẻ và Báp-têm.
- Kiểm chứng bổ sung: V145-06 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
