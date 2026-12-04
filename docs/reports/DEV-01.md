# DEV-01 — Nền tảng, tài khoản, tenant và quyền

IN_PROGRESS theo D-108. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [UX-01](UX-01.md). Baseline main 6170b81, CI run 47275235552 success trước code. Container không có Django/PostgreSQL/Python 3.12 và không resolve github.com; dùng GitHub connector và PR CI sẵn có, không thêm dịch vụ hoặc VPS.

## Checkpoint đầu tiên

- Thêm primitives chuẩn hóa định danh, email, token digest, validation độ dài mật khẩu D-100/101; locale vi, timezone Asia/Ho_Chi_Minh.
- Thêm tenancy.Tenant, TenantAccount, constraint một HT active mỗi account, migration mới và RLS FORCE cho hai bảng, transaction-local scope fail closed khi thiếu context/role không an toàn. Scope chỉ là primitive DB nội bộ, chưa có service xác thực/cấp quyền; không dùng tenant ID từ client trực tiếp.
- Thêm test primitives và PostgreSQL RLS với role tạm non-owner/non-BYPASSRLS trong DB test, đọc raw/thiếu context, chéo tenant, reset, role nâng quyền. CI commit d850e56, run 47276021992: completed/success, các bước Django check, migration check, migrate, Run tests đều success. Không tuyên bố toàn bộ TC-ISO hoặc TC-SEC đạt; 90 TC baseline chủ trì vẫn NOT_RUN ở cấp đầy đủ, test phần nền không thay thế kịch bản SRS.
- Chưa có email verification, account migration/2FA/rate limit/session, registration/activation atomic, fund bootstrap, grant/action/field, audit hoặc UI. Không mở endpoint hoặc đăng ký dữ liệu thật. Tiếp tục DEV-01, không mở DEV-02 trước DoD.

## Tiếp tục nền tài khoản

- Thêm migration accounts.0002, giữ User và dữ liệu legacy; chuẩn hóa email unique, không tự xác minh/hợp nhất, dừng nếu email legacy lỗi/trùng; trạng thái riêng, session epoch, verified email snapshot. Chưa chạy migration trên VPS.
- Internal challenge issue/verify/reset: token digest, single-use, expiry 48h/30min, khóa account, thu hồi token cũ, bound email, reset tăng epoch; không cấp quyền hoặc tự kích hoạt HT qua verify. Thêm test dữ liệu giả. Chưa mở endpoint/delivery/rate limit/2FA/session enforcement; CI commit 4f1772e, run 47276438689: completed/success.
- Bổ sung deny ambient context. DEV-01 IN_PROGRESS. 90 TC baseline chưa được coi đạt toàn bộ; các test primitive không thay thế luồng đầu-cuối.

## Khởi tạo Hội Thánh và quỹ nền

- Bổ sung đăng ký global metadata, khóa đối chiếu tên/địa chỉ chuẩn hóa, pending/review/activated, account active tenant pointer, group/grant tenant scope, composite FK và FORCE RLS cho nhóm quyền/quỹ. Hai quỹ cố định tạo cùng transaction với HT, tài khoản và quyền quản trị tài khoản, không mặc nhiên cấp nghiệp vụ. Ngày quản lý quỹ chưa khai báo, chưa có ghi sổ. Đơn vị/TH/Mục vụ/BCS/BTS chưa có dữ liệu mẫu, các mô hình nghiệp vụ tiếp theo chưa triển khai. Service activation nội bộ, chỉ caller xác minh danh tính hợp lệ được dùng; chưa có endpoint hoặc review thủ công, audit, 2FA, rate limit, session, grant service hoàn chỉnh. Test activation/idempotency, duplicate/flag/unverified, rollback, composite FK. CI commit fc4c432, run 47276906778: completed/success. Không đánh dấu TC đầu-cuối đạt toàn bộ.

## Phiên, rate limit, TOTP

- Thêm AuthSession lưu digest/epoch/thời gian/thu hồi, login mật khẩu nội bộ, kiểm hạn idle/absolute theo loại quyền khi caller xác định admin, logout all, rate bucket khóa hàng theo tài khoản/nguồn và 5/15min + 30/15min, OTP 5/5min; request limit reset/invite có helper nhưng chưa nối endpoint. TOTP qua PyOTP 2.12.4 và Fernet cryptography 51.0.1 (gói pin trực tiếp, nguồn https://pypi.org/project/PyOTP/2.12.4/ và https://pypi.org/project/cryptography/51.0.1/); key ngoài DB/Git, không fallback, mã khôi phục một lần lưu digest, chống replay. Test fixture key sinh trong test, không secret thật. Chưa có xác thực request, enforcement quyền/2FA ở mọi route, audit, review/khôi phục đặc biệt, mời/cấp/thu hồi hoặc UI. CI commit 860853c, run 47277396792: completed/success; không tuyên bố đã đạt toàn bộ TC D-101.

## Kiểm soát phiên và quyền tại tenant

- Thêm platform grant và security event, tenant audit event RLS + trigger append-only, audit activation; resolved_session dựa trên active tenant pointer từ DB, kiểm membership/tenant/epoch/grant hiện hành/2FA, deny theo mặc định; hiện chỉ cho nhóm action quản trị tài khoản, chưa có unit/fund/field policy hoặc service cấp/thu hồi, không mở business endpoint. Ghi denied event không raw payload; chưa đủ nhật ký mọi action. Xoay token khi hoàn thành 2FA, sửa email làm mất xác minh và tăng epoch. Thêm test quyền admin thiếu 2FA, grant bị thu hồi, không mặc nhiên quyền tài chính, audit append-only. CI commit 7e49ff8, run 47277854825: completed/success; DEV-01 IN_PROGRESS.

## Luồng web phát triển đầu tiên

- Thêm đăng ký, xác minh email POST/CSRF (token URL fragment không gửi GET), kích hoạt cùng transaction với verify; login cookie HttpOnly/Secure/SameSite, 2FA thiết lập/OTP/recovery, overview và Phân quyền chỉ xem nhóm; không expose Django admin cũ. Giao diện tiếng Việt responsive tối thiểu. SMTP cấu hình môi trường, không phát sinh dịch vụ; test dùng locmem. Proxy header chỉ bật bằng cấu hình sau xác minh proxy. Test HTTP đầu-cuối với role runtime, CSRF, deny trước 2FA và cookie rotation. Chưa có review/recovery đặc biệt, invite/reset UI, quản trị quyền đầy đủ, field/unit/fund scope và các TC xuyên module; chưa đủ DoD DEV-01. CI commit này cần xác minh.

## Tái kiểm luồng web

- CI 5b6ecf7, run 47278266781: system/migration checks và migrate PASS; 28 test chạy, 1 FAIL tại POST HTTPS vì test client thiếu Origin/Referer, trả 403 đúng bảo vệ CSRF. Sửa fixture bổ sung Origin hợp lệ, giữ test thiếu CSRF bị 403 và thêm test Origin khác bị 403; không tắt middleware. Che field token/OTP/password trong HTML lỗi và error reporter, không repr token/recovery; sign-out kiểm runtime role. Tái chạy CI, chưa đánh dấu PASS trước kết quả.

## Kết quả kiểm định checkpoint và bàn giao

- CI run [47278508833](https://github.com/laphongten/echurch/actions/runs/47278508833), head dcd75f884d51b0a7ab86642b282f4a80669fe39d: completed/success; dependency/system checks, makemigrations --check --dry-run, migrate và 28 automated tests đều PASS (log Ran 28 tests, OK). PostgreSQL 16, Python 3.12 trên CI; các bài RLS/HTTP dùng role test non-owner. Không chạy browser thực tế, tải, backup/restore, migration VPS, SMTP thật, hay toàn bộ 90/479 TC. CI failure trước đã sửa và tái kiểm, không tắt CSRF.
- PR [#1](https://github.com/laphongten/echurch/pull/1) đã merge sau CI, main 7fc59f0abd9351efad5bb1440737091f0ba5a6ec, tree 4aea836b0a8354597020af1ffa053a4a636ca017 trùng head code đã kiểm thử. Không đổi AGENTS/BRD/SRS/kiến trúc/UX, không deploy. D-108 APPROVED; DP-01 COMPLETED.
- Kiểm chứng từng phần có bằng chứng: chuẩn hóa, password length, token/expiry/replay, tenant RLS raw read/write/role/context, bootstrap/idempotency/rollback/duplicate, composite FK, login limits/session epoch/TOTP/recovery, deny quyền admin chưa 2FA và thu hồi, audit append-only, luồng HTTP với email giả lập, CSRF và rotation. Không đánh dấu TC baseline hoàn chỉnh chỉ vì test primitive/fixture đã qua; các TC chủ trì DEV-01 còn phải đối chiếu từng ca khi đủ hành vi. Chưa có toàn bộ yêu cầu FR-USR/FR-HT/NFR-ISO/NFR-SEC; 28 test là số test thực chạy không phải độ bao phủ 479 TC.
- Resume: tiếp tục DEV-01 từ main hiện hành: review ngoại lệ/khôi phục đặc biệt và bằng chứng private D-100; lời mời và reset UI, rate limits tương ứng, quản trị nhóm/grant/thẩm quyền/last admin/chuyển giao, scope unit/fund/field và composite FK, audit đầy đủ, session/logout-all và chuyển HT, test upgrade từ legacy 0001 và đối chiếu từng TC. Bổ sung model cơ cấu/quỹ cần thiết theo DP-01 mà không mở DEV-02 trước DoD. Các phần còn lại chưa được triển khai trong lượt này; không phải chờ phê duyệt mới. Không tạo dữ liệu thật hoặc triển khai production. DEV-01 IN_PROGRESS; DEV-02–05 NOT_STARTED; quyền thực thi D-108 giữ nguyên.

## Điều chỉnh màu giao diện theo D-109

Chỉ chỉnh site.css hiện hữu và tài liệu thiết kế: palette xanh rêu/olive/kem/cam, biến CSS tập trung, chữ tối trên cam, màu trung tính và lỗi bổ trợ, không đổi template/route/service/schema/dependency. Tính tương phản sRGB: primary/cream 7,38:1, primary/white 8,69:1, text/accent 5,65:1, secondary/white 3,73:1, secondary/cream 3,17:1; không dùng olive làm chữ thường. Chưa kiểm thử hiển thị trình duyệt; kiểm hồi quy CI theo PR. DEV-01 IN_PROGRESS, các phần chức năng còn lại không thay đổi.

## Theme D-110 thay thế D-109

Đổi CSS chung và UX-01 theo palette chủ dự án: teal đậm #025245, xanh ngọc #34C4AC, nền và bề mặt #FFFFFF; màu chữ #172B28, viền #72847F và lỗi #A52121 chỉ bổ trợ. Kiểm tương phản sRGB 9,15:1 (teal đậm/trắng), 6,82:1 (chữ/xanh ngọc), 3,95:1 (viền/trắng). Không dùng nền kem/xanh nhạt. Không đổi template, route, service, schema hay dependency. Kiểm hồi quy theo PR; chưa kiểm hiển thị trình duyệt. DEV-01 IN_PROGRESS, giữ phạm vi.

## Tiếp quản DEV-01 — PR #4 (04/12/2026)

Baseline main 9e8b3984e968f90bbb34166fcf9f904315a81008. Đọc AGENTS → WORKFLOW → BRD/SRS/ARCHITECTURE/DP-01/UX-01/DECISIONS/ROADMAP và mã nguồn liên quan. Thực hiện theo D-108, giữ theme D-110 và không phát sinh chi phí/deploy.

- Tự phục vụ: quên/reset mật khẩu qua email giả lập, 3 yêu cầu/giờ/email và 20/giờ/source theo D-101, token digest dùng một lần 30 phút; thu hồi phiên cũ, không reset TOTP. Đổi mật khẩu tự phục vụ, hồ sơ tên/điện thoại, logout all; yêu cầu session/2FA hợp lệ. Bật TOTP tùy chọn cho người dùng thường; phiên chưa có yếu tố thứ hai bị từ chối sau khi bật. Chưa hoàn thiện ảnh tài khoản và toàn bộ kịch bản tự phục vụ/platform.
- Cấp/thu hồi nhóm quyền cấp HT cho thành viên hiện có, giới hạn action quản trị tài khoản đã triển khai; không tự cấp quyền nghiệp vụ. Kiểm lại thẩm quyền dưới khóa tenant, chặn tự cấp quyền, quyền chéo tenant, mất quản trị cuối; nguồn quyền độc lập được giữ. Bảo vệ chuyển giao admin bằng kiểm quản trị thay thế không hết hạn và TOTP đã xác nhận; chưa có luồng chuyển giao/chuyển HT đầy đủ. Audit before/after cấp/thu hồi.
- Lời mời email 48h/digest/single-use/reissue/revoke, giới hạn yêu cầu, snapshot quyền và recheck issuer, tạo account mới hoặc tái sử dụng account đã xác thực cùng HT; không thay mật khẩu account hiện có và không tự chuyển HT. Lựa chọn kỹ thuật: bảng global InvitationRoute chỉ chứa digest và tenant ID định tuyến, dữ liệu lời mời ở bảng tenant-owned FORCE RLS với composite FK. Chưa xử lý lời mời chuyển HT hoặc account cũ không đủ điều kiện. Không dùng email thật.
- Tạo/sửa/ngừng nhóm quyền cấp HT, xem trước tác động trước khi sửa/ngừng; đổi preview ký số sang token ngẫu nhiên 256-bit lưu digest, hiệu lực 30 phút, ràng buộc actor/tenant/group, snapshot và consume trong transaction. Không sửa nhóm đang cấp quyền chính mình, không cấp action chưa có scope, ngừng nhóm thu hồi nguồn liên quan và giữ audit. Chưa có quyền theo unit/fund/field hoặc action nghiệp vụ; nhóm hiện tại chỉ quản trị tài khoản.
- Platform login và TOTP tách tenant, action platform.registration.review rõ ràng, xem hồ sơ ngoại lệ và lịch sử phân trang; chưa đủ căn cứ giữ pending, xác nhận HT mới hợp lệ cần loại căn cứ/tham chiếu/kênh độc lập đã kiểm, không có tranh chấp; bootstrap HT mới riêng và hai quỹ trong transaction. Không mạo danh/đọc dữ liệu HT cũ. Lựa chọn kỹ thuật: chỉ lưu tham chiếu tối thiểu do reviewer xác minh thủ công trong bảng platform riêng, không tải giấy tờ thật; không coi dữ liệu tham chiếu là tự động xác minh thẩm quyền. Chưa có upload evidence/private file, retention/hold hoặc recovery quản trị đặc biệt.
- Theme D-110 không đổi; CSS bổ sung checkbox/radio/select/textarea với biến màu chung, nền trắng. Chưa kiểm tra hiển thị bằng trình duyệt thật.

Kiểm định: 8 commit code, 33 file thay đổi trong PR [#4](https://github.com/laphongten/echurch/pull/4). CI theo các head 5b05686, a962340, 56cf2de, 32477e1, d062c26, f1712d99, 115e201, ca11464 đều completed/success theo API; head cuối [ca114648](https://github.com/laphongten/echurch/commit/ca114648970ff977e8868180ba2758666ba39eb6), run [47284190080](https://github.com/laphongten/echurch/actions/runs/47284190080), log job 144876788006: Ran 37 tests, OK; dependency/system check, makemigrations check, migrate PASS. Test PostgreSQL runtime non-owner và HTTP/CSRF giả lập, không dùng VPS. Merge main 9a0f1268fabdff9c79f035d3cb1d9e51b6fdf61d, tree 0e41b9f01dc847384ba193c7931e323d9c14a2a0 trùng head kiểm thử. 37 bài là tổng test chạy (28 baseline + 9 mới), không tương đương 90 TC DEV-01 hoặc 479 TC MVP. Không đánh dấu các TC chưa đủ hành vi là PASS. Không chạy browser, load, restore, SMTP thật, migration VPS hoặc triển khai.

### Điều kiện còn lại và bàn giao

DEV-01 IN_PROGRESS, chưa đủ DoD. Cần model unit/fund/scope và cơ cấu rỗng theo FR-HT-03, FK ghép và policy action-scope-field chính xác; chỉnh grant/transfer đầy đủ, chuyển HT thu hồi toàn bộ quyền cũ, vô hiệu hóa/kích hoạt lại, hết hạn và event, bảo vệ admin cuối kể cả trường hợp sự cố, recovery đặc biệt D-100, bổ sung private evidence/retention và audit đủ; test migration upgrade 0001, kiểm concurrency và truy vết từng TC. Rà thêm giới hạn list/preview theo D-102/101 và unique tenant+id cho bảng tenant-owned mới khi hoàn thiện schema. Không mở DEV-02 trước DoD. Chưa hoàn thành toàn bộ D-108 trong lượt này do giới hạn thực thi; không yêu cầu phê duyệt lại, không phát sinh blocker nghiệp vụ mới. D-108 và D-110 giữ hiệu lực; tiếp quản từ main hiện hành.
