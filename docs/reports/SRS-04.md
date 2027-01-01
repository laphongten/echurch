# SRS-04 — Quản lý Tín Hữu

Ngày 04/12/2026. COMPLETED cấp đặc tả theo D-094. Bằng chứng dưới đây ghi nhận mốc ban đầu và mục cập nhật sau phê duyệt. Commit gốc `d903db9aee3558dfd801eb83e71121512b7cea68`. Nguồn [BA-02](../BRD.md#ba-02--tín-hữu), D-029–D-038/D-091/D-092, SRS-01/03.

Đã đặc tả [SRS-04](../SRS.md#srs-04--đặc-tả-quản-lý-tín-hữu-gia-đình-và-người-sinh-hoạt-tại-cơ-sở) 14/14 mã, 71 ca kiểm chứng dự kiến có mã riêng. Kiểm tra tài liệu dự kiến lưu: đủ 14 mục, 71/71 mã TC duy nhất. Đối chiếu trường bắt buộc/tùy chọn, ghi chú tự do ngưng sinh hoạt tùy chọn theo nguồn D-037, ba trạng thái, hồ sơ chung, quan hệ cơ sở độc lập, nhập Excel/xem trước/chống trùng, mã và lịch sử; gia đình người đại diện là TH cùng HT, không hồ sơ người chưa tin Chúa, quyền và không nhân bản.

OPEN-SRS-02: số liên kết gia đình hiện hành tối đa, cách thay đại diện khi qua đời/chuyển tư cách/chuyển đi và trường hợp không còn TH phù hợp, nhập/hợp nhất xung đột. Không tự chốt nghiệp vụ mới; FR-TH-12/15 còn phần phụ thuộc. Tập trung trình quyết định cùng nhóm OPEN của SRS sau khi hoàn thiện phần độc lập; SRS-05–10 chỉ tiếp tục nội dung không phụ thuộc các quy tắc chưa chốt. SRS-11 không nghiệm thu SRS khi điểm bắt buộc chưa giải quyết. Không chạy kiểm thử phần mềm.

## Cập nhật sau phê duyệt D-094–D-096

D-094 đã phê duyệt và cập nhật FR-TH-12/15: mỗi TH tối đa một liên kết gia đình hiện hành, tùy chọn; đại diện qua đời/mất tư cách thì ghi sự kiện, kết thúc hiệu lực đại diện, cảnh báo chờ chọn mới, không tự chọn; giữ gia đình khi còn thành viên chính thức và kết thúc hiện hành khi không còn thành viên chính thức, giữ lịch sử. Ngưng/chuyển đi còn tư cách không tự mất liên kết; Excel không tự tạo/gộp; hợp nhất chỉ sau xác nhận xung đột, không cộng số người chưa tin Chúa. 14/14 mã, thêm 7 ca dự kiến (78 ca duy nhất); kiểm tra truy vết và đối chiếu nguồn tại snapshot `8abaa1bb1e53028f54cc7edf28454c59ef3a8495` đạt. OPEN-SRS-02 resolved; COMPLETED cấp đặc tả. Không chạy test phần mềm.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-127/D-128/D-131 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Hộ, danh bạ active, hồ sơ phụ, 3 hoàn cảnh, danh mục, event participants, quy tắc chủ hộ/góa bụa và OPEN hôn phối.
- Kiểm chứng bổ sung: V145-02/03 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
