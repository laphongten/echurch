# DEV-02 — Hội Thánh, Tín Hữu, gia đình và quan hệ sinh hoạt

IN_PROGRESS theo D-108. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [BRD](../BRD.md), [ARCHITECTURE](../ARCHITECTURE.md), [UX-01](UX-01.md), bàn giao [DEV-01](DEV-01.md). Baseline c898c00f9f290f5ef6c4caadf53189fb64f2fd4f. Đã đọc AGENTS.md trước WORKFLOW.md và nguồn liên quan, giữ kiến trúc/phạm vi MVP và D-110. Không production/chi phí/dữ liệu thật.

## Checkpoint PR #16 — 04/12/2026

- FR-HT-04/05/06, U03: bổ sung 7 trường tùy chọn văn bản/ngày trên Tenant, cùng tên/địa chỉ là 9/11 trường, chưa có logo và ảnh vì chờ private file chung. Không nhận trường tenant_id, dữ liệu dẫn xuất hoặc trường ngoài form. Không hiển thị thống kê chưa có như 0. Migration 0018 giữ dữ liệu legacy, không tạo hồ sơ hoặc đơn vị mẫu.
- OrganizationUnit: CP chỉ tên; HN/DN tên bắt buộc, ngày thành lập/giới thiệu/địa chỉ sinh hoạt/liên hệ tùy chọn; DB constraint chặn trường hồ sơ cơ sở trên CP/BN. Không có parent cho CP/BN/HN/DN, không tạo tenant con. Tạo CP/HN/DN và đúng một fund loại unit cùng tenant trong transaction, start_date trống, opening_amount 0; không mở ledger. Đổi tên/cập nhật giữ ID và quỹ, audit trước/sau, không đổi tên quỹ/tài chính ngầm. Ban Ngành chưa mở tạo cho tới khi có cấu hình tuổi; ngừng/xóa nhầm chưa mở vì cần kiểm đủ điều kiện.
- Quyền: org.view là mã kỹ thuật hóa quyền xem đã có FR-HT-06/FR-USR-05, không tự cấp nhóm nào. org.create riêng tại HT, org.update riêng HT/đơn vị, live session và exact scope dưới tenant lock; HT scope quản lý cơ cấu toàn HT khi có quyền, unit scope chỉ đối tượng đúng quyền. Sửa cần view+update, audit trong transaction. Không có quyền nghiệp vụ mặc nhiên từ Church Admin. HTTP endpoint và menu theo quyền HT, chưa hoàn thiện danh sách/điều hướng chỉ có quyền đơn vị. Không thêm chính sách nghiệp vụ.
- Bằng chứng: [PR #16](https://github.com/laphongten/echurch/pull/16), 11 file, head 57f0e34917d982db3d14c0f4ecf5a47a9c26cbd4; [CI 47325993870](https://github.com/laphongten/echurch/actions/runs/47325993870), job 145017167639 success, Ran 65 tests in 29.464s, OK; dependency check/system check, makemigrations no changes, migration 0018, legacy migration fixtures preserved. Merge c8e0fc3743b39d609b691cf17b67dcefd2e3fa66 tree 8fcc9a149333b72279a6535b49bea48bd535e7ce khớp head CI.
- Test test_organization_profiles_and_unit_fund_atomic_scope trên hai tenant giả lập: không quyền Church Admin mặc nhiên, tạo/cập nhật hợp lệ, thiếu tên/field ngoài scope từ chối, CP và HN có một fund riêng, lỗi fund rollback đơn vị, đổi tên giữ fund ID, URL chéo tenant bị từ chối. 65 tests tổng không phải 121 TC baseline DEV-02. Còn DN success, BN, quyền unit-only chi tiết, private file và điều kiện ngừng/xóa cần test đúng hành vi; chưa kiểm browser thực tế.
- Lưu ý cần kiểm tiếp: dữ liệu đăng ký global hiện là snapshot ban đầu; đổi tên/địa chỉ HT không được thay lịch sử khai báo, nhưng cần bảo đảm đối chiếu trùng dựa trên metadata hiện hành được bảo vệ, không đọc nghiệp vụ chéo tenant. Chưa xử lý trong checkpoint này. Không coi TC-HT-06b đầy đủ khi chưa có quan hệ thực tế.

## Công việc còn lại

- Hoàn thiện Ban Ngành theo loại/cấu hình tuổi, Ban con, Phụ Nữ bổ sung, kiểm cấu hình đầy dải và không chồng lấn; không tạo Ban sai điều kiện.
- Hồ sơ Tín Hữu và người ngoài, mã/định danh/lịch sử/trạng thái, quan hệ CP/BN/cơ sở, gia đình theo D-094; nhập Excel và preview/merge; kiểm hai tenant/field/scope/guard.
- Dịch vụ private file chung theo D-102, logo/ảnh HT, ảnh TH và ảnh tài khoản bàn giao DEV-01; quota, quyền tải và audit. Không tạo kho ảnh song song.
- Đối chiếu metadata đăng ký sau đổi hồ sơ HT, quyền xem/cập nhật unit-only, nhãn UI và điều hướng, thực hiện test hợp lệ/deny. Đối chiếu 121 TC theo DP-01 và kiểm các TC DEV-01 phụ thuộc module. Ngừng/quyết toán DEV-04; chức vụ/Tiễn–Đón DEV-03. Không mở DEV-03 trước DoD DEV-02.

Kết luận: DEV-02 IN_PROGRESS; DEV-01 COMPLETED nền tảng, DEV-03–05 NOT_STARTED. D-108/D-110 giữ nguyên. Kết thúc lượt thực thi tại checkpoint vì giới hạn thực thi, không cần phê duyệt subtask.
