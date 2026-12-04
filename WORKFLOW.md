# ECHURCH.SPACE — Điều hướng và bàn giao công việc

Quy định làm việc, quyền hạn, kiểm soát chất lượng và Definition of Done áp dụng theo [AGENTS.md](AGENTS.md). WORKFLOW chỉ lưu điều hướng, phạm vi và checkpoint.

## 1. Điều hướng hiện tại

| Trường | Giá trị |
|---|---|
| Nhánh nguồn chính thức | `main` |
| Giai đoạn ROADMAP | Source Code Development |
| Active Task | DEV-02 — Hội Thánh, Tín Hữu, gia đình và quan hệ sinh hoạt |
| Roadmap Task | DEV-02 |
| Trạng thái Roadmap Task | IN_PROGRESS |
| Resume Task | DEV-02 — quan hệ CP/BN/Ban con/Phụ Nữ và HN/DN, hồ sơ bổ sung/tiếp nhận tư cách, quyền theo quan hệ; nối tác động trạng thái, xem trước tuổi, gia đình, private file và import/merge; xem DEV-02 |
| Phạm vi được giao | DEV-01–05 theo D-108; Auto-Approval, End-to-End Execution, development/test |
| Ngoài phạm vi | Nghiệp vụ mới, BA-05/08, TA-01/DEP-01, production, chi phí |
| Task kế tiếp dự kiến | DEV-03 — sau DEV-02 đạt DoD, tự tiếp tục theo D-108 |
| Mốc kiểm định | Theo [ROADMAP Development Planning](docs/ROADMAP.md#kế-hoạch-development-planning-và-implementation-mvp-d-107), [DP-01](docs/reports/DP-01.md) và AGENTS.md |

## 2. Phạm vi và căn cứ

- Chủ dự án 04/12/2026 phê duyệt nghiệm thu BA MVP, kế hoạch SRS-01–11, giao thực thi liên tục trong phạm vi đã duyệt theo Auto-Approval. Lưu D-093 vì D-091/D-092 đã dùng cho gia đình; không ghi đè.
- Đầu vào: [BRD](docs/BRD.md), [DECISIONS](docs/DECISIONS.md), [SRS](docs/SRS.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [ROADMAP](docs/ROADMAP.md), [báo cáo BA MVP](docs/reports/BA-MVP.md) và báo cáo BA liên quan. Giữ 8/8 BA COMPLETED, D-091/D-092 gia đình. 72 mã SRS đã nghiệm thu (70 mã baseline + FR-HT-06/FR-CP-03), FR-TH-03 ngừng hiệu lực.
- Áp dụng Auto-Approval theo AGENTS.md mục 4.1/7/8/9. Không xin duyệt từng thao tác; chỉ trình quyết định nghiệp vụ/chính sách mới hoặc nghiệm thu bắt buộc; phần bị chặn ghi OPEN, thực hiện phần độc lập đủ điều kiện, không bỏ qua phụ thuộc. Thiết kế MVP theo D-097 đã được giao; không lập trình hay thay đổi dữ liệu/hạ tầng. Lựa chọn kiến trúc trọng yếu và chính sách/thông số D-095/D-096 phải được duyệt.

## 3. Checkpoint — 04/12/2026 (theo trình tự lịch sử; mục cuối là hiện hành)

- BA MVP COMPLETED theo D-093; bằng chứng nghiệm thu từng BA, kiểm định bổ sung D-091/D-092 và bàn giao tại [BA-MVP](docs/reports/BA-MVP.md). Không tái mở BA đã nghiệm thu.
- Nguồn gốc khi mở SRS: `c89ad26dd7f38670e402a5a783226ca962eaf916`. Bắt đầu SRS-01, chưa hoàn thành đặc tả.
- Điểm cần rà soát: mã yêu cầu hồ sơ HT và thao tác CP, độ bao phủ 70 mã; gia đình (nhiều quan hệ, hiệu lực/thay đại diện khi qua đời/chuyển đi, nhập/hợp nhất xung đột), ma trận quyền, thông số bảo mật, lưu dữ liệu, hiệu năng/khôi phục. Chưa tự phê duyệt.
- Tiếp theo: chuẩn hóa truy vết, bổ sung yêu cầu có căn cứ rõ ràng, ghi OPEN; kiểm định và tiếp tục SRS-02 theo phạm vi được giao.
- SRS-01 COMPLETED: 72/72 mã duy nhất và phân nhóm chủ trì, giữ 70 baseline, bổ sung FR-HT-06/FR-CP-03, 5 nhóm OPEN, xem [báo cáo SRS-01](docs/reports/SRS-01.md). Tiếp tục SRS-02 theo D-093.
- SRS-02 COMPLETED phần đã duyệt: 9/9 mã, 32 ca kiểm chứng dự kiến; [báo cáo SRS-02](docs/reports/SRS-02.md). OPEN-SRS-01/04 tiếp nhận tại SRS-03/10; không chốt ngưỡng/phương thức kỹ thuật. SRS-03 tiếp tục.
- SRS-03 COMPLETED phần chức năng đã duyệt: 8/8 mã, ma trận quyền, 50 ca kiểm chứng dự kiến; [báo cáo SRS-03](docs/reports/SRS-03.md). OPEN-SRS-01/04 tiếp nhận SRS-10/11, không chốt thông số. SRS-04 tiếp tục.
- SRS-04 AWAITING_APPROVAL: 14 mã có đặc tả phần đã duyệt, 71 ca dự kiến; [báo cáo SRS-04](docs/reports/SRS-04.md). OPEN-SRS-02 về nhiều quan hệ gia đình, đại diện qua đời/chuyển đi/chuyển tư cách, nhập/hợp nhất xung đột chưa chốt. Tiếp tục SRS-05 phần độc lập, không tự hoàn tất SRS-04.
- SRS-05 COMPLETED: 3 mã, 21 ca dự kiến; [báo cáo SRS-05](docs/reports/SRS-05.md). SRS-06 tiếp tục phần độc lập, giữ SRS-04 OPEN.
- SRS-06 COMPLETED: 10 mã, 59 ca dự kiến; [báo cáo SRS-06](docs/reports/SRS-06.md). SRS-07 tiếp tục phần độc lập.
- SRS-07 COMPLETED: 6 mã, 41 ca dự kiến; [báo cáo SRS-07](docs/reports/SRS-07.md). SRS-08 tiếp tục phần độc lập.
- SRS-08 COMPLETED: 11 mã, 87 ca dự kiến; [báo cáo SRS-08](docs/reports/SRS-08.md). SRS-09 tiếp tục.
- SRS-09 COMPLETED phần độc lập: 9 mã, 78 ca dự kiến; [báo cáo SRS-09](docs/reports/SRS-09.md). SRS-10 tiếp tục.
- SRS-10 AWAITING_APPROVAL: 2 mã NFR, 28 ca dự kiến; [báo cáo SRS-10](docs/reports/SRS-10.md). SRS-11 kiểm định độc lập, không bỏ OPEN.
- SRS-11 AWAITING_APPROVAL: kiểm định độc lập hoàn thành, 72/72 mã có đặc tả, 467 TC dự kiến duy nhất, không thiếu mã hoặc link trong phạm vi rà soát. 8/11 task COMPLETED, SRS-04/10/11 chờ quyết định, [báo cáo SRS-11](docs/reports/SRS-11.md). OPEN-SRS-02 gia đình; OPEN-SRS-01/04/05 xác minh/chính sách/thông số và mốc quyết định; OPEN-SRS-03 ma trận đã làm rõ phần duyệt. Không tự mở ARCHITECTURE, chưa nghiệm thu SRS.
- Chủ dự án ngày 04/12/2026 phê duyệt toàn bộ D-094/D-095/D-096, giao đồng bộ nguồn, hoàn thiện SRS-04/10, tái kiểm SRS-11 và lập báo cáo nghiệm thu; áp dụng Auto-Approval. D-094 gia đình và D-095 xác minh đã đặc tả; D-096 phê duyệt bàn giao thông số/chính sách thiết kế, không duyệt giá trị cụ thể. SRS-04/10 COMPLETED; 10/11 task SRS COMPLETED. SRS-11/giai đoạn SRS AWAITING_APPROVAL, [báo cáo SRS-11](docs/reports/SRS-11.md); tái kiểm snapshot `8abaa1bb1e53028f54cc7edf28454c59ef3a8495`: 72/72 mã đặc tả/truy vết, 479 TC dự kiến duy nhất, 96 quyết định liên tục, 316 liên kết nội bộ, 7/7 đối chiếu bổ sung đạt. Không chạy phần mềm. OPEN-SRS-01/02/03 resolved cấp đặc tả, OPEN-SRS-04/05 deferred có điều kiện D-096. Chờ nghiệm thu riêng D-097 dự kiến và giao kế hoạch/phạm vi Architecture & System Design. Không tự mở thiết kế, code, hạ tầng hoặc production.

- D-097 APPROVED ngày 04/12/2026: SRS-11 và giai đoạn SRS COMPLETED, 11/11 task, 72 mã, 479 TC dự kiến, không chạy test phần mềm. Chủ dự án giao thiết kế MVP, xem [SRS-11](docs/reports/SRS-11.md). Các ghi nhận trước đó là lịch sử.
- D-098–D-104 APPROVED: hoàn thành thiết kế vật lý, luồng, quyền, tài chính, giao tiếp và baseline NFR. D-105 APPROVED theo yêu cầu chủ dự án: bỏ E-ASD-01/E-ASD-02 khỏi điều kiện chặn thiết kế/phát triển, không yêu cầu cung cấp thêm các thông tin khảo sát đã bỏ. Giữ bảo mật, mục tiêu và kiểm chứng vận hành đúng mốc. Tái kiểm cấp tài liệu 72/72 FR/NFR, 479 TC dự kiến; ASD-01 AWAITING_APPROVAL, trình nghiệm thu D-106. [ARCHITECTURE](docs/ARCHITECTURE.md), [ASD-01](docs/reports/ASD-01.md). Chưa chạy phần mềm/tải/restore, chưa mở UX/UI/code hoặc production; không đổi VPS/chi phí.

- D-106 APPROVED ngày 04/12/2026: ASD-01 COMPLETED; UX-01 được giao. Đã lập bố cục desktop/mobile, 10 nhóm màn hình tái sử dụng, luồng, wireframe chính, trạng thái và ma trận 72 mã tại [UX-01](docs/reports/UX-01.md); AWAITING_APPROVAL trình D-107. Không thêm nghiệp vụ, không code hoặc chạy test phần mềm, không hỏi lại khảo sát đã bỏ.

- UX-01 bổ sung theo yêu cầu chủ dự án: trang Thiết lập Hội Thánh U11 với bốn mục Hội Thánh, Ban Ngành (tuổi, Ban con, Tiễn–Đón, Điều hành và nhiệm kỳ), Tài Chính, Phân quyền; Phụ Nữ là Ban Ngành độc lập dùng chung thiết lập, không mục riêng; dùng liên kết màn hình nguồn. Kiểm tra FR-BN-04/05/06, FR-TH-06 và các yêu cầu liên quan; 11 nhóm giao diện, truy vết 72/72, không đổi SRS/kiến trúc/quyết định. Xem [UX-01](docs/reports/UX-01.md). Giữ AWAITING_APPROVAL D-107, chưa code.

- D-107 APPROVED ngày 04/12/2026: UX-01 COMPLETED, chốt U11 bốn mục Thiết lập; Development Planning được giao. DP-01 đã lập 5 nhóm DEV-01–05, thứ tự phụ thuộc, DoD, kiểm định và ma trận 72/72, 479 TC dự kiến, từ hiện trạng Django/PostgreSQL/CI; AWAITING_APPROVAL D-108. Không code, không chạy CI/test phần mềm, không đổi VPS/chi phí. [DP-01](docs/reports/DP-01.md). DEV-01–05, TA-01, DEP-01 NOT_STARTED.

- D-108 APPROVED: DP-01 COMPLETED, chính thức giao code DEV-01–05. DEV-01 IN_PROGRESS. CI baseline commit 6170b81 đã success (run 47275235552); chưa có kiểm thử chức năng mới. Không deploy.

- DEV-01 checkpoint: 7 commit code trên dev/dev-01 đã merge PR #1 vào main tại 7fc59f0 (tree trùng head đã kiểm thử dcd75f8); CI 47278508833 completed/success, 28 test PASS sau sửa fixture HTTPS CSRF, migration check/migrate/system check PASS. Có luồng đăng ký → verify email test → tạo HT/hai quỹ → login → 2FA → tổng quan và xem nhóm quyền. [DEV-01](docs/reports/DEV-01.md). DEV-01 vẫn IN_PROGRESS: còn review/khôi phục đặc biệt, mời/reset UI, quản trị grant đầy đủ, scope unit/fund/field, audit/session và kiểm định DoD; không coi 28 test là 90 TC hoặc 479 TC đã đạt. DEV-02–05 vẫn chưa bắt đầu theo phụ thuộc, quyền D-108 còn hiệu lực, không xin duyệt lại. Không deploy/VPS/chi phí/dữ liệu thật.

- D-109: áp dụng palette chủ dự án (#3E503C/#7F886A/#F3ECDB/#FF6F3D) vào UX-01 và CSS chung; các màn hình tiếp theo dùng biến màu thống nhất. Không mở lại UX-01, không đổi phạm vi hay trạng thái DEV-01–05. DEV-01 tiếp tục theo checkpoint hiện hành.

- D-110 APPROVED, thay D-109: theme #025245/#34C4AC/#FFFFFF, nền website trắng thuần. Áp dụng UX-01 và CSS chung cho tất cả màn hình. DEV-01 tiếp tục checkpoint hiện hành, không đổi phạm vi hoặc trạng thái.

- DEV-01 tiếp quản theo D-108, theme D-110: PR #4 merge tại 9a0f126; CI run 47284190080, head ca11464, 37 test PASS, system/migration check và migrate PASS. Đã thêm reset/change password, hồ sơ tự phục vụ/logout all, mời mới/tái sử dụng tài khoản cùng HT, cấp/thu hồi quyền HT, bảo vệ admin cuối, quản lý nhóm và preview một lần, platform review đăng ký ngoại lệ, 2FA tự chọn. Chưa đạt DoD: scope đơn vị/quỹ/trường, cơ cấu nền, grant edit/transfer/vô hiệu hóa/kích hoạt lại, recovery đặc biệt, evidence file/retention và audit đầy đủ, migration upgrade và đối chiếu TC còn thiếu. DEV-01 IN_PROGRESS; DEV-02–05 NOT_STARTED theo phụ thuộc. Không deploy hoặc thay đổi nghiệp vụ/chi phí. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #5 merge tại fb01c95, CI run 47287168667 head 5a81847, 41 test PASS và kiểm migration nâng cấp từ accounts 0001/tenancy 0008 + finance 0001 với fixture giữ dữ liệu PASS. Thêm cơ cấu trống Mục vụ/BCS/BTS khi khởi tạo, unit/fund/grant scope FK ghép, FORCE RLS, tuple action/scope/field và wrapper xác thực, sửa hạn quyền, vô hiệu hóa/kích hoạt lại bằng quyền mới, chuyển HT theo lời mời xác nhận trong transaction và thu hồi phiên/quyền HT cũ. Còn quản trị scoped grant và policy nghiệp vụ cụ thể, recovery đặc biệt/evidence, audit/expiry/retention, UI/kiểm chứng DoD; DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED. Không mở rộng MVP, không deploy/chi phí. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #6 merge d1746a0, CI run 47290413650 head ede4e99, 45 test PASS, migration mới/nâng cấp fixture PASS. Bổ sung nhóm quyền nghiệp vụ và cấp/sửa/thu hồi/mời theo scope HT/unit/fund và trường, preview đổi/ngừng nhóm, recovery platform chặn admin bị ảnh hưởng và phục hồi quyền quản trị tài khoản cho người nhận hiện có đã xác minh + TOTP, audit quyền riêng và expiry, retention inventory không xóa. Còn recovery người nhận chưa có tài khoản phù hợp, chứng cứ tệp private/hold, preview cấp/sửa/thu hồi/chuyển giao đầy đủ và thẩm quyền chi tiết, audit/retention thực thi, U01/U02/U09/DoD và kiểm concurrency; DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED. Không production/chi phí, D-108/D-110 giữ hiệu lực. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #7 merge b651f4a, CI run 47293157452 head a4d8f10, 47 test PASS, system/migration check, migrate và migration upgrade fixture PASS. Thêm preview một lần cho cấp/sửa hạn/thu hồi grant, lọc audit và before/after an toàn, mời người nhận recovery mới bằng email token một lần, tạo tài khoản không cấp quyền, bắt xác minh TOTP và quyết định recovery riêng trước grant quản trị; không phục hồi quyền nghiệp vụ. Còn private evidence file/hold/đóng case, preview lời mời/chuyển giao/vòng đời tài khoản, thẩm quyền chi tiết, retention thực thi, UI, concurrency và ma trận TC/DoD. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED; D-108/D-110 giữ hiệu lực, không xin duyệt lại. Không deploy, chi phí hoặc dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #8 merge b594aea, CI run 47294664924 head a88f143, 48 test PASS, migration mới/nâng cấp fixture PASS; preview một lần cho gửi lời mời, chuyển HT, vô hiệu hóa/kích hoạt lại tài khoản; lệnh access_maintenance kiểm kê mặc định chỉ đọc, ghi audit hết hạn và redaction token quá hạn 7 ngày có điều kiện cấu hình, không xóa hàng/lịch sử. Còn private evidence/hold/đóng case, thu hồi lời mời, thẩm quyền chi tiết, UI, concurrency và đối chiếu TC/DoD. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED. Không deploy, chi phí hoặc dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #9 merge 71672f9, CI run 47299516930 head ddb0113, 51 test PASS, migration và nâng cấp fixture PASS; lưu ảnh chứng cứ private theo quyền review riêng, kiểm tra nội dung PNG/JPEG, hold/đóng hồ sơ có audit, kiểm kê 90 ngày và tệp mồ côi 7 ngày, preview thu hồi lời mời. Không hỗ trợ PDF chứng cứ trong checkpoint này; không tự xóa chứng cứ/log, chưa cấu hình kho thật. Còn thẩm quyền quản trị chi tiết/chuyển giao quyền, U01/U02/U09, concurrency, ma trận TC/DoD và retention chưa kiểm chứng đủ. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED; không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #10 merge 1af7375, CI run 47319312063 head 635e530, 53 test PASS, migration/legacy fixture PASS; chuyển giao quyền HT/đơn vị có người nhận đã được cấp đúng nguồn quyền và đủ điều kiện, preview một lần, kiểm live authority/2FA và audit, giữ nguồn độc lập; kiểm thử concurrent revoke trên hai kết nối PostgreSQL bảo vệ admin cuối. Còn rà soát thẩm quyền chi tiết, U01/U02/U09, concurrency còn lại, ma trận TC/DoD, PDF/retention; bàn giao tài chính phụ thuộc DEV-04. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED. Không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #11 merge 1d79bbc, CI run 47320395785 head 4033246, 56 test PASS; concurrency đăng ký trùng, invite/preview một lần, thẩm quyền disable đối với quyền tương lai/lời mời, tìm case U02, lọc hiệu lực/phạm vi U09. Ma trận 90 TC lần đầu trong DEV-01: 36 PASS phần hiện hành, 54 NOT_RUN hoặc thiếu tích hợp; chưa đạt DoD. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED; không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #12 merge 129bb2a, CI run 47321471730 head ece3add, 58 test PASS; kiểm expiry invite/recovery/grant, admin vĩnh viễn cuối, nhóm ngừng giữ nguồn độc lập, thiếu địa chỉ và audit mật khẩu, U01 hiện/ẩn password và hướng dẫn hết hạn. 90 TC: 44 PASS phần hiện hành, 46 NOT_RUN. Còn rà soát log/credential, UI và DoD; TC nghiệp vụ phụ thuộc DEV-02–05, kiểm vận hành theo D-105 ở TA-01/DEP-01. DEV-01 IN_PROGRESS; DEV-02–05 NOT_STARTED. Không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #13 merge 391e523, CI 47322449550 head 86b2ad2, 59 test PASS; thêm audit actor verify/login/2FA/logout, sự kiện từ chối, lọc cookie/POST/META/locals trong diagnostics, hướng dẫn 2FA và profile. 90 TC vẫn 44 PASS/46 NOT_RUN, cập nhật bằng chứng phần hiện hành; còn D-100/D-101/D-104, kiểm log/diagnostics đầy đủ, UI và DoD. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED. Không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 tiếp quản 04/12/2026: PR #14 merge ca84798, CI 47323508699 head a8224ec, 63 test PASS; tự phát hiện verify lặp bất thường trên pending account, gắn review flag, kiểm source limit/chống spoof header, append-only audit. 90 TC vẫn 44 PASS/46 NOT_RUN; còn rà soát UI/retention/diagnostics, phân định tích hợp và DoD. DEV-01 IN_PROGRESS, DEV-02–05 NOT_STARTED; không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-01 hoàn thành kỹ thuật 04/12/2026: PR #15 merge f797b68, CI 47324937222 head 4debb3f, 64/64 test PASS; U09 phân trang/403, U01 last_login sau đủ yếu tố, U02 metadata totals, diagnostics và recovery append-only. Kiểm định 5 tiêu chí DoD nền tảng DP-01 đạt; DEV-01 COMPLETED, 44 TC PASS/46 NOT_RUN giữ kiểm chứng tích hợp, ảnh tài khoản nối dịch vụ tệp DEV-02, TA/DEP không mở. DEV-02 NOT_STARTED (đủ điều kiện khởi động theo D-108), DEV-03–05 NOT_STARTED. Không deploy/chi phí/dữ liệu thật. [DEV-01](docs/reports/DEV-01.md).

- DEV-02 khởi động 04/12/2026: PR #16 merge c8e0fc3, CI 47325993870 head 57f0e34, 65/65 test PASS, migration 0018 và legacy fixture PASS. Hồ sơ HT 9 trường văn bản/ngày, CP/HN/DN tạo quỹ đơn vị atomic, đổi tên giữ ID/quỹ, quyền org.view/create/update tách riêng, test hai tenant/rollback. DEV-02 IN_PROGRESS; còn private file chung/logo/ảnh/ảnh tài khoản, cấu hình BN, TH/gia đình/quan hệ, import/merge, kiểm tích hợp. Không tạo BN thiếu cấu hình, không ngừng/xóa đơn vị, không deploy/chi phí/dữ liệu thật. [DEV-02](docs/reports/DEV-02.md).

- DEV-02 tiếp quản 04/12/2026: PR #18 merge c4b8676, CI 47327002340 head 4ee0377, 65 test PASS; migration 0019 metadata hiện hành giữ snapshot đăng ký, đối chiếu trùng sau rename, unit-only navigation/filter/deny. DEV-02 IN_PROGRESS, DEV-01 COMPLETED, DEV-03–05 NOT_STARTED. Tiếp tục BN/tuổi, TH, gia đình, private file, import/merge; không deploy/chi phí. [DEV-02](docs/reports/DEV-02.md).

- DEV-02 tiếp quản 04/12/2026: PR #19 merge 2c494ad, CI 47328390066 head 28712d1, 66 test PASS; migration 0020, BN theo tuổi/không theo tuổi, quỹ riêng, Ban con một tầng, cấu hình tuổi current/draft và quyền HT/đơn vị. Còn nối hồ sơ TH/quan hệ, preview ảnh hưởng, gia đình, private file, import/merge. DEV-02 IN_PROGRESS; DEV-01 COMPLETED; DEV-03–05 NOT_STARTED. Không deploy/chi phí. [DEV-02](docs/reports/DEV-02.md).

- DEV-02 tiếp quản 04/12/2026: PR #20 merge 3c22d4e, CI 47329441460 head bce08ac, 67 test PASS; migration 0021 person/capacity/state/version/new believer/BN/subgroup membership; tiếp nhận chính thức preview nghi trùng, mã ổn định, phân Ban hiện hành hoặc cảnh báo, đọc trường theo quyền HT. DEV-02 IN_PROGRESS; còn cập nhật/trạng thái/tư cách, quan hệ và quyền đơn vị, gia đình/private file/import/merge; không deploy/chi phí. [DEV-02](docs/reports/DEV-02.md).

- DEV-02 tiếp quản 04/12/2026: PR #21 merge ab2457a, CI 47330815714 head 5a313e3, 68 test PASS; cập nhật 4 nhóm trường theo quyền, preview/confirm chống stale, 3 trạng thái và reallocate khi trở lại/sửa DOB, kết thúc mới tin Chúa theo xác nhận, lịch sử sequence và projection. DEV-02 IN_PROGRESS; còn quan hệ CP/BN/HN/DN, tư cách, tác động cơ sở/gia đình/chức vụ, preview kỳ tuổi, private file/import/merge; không deploy/chi phí. [DEV-02](docs/reports/DEV-02.md).
