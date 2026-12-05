# DEV-03 — Điều hành và Tiễn–Đón tự động

IN_PROGRESS ngày 05/12/2026 theo D-108, sau DEV-02 COMPLETED ([báo cáo](DEV-02.md)). Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [BRD](../BRD.md), [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS](../DECISIONS.md), [UX-01](UX-01.md). Đọc AGENTS trước WORKFLOW; baseline main `85a0a578e20a0f36817d9786d0519a5a1b80f1e4`. Phạm vi development/test, D-108/D-110, không production/chi phí/dữ liệu thật.

## Phạm vi và DoD theo DP-01

- FR-MV-01–03, FR-CP-01, FR-BN-06/08/09, FR-BCS-01–04, FR-BTS-01, FR-HN-DN-01: 13 FR, 78 TC baseline. Nhân sự từ hồ sơ nguồn, chức vụ/hiệu lực/nhiệm kỳ/cảnh báo, quyền đúng phạm vi; Tiễn–Đón tự động theo cutoff, retry không trùng, không đổi CP/Phụ Nữ/gia đình/quỹ/quyền. Không bầu cử online, không nút chạy ngay, không mở ghi sổ tài chính.
- Tiếp nhận TC DEV-02 HT-06d, TH-02e, BN-02c NOT_RUN và BN-05f PARTIAL (hồi quy Tiễn–Đón). Kiểm liên kết cảnh báo trong luồng DEV-02 và Quản nhiệm deny tài chính HT trước mở ghi sổ; bàn giao chuyển giao tài chính đầy đủ DEV-04.
- DoD: luồng bổ nhiệm/kết thúc/chuyển giao theo nguồn, preview/thực thi kỳ test, ngoại lệ DOB/ngưng/qua đời/retry, scope/chức vụ/quyền/cảnh báo; U07/U06 và thiết lập theo UX-01. Kiểm thử tổng hợp ≥2 tenant giả lập, cập nhật ma trận và tài liệu.

## Checkpoint đầu tiên — PR #63

- [PR #63](https://github.com/laphongten/echurch/pull/63), head `b290af754604723a79c7b6bcb51e672d1d59b1bf`, [CI 47520299466](https://github.com/laphongten/echurch/actions/runs/47520299466). Thêm model MinistryAssignment, migration 0028_ministry_assignment, forced RLS USING/WITH CHECK, FK ghép cùng tenant tới Person, unique tenant/id và Quản nhiệm hiện hành tối đa một, kiểm enum và khoảng hiệu lực ngày/sequence. Cập nhật runtime guard và test quyền DB hai tenant, cho phép nhiều Phụ tá, deny Quản nhiệm hiện hành thứ hai, deny FK/ghi chéo tenant, deny khoảng hiệu lực sai; kết thúc/thay Quản nhiệm giữ row cũ, không đổi grant. Migration additive đúng kiến trúc/DP-01, chỉ CI test, không sửa bảng dữ liệu cũ/không dependency.
- 4 file: tenancy/models.py, tenancy/context.py, tenancy/tests.py, tenancy/migrations/0028_ministry_assignment.py. Chưa mở API/UI/write service, chưa kiểm đầy đủ lịch sử chồng lấn, tư cách nguồn và kiểm quyền nghiệp vụ, preview/confirm/audit. Unique hiện hành không thay thế kiểm tất cả khoảng hiệu lực; service phải kiểm lịch sử dưới tenant lock, không cho lùi ngày tạo overlap. Chưa xác nhận CI cuối/chưa merge; 78 TC chưa có kết luận PASS.
- Tiếp tục xác minh CI, sửa/tái kiểm nếu cần, merge đúng head và đối chiếu 4 blob; triển khai Mục vụ source/permission/preview-confirm/hiệu lực/audit và UI theo FR-MV-01–03, sau đó BCS/BTS, CP/BN/HN/DN, cảnh báo và Tiễn–Đón theo DP-01. Không tuyên bố DoD khi mới có schema.


## Checkpoint tiếp theo — PR #63 đã merge, PR #64 service

- PR #63 CI [47520299466](https://github.com/laphongten/echurch/actions/runs/47520299466) completed/success; job test, system check, migration check, legacy fixture upgrade/preservation, migrate và Run tests đều success. Merge `b5927f63e79f345f0fd4e6d06df23f040d07e6ab`; đối chiếu 4/4 blob SHA với head CI khớp. Không tự tính số test nếu chưa đọc log.
- [PR #64](https://github.com/laphongten/echurch/pull/64) head `882fd4b7f556b8bd58ec48fadc1a0936048f19cd`, nhánh dev/dev-03-ministry-service. Thêm tenancy/ministry.py và kiểm thử tenancy/tests.py: quyền cấp HT org.view/person.view/search identity và leadership.assign/end hiện có, tenant lock, hồ sơ nguồn cùng HT có tư cách hiện hành, preview/confirm ký và tái kiểm quyền/nguồn/lịch sử; thêm, thay đổi, kết thúc, thay Quản nhiệm atomic, chặn lùi ngày và trùng hiệu lực, audit và PersonVersion, không đổi grant/tư cách. Không mở endpoint/UI.
- CI PR #64 [47522171932](https://github.com/laphongten/echurch/actions/runs/47522171932) in_progress tại checkpoint; chưa merge, chưa kết luận TC mới PASS. Tiếp theo xác minh CI, sửa/tái kiểm nếu cần, merge và đối chiếu blob; hoàn thiện chọn/tạo nguồn bổ sung, giao diện hiện hành/lịch sử theo quyền, kiểm hợp nhất hồ sơ có chức vụ và cảnh báo, guard Quản nhiệm trước mở ghi tài chính; sau đó các tổ chức điều hành và Tiễn–Đón theo DoD. DEV-03 IN_PROGRESS; không thay schema/dependency/production/chi phí trong PR #64.
