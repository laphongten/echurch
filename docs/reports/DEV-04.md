# DEV-04 — Tài chính và vòng đời đơn vị

IN_PROGRESS ngày 06/12/2026 theo D-108, sau [DEV-03](DEV-03.md) COMPLETED cấp phát triển. Baseline main `14c117678a00bc05a55d78ea717630c3d77b2406`; CI main tích hợp DEV-03 [47635842369](https://github.com/laphongten/echurch/actions/runs/47635842369) success. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [BRD](../BRD.md), [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS](../DECISIONS.md), [UX-01](UX-01.md). D-064–071, D-078, D-099, D-108/D-110; development/test, không production/chi phí/dữ liệu thật.

## Phạm vi và DoD

- 13 FR, 99 TC baseline: FR-HT-05 (5), FR-BN-10 (7), FR-FIN-01–11 (87); nhận TC-BCS-04c/d và CP-03h, hồi quy BCS-04e, BCS-03g, HN/DN và các quyền DEV-01–03. FR-FIN-11 tổng hợp dashboard tiếp tục DEV-05.
- Quỹ HT cố định Tự Trị/Xây Dựng; quỹ phát sinh thủ công theo đợt; đơn vị CP/BN/HN/DN một quỹ riêng, Ban con không quỹ. Tồn khởi tạo không là thu, VNĐ integer, số dư không âm ngoài quỹ phát sinh. Danh mục một cấp theo quỹ, không tự tạo.
- Ghi sổ, ngày phát sinh/nhập riêng, revision/hủy, người dâng/chứng từ private và quyền riêng, idempotency/audit; khóa/mở tháng và carry-forward, sửa tồn sau giao dịch bằng điều chỉnh; chuyển hai phía atomic, quyết toán quỹ phát sinh đúng 0, không gộp quỹ đơn vị. Chặn Quản nhiệm ghi mọi quỹ HT dù kiêm admin, không áp cấm sai quỹ đơn vị.
- Ngừng/xóa đơn vị đúng loại và đủ điều kiện, không tự cấp quyền hoặc xử lý phụ thuộc; báo cáo web/xlsx/PDF/in, “Tháng X mang sang”, không đếm trùng; U08 và Thiết lập Tài Chính D-110.
- DoD DP-01: kiểm thử hai tenant, hợp lệ/deny, số dư không sai, khóa/hồi tố, concurrency/rollback và transfer không một phía, chứng từ revoke, quyết toán, lifecycle và sổ báo cáo; ma trận 99 TC và bàn giao cuối, tài liệu đồng bộ.

## Hiện trạng và thứ tự thực thi

Fund tại finance/models.py và migration 0001–0002 đã có bootstrap, start_date nullable, opening_amount 0 mặc định, FK tenant/unit, RLS. Chưa có ledger hoặc dịch vụ tài chính ghi sổ. Giữ dữ liệu legacy, không suy diễn start_date hoặc biến opening thành thu. Tiếp tục nền Fund/FundVersion/FinCategory và RLS, test migration; sau đó service quỹ/danh mục/khai báo tồn với scope và guard Quản nhiệm; ledger/revision/period, chứng từ, transfer/settle, lifecycle, báo cáo, kiểm định. Chưa mở ghi sổ.

## Checkpoint đầu tiên — PR #114

- [PR #114](https://github.com/laphongten/echurch/pull/114), nhánh `dev/dev-04-fund-foundation`, base `a1c30cd6a5a8cd357d14175da8b58b2291d4aa2b`, head `07a5627ba5cfae567012aaaeca80dc4d9988a098`, 4 file (+193/-3). FR-FIN-01/04/05, D-064/065: bổ sung Fund state, expected_end, close_date, opening_note; FundVersion lịch sử append-only và FinCategory một cấp đúng quỹ, không có số dư. Migration finance 0003 tương thích bootstrap, không tạo giao dịch hoặc ghi lại lịch sử cũ. Quỹ phát sinh có ngày bắt đầu, fixed không đóng; kỳ dự kiến không tự đóng. Điều kiện đóng zero/khóa/quyền thuộc service tiếp theo; chưa mở ghi sổ.
- Forced RLS, composite FK tenant/fund, runtime guard; test 2 HT, dữ liệu bootstrap/đợt quỹ độc lập, ngày không hợp lệ, âm tồn, danh mục sai loại, deny FK khác HT, không sửa/xóa lịch sử. [CI 47636572381](https://github.com/laphongten/echurch/actions/runs/47636572381) in_progress; chưa merge/chưa PASS. Cần xác minh migrations/legacy fixture và full tests; nếu đạt merge/kiểm blob/CI main, triển khai service đúng grant/guard Quản nhiệm và signed preview-confirm quỹ/danh mục/tồn; chưa có ledger, khóa sổ, chuyển tiền.
- DEV-04 IN_PROGRESS. Thay đổi schema bổ sung trong development/test được duyệt, không migration production, không dependency/chi phí.

## Checkpoint — PR #114 merge, PR #115 services

- PR #114 CI [47636572381](https://github.com/laphongten/echurch/actions/runs/47636572381) success (Django check, migration/legacy fixture, full tests); merge `68b61221e04ec91a3c4996509cbe24363d5c8dda`, 4/4 blob khớp head; CI main [47638413724](https://github.com/laphongten/echurch/actions/runs/47638413724) success.
- [PR #115](https://github.com/laphongten/echurch/pull/115), nhánh `dev/dev-04-fund-services`, head `fb86ae0e42d043e65795e01f29d4fb4aad62a72c`, 2 file: service xem quỹ, khai báo tồn/ngày/ghi chú, tạo/đổi tên/sắp xếp/ngừng/xóa danh mục trước ledger; exact fund grant, guard Quản nhiệm, quỹ/đơn vị hoạt động, preview ký và recheck, FundVersion/AuditEvent. Test hai HT, scope khác quỹ, admin thiếu grant, preview không ghi, replay, guard Quản nhiệm và đơn vị ngừng. [CI 47638623655](https://github.com/laphongten/echurch/actions/runs/47638623655) queued tại checkpoint; chưa merge/chưa xác nhận test pass.
- Blocker tạo quỹ phát sinh: CATALOG hiện chỉ cấp finance.* theo fund ID đã tồn tại, trong khi FR-FIN-04 cần tạo mới và quyền riêng. Chưa tự mở rộng quyền hoặc dùng quyền admin thay thế; cần xác định mã/phạm vi quyền tạo quỹ chính HT theo SRS/ARCHITECTURE trước khi mở thao tác. Khi có ledger/period, thay pre-ledger guard bằng kiểm tra tham chiếu giao dịch/kỳ thực tế trước sửa tồn/xóa danh mục; chưa mở giao dịch, quyết toán hay HTTP/UI. DEV-04 IN_PROGRESS, không migration mới/dependency/production/chi phí.

## Checkpoint — PR #115 merge, PR #116 seasonal creation and ledger foundation

- PR #115 CI [47638623655](https://github.com/laphongten/echurch/actions/runs/47638623655) success, merge `c084616e59b1d429d3a7a13a6394dd71b7d79074`, 2/2 blob khớp; CI main [47639479772](https://github.com/laphongten/echurch/actions/runs/47639479772) success.
- [PR #116](https://github.com/laphongten/echurch/pull/116), nhánh `dev/dev-04-season-ledger`, head `f9ebd45740a55af02a2308f5cb646187d540ddb1`, 8 file (+395/-14). D-064/D-078 quy định quyền riêng tạo quỹ phát sinh: mã kỹ thuật finance.fund_create scope church (quỹ chưa có ID), không cấp grant mặc định, guard Quản nhiệm và preview-confirm, quỹ đợt riêng tồn 0, lịch sử/audit. ARCHITECTURE ghi rõ phạm vi kỹ thuật, không thay quyết định nghiệp vụ.
- Migration finance 0004 thêm FinEntry, FinEntryRevision, FundPeriod, forced RLS/composite FK theo tenant/quỹ, bảo vệ định danh và lịch sử giao dịch; nối guard tồn khởi tạo sau giao dịch/kỳ khóa, chặn xóa danh mục có tham chiếu hiện tại/lịch sử. Test fixture hai HT, thiếu grant/Quản nhiệm/replay, FK scope và lịch sử bất biến. [CI 47639831090](https://github.com/laphongten/echurch/actions/runs/47639831090) in_progress, chưa merge/chưa xác nhận PASS.
- DEV-04 IN_PROGRESS. Chưa có service nhập/sửa/hủy giao dịch, kiểm số dư/kỳ/khóa, người dâng/chứng từ, chuyển/quyết toán, UI/báo cáo. Tiếp theo xác minh CI #116, sửa nếu lỗi, merge/kiểm blob; service nhập thu chi theo ngày/loại/danh mục/phiên bản, kỳ và số dư, idempotency, audit; giữ guard không mở ghi sổ khi chưa đủ điều kiện. Migration bổ sung chỉ development/test, không dependency/production/chi phí.
