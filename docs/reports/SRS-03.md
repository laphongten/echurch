# SRS-03 — Tài khoản, phân quyền và bảo mật

Ngày 04/12/2026. COMPLETED phần đặc tả chức năng đã duyệt theo D-093; các quyết định chính sách/thông số chưa chốt chuyển SRS-10/11, không coi đã nghiệm thu bảo mật. Commit gốc `1640656bf1206085541c3995383ba96abaa7729c`.

Nguồn [BRD BA-09](../BRD.md#ba-09--người-dùng-và-quyền-hạn), D-073–D-080/D-019/D-089/D-091/D-092, SRS-01/02. Đặc tả [SRS-03](../SRS.md#srs-03--đặc-tả-tài-khoản-phân-quyền-và-bảo-mật) gồm 8/8 FR-USR, ma trận hồ sơ và trường, tổ chức, tài chính, logic quyền theo phạm vi và hiệu lực; 50 mã ca kiểm chứng dự kiến. Kiểm tra dự kiến lưu: đủ 8 mục chi tiết, 50/50 mã TC duy nhất, 72 mã FR/NFR giữ nguyên. Đối chiếu không ghép chéo quyền/phạm vi; admin không toàn quyền, Quản nhiệm không ghi tài chính HT; quyền xem/xuất/trường riêng; gia đình không mở quyền người thân; bảo vệ quản trị cuối cùng, xử lý sự cố, thu hồi ngay, 2FA, nhật ký. Không chạy test phần mềm.

Bàn giao: OPEN-SRS-03 ma trận logic đã có, trường/luồng chi tiết theo SRS-04/08/09; OPEN-SRS-01/04 chứng cứ xác minh đặc biệt, ngưỡng bảo mật, thời hạn/lưu giữ, phương thức triển khai chuyển SRS-10/11/ARCHITECTURE. Không tự quyết giá trị chính sách hoặc cấp quyền. Tiếp tục SRS-04 theo phạm vi được giao.

## Cập nhật sau phê duyệt D-094–D-096

D-095 chốt khôi phục quản trị đặc biệt sau xác minh thẩm quyền và lưu căn cứ, lý do, kết quả; không cấp quyền khi chưa đủ căn cứ/tranh chấp. Thêm một ca dự kiến (51 ca tổng cộng). Ma trận logic và D-094 về gia đình đồng bộ; OPEN-SRS-03 resolved, các thông số/chính sách còn lại chuyển thiết kế theo D-096. COMPLETED cấp đặc tả, không coi đã kiểm thử bảo mật.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-129–D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Bổ sung kiểm thử quyền người thân, cuộc họp/PDF, task, quỹ và scope nguồn; không mở quyền mới mặc nhiên.
- Kiểm chứng bổ sung: V145-08 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
