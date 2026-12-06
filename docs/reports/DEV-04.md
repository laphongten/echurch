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
