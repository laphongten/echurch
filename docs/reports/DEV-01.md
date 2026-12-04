# DEV-01 — Nền tảng, tài khoản, tenant và quyền

IN_PROGRESS theo D-108. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [UX-01](UX-01.md). Baseline main 6170b81, CI run 47275235552 success trước code. Container không có Django/PostgreSQL/Python 3.12 và không resolve github.com; dùng GitHub connector và PR CI sẵn có, không thêm dịch vụ hoặc VPS.

## Checkpoint đầu tiên

- Thêm primitives chuẩn hóa định danh, email, token digest, validation độ dài mật khẩu D-100/101; locale vi, timezone Asia/Ho_Chi_Minh.
- Thêm tenancy.Tenant, TenantAccount, constraint một HT active mỗi account, migration mới và RLS FORCE cho hai bảng, transaction-local scope fail closed khi thiếu context/role không an toàn. Scope chỉ là primitive DB nội bộ, chưa có service xác thực/cấp quyền; không dùng tenant ID từ client trực tiếp.
- Thêm test primitives và PostgreSQL RLS với role tạm non-owner/non-BYPASSRLS trong DB test, đọc raw/thiếu context, chéo tenant, reset, role nâng quyền. Chờ kết quả CI tại PR. Không tuyên bố toàn bộ TC-ISO hoặc TC-SEC đạt; 90 TC baseline chủ trì vẫn NOT_RUN ở cấp đầy đủ, test phần nền không thay thế kịch bản SRS.
- Chưa có email verification, account migration/2FA/rate limit/session, registration/activation atomic, fund bootstrap, grant/action/field, audit hoặc UI. Không mở endpoint hoặc đăng ký dữ liệu thật. Tiếp tục DEV-01, không mở DEV-02 trước DoD.
