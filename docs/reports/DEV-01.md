# DEV-01 — Nền tảng, tài khoản, tenant và quyền

IN_PROGRESS theo D-108. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [UX-01](UX-01.md). Baseline main 6170b81, CI run 47275235552 success trước code. Container không có Django/PostgreSQL/Python 3.12 và không resolve github.com; dùng GitHub connector và PR CI sẵn có, không thêm dịch vụ hoặc VPS.

## Checkpoint đầu tiên

- Thêm primitives chuẩn hóa định danh, email, token digest, validation độ dài mật khẩu D-100/101; locale vi, timezone Asia/Ho_Chi_Minh.
- Thêm tenancy.Tenant, TenantAccount, constraint một HT active mỗi account, migration mới và RLS FORCE cho hai bảng, transaction-local scope fail closed khi thiếu context/role không an toàn. Scope chỉ là primitive DB nội bộ, chưa có service xác thực/cấp quyền; không dùng tenant ID từ client trực tiếp.
- Thêm test primitives và PostgreSQL RLS với role tạm non-owner/non-BYPASSRLS trong DB test, đọc raw/thiếu context, chéo tenant, reset, role nâng quyền. CI commit d850e56, run 47276021992: completed/success, các bước Django check, migration check, migrate, Run tests đều success. Không tuyên bố toàn bộ TC-ISO hoặc TC-SEC đạt; 90 TC baseline chủ trì vẫn NOT_RUN ở cấp đầy đủ, test phần nền không thay thế kịch bản SRS.
- Chưa có email verification, account migration/2FA/rate limit/session, registration/activation atomic, fund bootstrap, grant/action/field, audit hoặc UI. Không mở endpoint hoặc đăng ký dữ liệu thật. Tiếp tục DEV-01, không mở DEV-02 trước DoD.

## Tiếp tục nền tài khoản

- Thêm migration accounts.0002, giữ User và dữ liệu legacy; chuẩn hóa email unique, không tự xác minh/hợp nhất, dừng nếu email legacy lỗi/trùng; trạng thái riêng, session epoch, verified email snapshot. Chưa chạy migration trên VPS.
- Internal challenge issue/verify/reset: token digest, single-use, expiry 48h/30min, khóa account, thu hồi token cũ, bound email, reset tăng epoch; không cấp quyền hoặc tự kích hoạt HT qua verify. Thêm test dữ liệu giả. Chưa mở endpoint/delivery/rate limit/2FA/session enforcement; CI commit này cần xác minh.
- Bổ sung deny ambient context. DEV-01 IN_PROGRESS. 90 TC baseline chưa được coi đạt toàn bộ; các test primitive không thay thế luồng đầu-cuối.
