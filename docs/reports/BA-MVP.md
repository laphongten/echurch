# Business Analysis MVP — Kiểm định tổng thể và bàn giao Requirements Specification

Ngày: 04/12/2026. Kết quả kiểm định cấp BA: PASS trong phạm vi rà soát; 8/8 BA MVP COMPLETED, nghiệm thu giai đoạn theo D-093 (bao gồm D-091/D-092). Requirements Specification IN_PROGRESS, kế hoạch SRS-01–11 đã được chủ dự án phê duyệt.

## 1. Phạm vi và căn cứ

Chủ dự án giao nghiệm thu BA-10, lưu D-090, cập nhật COMPLETED và kiểm định tổng thể Business Analysis MVP để chuẩn bị Requirements Specification — SRS. Áp dụng [AGENTS.md](../../AGENTS.md) mục 2–9, [WORKFLOW](../../WORKFLOW.md), [BRD](../BRD.md), [DECISIONS](../DECISIONS.md), [SRS](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [ROADMAP](../ROADMAP.md). Không nghiệm thu phần mềm, thiết kế, SRS hoặc toàn bộ lộ trình phát triển; không thay đổi nghiệp vụ, quyền, code, database, hạ tầng hoặc production.

## 2. Nghiệm thu và nguồn bàn giao

| Task | Quyết định nghiệm thu | Bàn giao chính |
|---|---|---|
| [BA-01](BA-01.md) | D-028 | Tenant HT, đăng ký/khởi tạo, hồ sơ HT, Mục vụ, HN/DN và cơ cấu linh hoạt |
| [BA-02](BA-02.md) | D-039 | Hồ sơ, ba trạng thái, quan hệ, người ngoài, nhập Excel, chống trùng, lịch sử |
| [BA-03](BA-03.md) | D-047 | Hồ sơ CP chỉ tên, chuyển thủ công, Ngoài CP, điều hành, ngừng/xóa |
| [BA-04](BA-04.md) | D-056 | BN/Ban con, cấu hình tuổi, ngoại lệ Phụ Nữ, Tiễn–Đón, quản trị |
| [BA-06](BA-06.md) | D-063 | Mục vụ/BCS/BTS/BDH/nhân sự cơ sở, nhiệm kỳ, kiêm nhiệm, chuyển giao |
| [BA-07](BA-07.md) | D-072 | Sổ/quỹ, thu chi, danh mục, chứng từ, khóa/mở, kết chuyển, quyết toán, báo cáo |
| [BA-09](BA-09.md) | D-081 | Tài khoản, quyền thao tác/phạm vi/trường, tenant, 2FA, lịch sử và thu hồi |
| [BA-10](BA-10.md) | D-090 | Thống kê từ nguồn, chống đếm trùng, báo cáo tổng quan và quyền xem/xuất |

8/8 quyết định nghiệm thu APPROVED, 8/8 trạng thái ROADMAP COMPLETED và báo cáo tương ứng xác nhận nghiệm thu. Các báo cáo lịch sử giữ nguyên kết quả tại từng mốc, trừ BA-10 cập nhật mục nghiệm thu D-090. D-034 thay đổi phạm vi HN/DN sau BA-01, D-037 thay thế nghiệp vụ trạng thái trước đó, D-062 đính chính CP/BN; dùng hiệu lực mới nhất, không khôi phục quy tắc đã thay thế. BA-05 NOT_STARTED, BA-08 PARTIAL, báo cáo nâng cao và Thăm viếng/Chăm sóc riêng sau MVP.

## 3. Kiểm định và đồng bộ

- Commit gốc: `477316f82ca3504d456bcdee5f4a0917425df3ab`. Đóng BA-10 theo D-090, 7 file cập nhật; xác minh lại blob SHA khớp kết quả ghi tại `3b4186deba85421a1216e98bb7ad2db3bb883e37`. Một lượt đọc lại ngay sau ghi chạm giới hạn số công cụ, đã khắc phục bằng lần đọc độc lập; không mất dữ liệu hoặc ghi lặp.
- Rà soát phát hiện tham chiếu BA đã nghiệm thu vẫn ghi chờ BA và nhãn baseline cũ; đồng bộ 49 lần thay thế cụm văn bản (BRD 8, SRS 22, ARCHITECTURE 19), không thay mã yêu cầu/decisions hoặc thêm nghiệp vụ. Làm rõ không có duyệt từng giao dịch, quyền đã chốt theo BA-09, đặc tả và kiểm chứng vẫn thuộc SRS/ARCHITECTURE; D-086 không xác lập chỉ số mới tin Chúa riêng HN/DN. Hai cụm “chờ SRS/ARCHITECTURE, quyền BA-09” chỉ dẫn phần kỹ thuật chờ thiết kế, không phải BA-09 chưa nghiệm thu.
- Tái kiểm snapshot `7b425428c3c78f263a576564be762fbfa4f2c4a6`: 90 quyết định D-001–D-090 liên tục, duy nhất; 68 mã FR/NFR duy nhất, FR-TH-03 ngừng hiệu lực không tái sử dụng; 371/371 liên kết Markdown nội bộ tới 15 file nguồn/báo cáo BA đã đọc có đích/anchor khớp theo quy tắc slug kiểm tra; 3 tham chiếu tới SETUP-01.md được kiểm tra tồn tại riêng (374 tham chiếu tổng cộng). Không tuyên bố kiểm mọi liên kết trong repository. 8/8 chuỗi nghiệm thu và báo cáo khớp. AGENTS.md giữ nguyên SHA. SRS NOT_STARTED, BA-05/08 giữ trạng thái, không tạo file phiên bản.
- 12/12 nhóm đối chiếu quy tắc liên phân hệ ở mức văn bản/truy vết: (1) D-022/D-034 cơ sở/tenant; (2) D-037 ba trạng thái; (3) D-035 hai nguồn, nhiều cơ sở; (4) D-040/D-041/D-045 CP; (5) D-049/D-050 tuổi/Tiễn–Đón; (6) D-062 cơ cấu CP/BN linh hoạt; (7) D-057/D-058 BTS thuộc BCS; (8) D-064/D-071 tài chính độc lập; (9) D-067/D-068 ghi trực tiếp/khóa/kết chuyển; (10) D-078 giới hạn Quản nhiệm; (11) D-074/D-079/D-080 quyền và bảo mật; (12) D-082–D-089 báo cáo/xuất. 11 nhóm đạt ngay kiểm tra cụm từ; nhóm CP ban đầu không khớp chuỗi “không tự phân Chi Phái theo địa chỉ”, kiểm tra lại văn bản thực tế “không tự phân Tín Hữu theo địa chỉ” và các quyết định D-040/041/045 cho kết quả đạt, không cần sửa nghiệp vụ.
- Đây là rà soát nguồn, đối chiếu văn bản và truy vết, không phải kiểm thử phần mềm. Các báo cáo BA trước giữ bằng chứng mô hình giả lập/kiểm tra ở phạm vi tương ứng; không cộng số ca kiểm thử giữa các báo cáo thành một chỉ số nghiệm thu phần mềm. Chưa kiểm chứng tích hợp DB/API, quyền server, tính nhất quán giao dịch thực tế, Tiễn–Đón, CI, giao diện, hiệu năng hoặc production.

## 4. Bàn giao Requirements Specification

Đề xuất trình tự đặc tả theo phụ thuộc ROADMAP, chưa phê duyệt task ID/lịch phát triển mới:
1. Chuẩn hóa danh mục yêu cầu và ma trận truy vết BRD/DECISIONS → SRS; mỗi yêu cầu có mã duy nhất, tác nhân, tiền/hậu điều kiện, dữ liệu, luồng chính/ngoại lệ, quyền, tiêu chí nghiệm thu; giữ mã cũ, không tái sử dụng FR-TH-03.
2. Nền tảng HT, đăng ký/khởi tạo, quản trị và quyền/tenant; Mục vụ, thông tin HT, cơ sở, nhân sự điều hành cần thiết. Đặc tả rõ các yêu cầu quản lý thông tin HT và thao tác CP thành lập/phân bổ/chuyển/ngừng/xóa đã có nghiệp vụ nhưng cần kiểm tra độ bao phủ mã yêu cầu chi tiết; baseline 70 mã sau D-091, giữ nguyên sau D-092 (68 trước bổ sung) không mặc nhiên đầy đủ.
3. Hồ sơ Tín Hữu, gia đình D-091/D-092 (Người đại diện gia đình là Tín Hữu chính thức, không phải chủ hộ pháp lý), người ngoài, quan hệ, nhập Excel, chống trùng và lịch sử; Chi Phái, Ban Ngành/Ban con, tuổi/Tiễn–Đón; điều hành và chuyển giao. Kiểm tra tác động giữa trạng thái, quan hệ và chức vụ; quyền thao tác và nhóm trường.
4. Tài chính theo quỹ, giao dịch, kỳ khóa/mở, quyết toán và báo cáo; thống kê theo thời điểm/kỳ, không cộng người/quỹ sai, xuất Excel/PDF/in theo đúng phạm vi, kiểm tra quyền xem/xuất riêng.
5. Yêu cầu phi chức năng và tiêu chí kiểm thử: cách ly tenant, bảo mật/2FA, thu hồi quyền, nhật ký và file, tính toàn vẹn và nhất quán, sao lưu/khôi phục, hiệu năng và khả dụng. Những thông số, thời hạn lưu nhật ký, chính sách dữ liệu cần quyết định trước production; không đặt giá trị chưa được duyệt.
6. Kiểm định tập trung SRS theo AGENTS.md, đối chiếu toàn bộ phạm vi đã duyệt, lập báo cáo nghiệm thu; bàn giao thiết kế và UX/UI theo ROADMAP. Chỉ lập trình chức năng khi đặc tả và thiết kế tương ứng đủ điều kiện. Chưa duyệt schema/API, công nghệ mới, thời gian hay chi phí phát triển.

## 5. Kết luận

8/8 task nghiệp vụ MVP đã nghiệm thu riêng; kiểm định tổng thể đạt trong phạm vi nguồn và quy tắc đã kiểm tra, không phát hiện blocker nghiệp vụ ngăn chuyển sang SRS. Các khoảng trống đặc tả/thiết kế và chính sách nêu trên vẫn OPEN đúng giai đoạn. Đề nghị chủ dự án nghiệm thu mốc BA MVP và giao thực hiện Requirements Specification — SRS. Kết luận tại lần kiểm định trước D-091; chưa có quyết định nghiệm thu cả giai đoạn, không tự mở SRS hoặc coi ROADMAP hoàn chỉnh đã được duyệt.

## 6. Kiểm định bổ sung D-091 — 04/12/2026

Căn cứ chủ dự án phê duyệt và giao cập nhật nguồn. Phạm vi: BA-02 bổ sung gia đình, BA-01/03/04 tra cứu theo đơn vị, BA-09 quyền, BA-10 thống kê HT/BN; giữ các nghiệm thu và nghiệp vụ khác. Nguồn [BRD gia đình](../BRD.md#quản-lý-gia-đình-d-091), [thống kê](../BRD.md#thống-kê-gia-đình-d-091), D-091, FR-TH-15/FR-STAT-09; không mở SRS, thiết kế hoặc lập trình.

Kiểm tra trước lưu trên nguồn gốc `7b970cf0acfdfd7d9ef685879a2e67696391c3a5`: 11/11 kiểm tra phạm vi đạt (D-091 duy nhất và 91 mã quyết định; Hai mã baseline mới, không trùng, giữ mã cũ; BRD hai nhóm nghiệp vụ và liên kết hồ sơ; Quyền và tenant; Không hồ sơ người chưa tin Chúa, giữ tư cách; 8 BA giữ COMPLETED, BA MVP chưa nghiệm thu; Không thay đổi AGENTS, không file mới; Giả lập HT khử trùng, có thiếu số, chưa khai báo; Giả lập cùng Ban nhiều người; Giả lập nhiều Ban và Phụ Nữ; Giả lập không có mẫu số). Dữ liệu giả lập chỉ kiểm tra logic đếm, không thay kiểm thử ứng dụng. 91 quyết định, thêm hai FR baseline; giữ mã cũ và 8/8 BA COMPLETED. Thông tin chưa biết không suy thành 0, không nhân bản hồ sơ/đếm người chưa tin Chúa vào TH, không mở quyền. Bàn giao SRS chi tiết điều kiện người đại diện gia đình/hiệu lực, nhiều quan hệ, nhập/hợp nhất, quyền, trường, bộ lọc, lịch sử và kiểm chứng; không chốt nghiệp vụ mới chưa duyệt.

Kết luận kiểm định bổ sung cấp tài liệu: đạt phạm vi kiểm tra nêu trên; mốc BA MVP vẫn AWAITING_APPROVAL, chưa nghiệm thu giai đoạn. Không kiểm thử phần mềm, migration, CI hay production.

## 7. Kiểm định đồng bộ D-091 và đính chính D-092 — 04/12/2026

Nguồn gốc `3c564cd6fe3ef48363fd099e2b71e3225e3f5158`. Chủ dự án duyệt Người đại diện gia đình là Tín Hữu chính thức cùng Hội Thánh và thành viên liên kết, không phải chủ hộ thực tế/pháp lý; quan hệ tính theo người đại diện, không tạo hồ sơ người chưa tin Chúa. Giữ mã gia đình khi đổi đại diện, thống kê HT/BN theo mã gia đình và quan hệ thành viên, không đổi quyền. [BRD gia đình](../BRD.md#quản-lý-gia-đình-d-091), [thống kê](../BRD.md#thống-kê-gia-đình-d-091). Đồng bộ trực tiếp 13 file hiện có; xử lý thiếu đồng bộ ở BRD, SRS (FR-STAT-01–09; tham chiếu FR-TH-15/FR-STAT-09), ARCHITECTURE, ROADMAP và đầu BA-MVP. Giữ lịch sử D-091 và các số kiểm định snapshot cũ.

Kiểm tra trước lưu: 12/12 đối chiếu và logic giả lập đạt (92 quyết định liên tục duy nhất; 70 FR/NFR giữ nguyên; D-091 lịch sử giữ nội dung, D-092 thay thuật ngữ; BRD người đại diện là Tín Hữu cùng HT; SRS từ chối người không đủ điều kiện; Thống kê không đổi khi thay đại diện; Quyền và lịch sử; MVP, baseline, tiêu chí roadmap và báo cáo cập nhật; 8 BA completed, giai đoạn chưa nghiệm thu; Không thay AGENTS, BA-06/07 và SETUP; Giả lập vợ đại diện hợp lệ, chồng không có hồ sơ, sai tenant và chưa liên kết bị từ chối; Giả lập đổi đại diện giữ 1 gia đình/1 người chưa tin Chúa, từng Ban không đếm trùng). 92 quyết định, 70 FR/NFR, 8/8 BA COMPLETED. Không mở SRS, mốc BA MVP vẫn AWAITING_APPROVAL. Kiểm tra logic không thay kiểm thử ứng dụng. Các chi tiết nhiều quan hệ gia đình, hiệu lực/chuyển đại diện khi qua đời hoặc chuyển đi, nhập/hợp nhất, ma trận quyền và thiết kế vẫn bàn giao SRS; quyết định nghiệp vụ chưa chốt không tự suy diễn.

Kiểm tra liên kết nội bộ trước lưu: 437/437 hợp lệ trong 17 tài liệu nguồn/báo cáo đã đọc.

## 8. Nghiệm thu giai đoạn BA MVP — D-093

Chủ dự án phê duyệt nghiệm thu toàn bộ BA MVP, kế hoạch SRS và giao thực hiện liên tục toàn bộ các tác vụ đặc tả trong nghiệp vụ đã duyệt theo Auto-Approval ngày 04/12/2026. D-091 và D-092 đã được dùng cho gia đình, nên ghi mã kế tiếp D-093, không ghi đè quyết định. BA MVP COMPLETED; SRS IN_PROGRESS, xem [ROADMAP](../ROADMAP.md#kế-hoạch-srs-đã-duyệt-d-093), [SRS](../SRS.md). Giữ mọi bằng chứng cũ, các điểm OPEN cần quyết định ở SRS, BA-05/08 sau MVP. Không nghiệm thu SRS, thiết kế hoặc phần mềm.

## Bổ sung truy vết nghiệp vụ Site v145 — 01/01/2027
**Phạm vi: tài liệu, chưa triển khai/kiểm thử Django.** Báo cáo và số liệu nghiệm thu phía trên là baseline lịch sử; phần quy tắc mâu thuẫn được thay theo D-125–D-132 tại [DECISIONS](../DECISIONS.md), [BRD](../BRD.md), [SRS](../SRS.md) và [ARCHITECTURE](../ARCHITECTURE.md).

- Thay đổi: Nghiệm thu BA MVP lịch sử giữ nguyên; BRD/SRS cập nhật chuẩn v145, không tuyên bố nghiệm thu mới hoặc triển khai code.
- Kiểm chứng bổ sung: V145-01–08 tại [SRS](../SRS.md#đặc-tả-bổ-sung-site-v145--d-125d-132-01012027); chưa chạy, không ghi PASS; cần kiểm nguồn/model/service/UI, quyền và regression trước triển khai.
- Không thay trạng thái nghiệm thu baseline, không tự mở lại task hoặc cấp quyền deploy.
