# DEP-01 — Deployment MVP

**IN_PROGRESS — 08/12/2026, D-118 APPROVED.** Chỉ triển khai có kiểm soát, chưa public; giữ nguyên tiêu chí vận hành D-102–104. Không mở rộng nghiệp vụ hoặc chi phí.

## Kết quả kế thừa

- TA-01 COMPLETED trong phạm vi kiểm thử đã nghiệm thu: 479/479 baseline, CI main 47967805814 (131 tests), tải VPS D-117, backup/restore giả lập offsite. Không lặp lại kiểm thử còn hiệu lực.
- Release ứng viên: `46af0a3e6fb3de80658112ba4050c569ab15682a` (CI xanh); các commit sau là tài liệu. Không chọn nhánh HEAD động.
- VPS hiện hữu có legacy dev/prod và TA cô lập; chưa có bằng chứng xác nhận dữ liệu legacy là giả lập, không tự di chuyển/xóa. D-103 full daily snapshot phụ thuộc schema mới. Giữ backup cũ và remote đã xác minh.

## Trình tự triển khai và điều kiện hoàn thành

1. Xác minh VPS, phiên bản, tài nguyên, dịch vụ/backup hiện hành; tải checkout detached đúng SHA vào thư mục release riêng, cài dependencies trong venv riêng. Không sửa dịch vụ, DB, proxy hoặc DNS trong bước này.
2. Xác minh quyền sở hữu/phân loại dữ liệu và mục tiêu DB, backup trước migration có kiểm chứng, rollback app nếu schema tương thích; chỉ cập nhật DB đích đã được xác định, giữ dữ liệu legacy. Chạy code mới trên listener loopback, kiểm readiness và quyền/RLS.
3. Tích hợp `ops/backup_snapshot.py` vào lịch backup đích mới, lock chung với retention; khóa bundle và thông tin khôi phục Rclone lưu độc lập ngoài VPS/Git; không gửi bí mật qua chat. Xác minh bản backup mã hóa hoàn chỉnh đầu tiên, offsite, quyền truy cập, khả năng restore trong môi trường tách, RPO/RTO theo D-103. Giữ legacy backup đến khi chuyển đổi an toàn.
4. Xác minh capacity quy mô mở thực tế, health/monitoring, email, chính sách dữ liệu thật D-104 và HTTPS public trước mở public. Không tự thay đổi quota hoặc mua tài nguyên. Mở public chỉ sau đủ điều kiện và phạm vi được duyệt; không dùng production làm nơi thử nghiệm.

## Checkpoint hiện hành

- 08/12/2026 — D-118 APPROVED: owner explicitly accepted proposed sequencing and instructed execution. TA-01 COMPLETED in technical testing/acceptance scope, 479/479 baseline, main code 46af0a3 CI 47967805814 PASS, D-117 and synthetic authenticated restore evidence retained. D-103 real scheduled backup and other pre-public operational gates transferred to DEP-01, not waived or declared PASS. DEP-01 IN_PROGRESS; deploy pinned candidate on existing VPS without public opening, preserve legacy data/services and backups until safe cutover. No direct authenticated eChurch VPS tool; owner-assisted staging required. No actual deployment yet.

Blocker: phiên chat không có công cụ SSH xác thực đúng eChurch VPS. Staging release đã thực hiện qua terminal chủ dự án; tiếp theo xác định DB đích và điều kiện backup/rollback. Chưa chạy migration, đổi service, bật backup mới hay public.

- 08/12/2026 — Owner terminal confirms release staged under separate home directory, detached exact SHA 46af0a3e6fb3de80658112ba4050c569ab15682a, isolated Python 3.12 venv dependencies installed and pip check `No broken requirements found`, `DEP-01 RELEASE READY`. No existing service/database modified by staging script. Next compact read-only inspection of legacy dev/prod DB aggregate account/tenant counts, service states, existing backup timer states and free resources; no credentials or row values. Establish whether data must be preserved/migrated or a clean separate target can be used; preserve old services/dumps. Actual activation and D-103 backup cutover remain pending; owner-assisted execution only.

- 08/12/2026 — Owner preflight: legacy dev/prod database sizes ~8 MiB each, each contains one accounts_user row, tenancy_tenant absent in both; TA ~14 MiB. Legacy account ownership not inferred. Root disk 49 GiB available, RAM 2.9 GiB available, legacy dev/prod/offsite timers scheduled. Choose a fresh separate echurch_mvp database for controlled deployment (preserve both legacy DBs/accounts and their timers; no migration of existing data). Create separate schema owner and non-owner runtime role, dedicated private/static/evidence roots and generated local secrets, migrate only new empty DB, activate private loopback HTTPS; no public route or data import. Need owner execution; new database and services not yet created. D-103 full backup integration and pre-public gates remain pending.

- 08/12/2026 — Owner retry stopped on existing mvp-config directory. Read-only follow-up confirmed new echurch_mvp database, mvp-config/private/evidence/static directories 0700 and runtime.env 0600 owned by deployment user; echurch_mvp_app LOGIN, echurch_mvp_owner NOLOGIN, both NOSUPERUSER/NOBYPASSRLS. Consistent with earlier provisioning having reached owner disable/static collection, but migration completion not independently verified. Do not recreate DB/roles/config or regenerate secrets. Next verify exact staged release, runtime connection identity, migrations --check, RLS flags and Django check; only then start new dedicated transient Gunicorn/Caddy units on loopback 18762/18444 with explicit local TLS trust and static/login smoke. No changes to existing public proxy, DNS, legacy units or database; no public opening. Backup cutover remains pending.
