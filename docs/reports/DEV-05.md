# DEV-05 — Báo cáo, hoàn thiện giao diện và tích hợp

IN_PROGRESS ngày 07/12/2026 theo D-108 sau DEV-04 COMPLETED; baseline `9dea323d8d9e8458f20ec8e7ad011cbfc2cbb852`, CI main 47734386689 success. Nguồn [DP-01](DP-01.md), [SRS](../SRS.md), [ARCHITECTURE](../ARCHITECTURE.md), [UX-01](UX-01.md), [DEV-04](DEV-04.md).

## Phạm vi và DoD

11 FR / 91 TC baseline: CP-02 (5), BN-03 (5), STAT-01 (6), STAT-02 (8), STAT-03 (7), STAT-04 (11), STAT-05 (8), STAT-06 (8), STAT-07 (10), STAT-08 (9), STAT-09 (14). Nhận TH-07c, FIN-11 dashboard và kiểm định xuyên nhóm. Không tính ca bàn giao vào mẫu số 91. Chưa kết luận TC PASS từ PR chưa xanh. DoD: thống kê nguồn as-of, quyền và thiếu dữ liệu, web/Excel nguồn chung, tài chính PDF/in, U01–U11 và D-110, luồng đăng ký → thiết lập → hồ sơ → CP/BN → Tiễn–Đón → điều hành → tài chính → báo cáo, hai tenant, deny/positive, hồi quy và tài liệu. TA-01/DEP-01 ngoài D-108, không nghiệm thu production.

## Checkpoint đầu tiên — PR #146

- DEV-05 checkpoint 07/12/2026: DEV-04 COMPLETED, main CI 47734386689 success (120 tests/132.028s; D102 baseline 10k summary p95 37.5ms, list p95 66.8ms, XLSX 0.8728s/259250 bytes). [PR #146](https://github.com/laphongten/echurch/pull/146) branch `dev/dev-05-as-of-statistics`, base `62229095f100728c7397eb73ed08282b8e773eab`, head `559a57da639aec16b8e8bcecef428dd5cf0b6e0d`, tenancy/statistics.py mới + tenancy/tests.py (+180/-0). Service read-only end-of-day as-of interval, distinct official, 3 state counts và missing, CP theo interval, Ngoài CP lịch sử yêu cầu bằng chứng nguồn, exact report.view và org.view scope; lịch sử CP scoped cần audit.view history. Không cấp chi tiết/xuất. Fixture 2 HT, 2 cơ sở, chuyển CP, trạng thái thiếu, ngoài quyền/thu hồi; CI 47735751612 in_progress. Chưa PASS/merge. Tiếp theo kiểm CI #146, sửa/tái kiểm/merge; rà khoảng trống/ambiguity lịch sử (không gắn complete sai), quyền field aggregate và tuổi/giới tính/mới tin Chúa từ history, CP reconciliation; tiếp tục BN/HN/DN, điều hành, gia đình, tài chính, U10 và xuất. DEV-05 IN_PROGRESS; không schema/dependency/production/chi phí.
