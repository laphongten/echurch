# Tầm nhìn, phạm vi sản phẩm và yêu cầu nghiệp vụ — baseline đang hoàn thiện

## Tổng quan sản phẩm

ECHURCH.SPACE là website quản lý Hội Thánh Tin Lành, phục vụ nhiều Hội Thánh độc lập. Mỗi Hội Thánh đăng ký và quản lý dữ liệu của mình; người dùng truy cập theo quyền được cấp. Mục tiêu: đơn giản, linh hoạt, dễ dùng, dễ bảo trì; phần mềm thích ứng với Hội Thánh, không ép Hội Thánh theo mô hình cố định.

## Phạm vi sản phẩm và MVP

**APPROVED — phạm vi MVP (D-014, D-015, ngày 01/12/2026).** Ưu tiên các nghiệp vụ cốt lõi, đơn giản, ổn định, dễ dùng, dễ bảo trì và có thể vận hành thực tế.

| Phạm vi | Nghiệp vụ |
|---|---|
| MVP — trọng tâm | Tín Hữu: hồ sơ, nhân khẩu, sinh hoạt, quan hệ Chi Phái/Ban Ngành (BA-02); Chi Phái: cơ cấu, danh sách Tín Hữu, Ban Điều Hành, tài chính độc lập (BA-03); Ban Ngành: cơ cấu linh hoạt, Ban viên, Ban Điều Hành, phân bổ theo tuổi và Tiễn–Đón, quản trị và tài chính độc lập (BA-04); tài chính Hội Thánh/Chi Phái/Ban Ngành: thu, chi, số dư, báo cáo cơ bản theo từng đơn vị (BA-07). |
| MVP — nền tảng/hỗ trợ | Quản lý Hội Thánh, cơ cấu tổ chức (BA-01), điều hành cấp Hội Thánh — Ban Chấp Sự/Ban Trị Sự (BA-06, D-003/D-016), người dùng, xác thực, phân quyền và cách ly dữ liệu (BA-09), thống kê và báo cáo cơ bản (BA-10); chỉ ở mức cần thiết phục vụ nghiệp vụ trọng tâm. |
| Sau MVP — tạm hoãn | Ban Chuyên Trách (BA-05), tài chính Ban Chuyên Trách (phần BA-07), Cơ Đốc Giáo Dục gồm Trường Chúa Nhật, Thánh Kinh Hè, Chứng Đạo (BA-08), thống kê và báo cáo nâng cao (phần BA-10). |

Tạm hoãn không hủy bỏ các yêu cầu và quyết định trước đây; bảo lưu nội dung tại các mục nghiệp vụ tương ứng. Không tiếp tục đặc tả hoặc thiết kế chi tiết phần tạm hoãn khi chưa có yêu cầu riêng. Không coi phần tạm hoãn là điều kiện nghiệm thu MVP. Không xác nhận triển khai hay nghiệm thu chỉ vì phạm vi đã được duyệt. Lộ trình và phụ thuộc xem [ROADMAP](ROADMAP.md).

## Quy ước nghiệp vụ

Quy ước trạng thái nghiệp vụ: APPROVED — yêu cầu/ quyết định được chủ dự án xác nhận rõ (bao gồm yêu cầu trực tiếp đã ghi nhận); RECORDED — nội dung đã trao đổi, chưa xác nhận đầy đủ; PROPOSED — đề xuất chưa duyệt; OPEN — vấn đề chưa chốt. RECORDED, PROPOSED và OPEN không phải phê duyệt. Mức ưu tiên MVP/nền tảng/sau MVP là trục độc lập với trạng thái phê duyệt và tiến độ task. Không dùng ví dụ minh họa làm cấu hình mặc định.

## BA-01 — Cơ cấu tổ chức
- RECORDED: mỗi Hội Thánh độc lập, có nhiều Chi Phái, Ban Ngành, Ban Chuyên Trách; Chi Phái và Ban Ngành có Ban Điều Hành.
- APPROVED (D-014, D-016): BA-01 trong MVP phân tích cơ cấu Hội Thánh, Chi Phái, Ban Ngành và quan hệ tổ chức cần thiết, bao gồm vị trí Ban Chấp Sự và Ban Trị Sự cấp Hội Thánh theo [BA-06](#ba-06--điều-hành). Cơ cấu Ban Chuyên Trách được bảo lưu nhưng chuyển sang BA-05 sau MVP.
- APPROVED (yêu cầu trực tiếp): tên, số lượng và thành phần Ban Ngành do từng Hội Thánh tạo theo quy mô; không có danh mục Ban cố định. Ban Thiếu Nhi có thể không chia lớp hoặc có số lượng/tên lớp tùy chỉnh. Quan hệ với lớp Trường Chúa Nhật (TCN) xem [BA-08](#ba-08--cơ-đốc-giáo-dục-sau-mvp--tạm-hoãn), chỉ áp dụng sau MVP.
- OPEN: quy trình thay đổi cơ cấu; không mặc định các đề xuất tách/sáp nhập là đã duyệt. Tổ chức Ban Chuyên Trách chi tiết vẫn OPEN tại BA-05 (sau MVP).

### Mô hình nguồn thành viên (D-017)

**APPROVED — 01/12/2026.** Hội Thánh là đơn vị quản lý và sở hữu dữ liệu của mình. Danh sách Tín Hữu là nguồn thành viên chung của các tổ chức trực thuộc Hội Thánh tương ứng.

- **Danh sách Tín Hữu:** toàn bộ tập Tín Hữu của một Hội Thánh.
- **Hồ sơ Tín Hữu:** thông tin cá nhân của một Tín Hữu cụ thể. Mỗi người chỉ có một hồ sơ chính thức trong Hội Thánh.
- Chi Phái, Ban Ngành, Ban Chấp Sự và Ban Chuyên Trách (sau MVP) lấy thành viên từ danh sách Tín Hữu của chính Hội Thánh đó. Quan hệ thành viên, sinh hoạt và chức vụ sử dụng hồ sơ đã có, không tạo hồ sơ cá nhân riêng cho từng tổ chức hoặc vai trò.
- Ban Điều Hành gắn với Chi Phái hoặc Ban Ngành tương ứng; Ban Trị Sự được bầu từ Ban Chấp Sự theo BA-06. Điều kiện thành viên, chức danh và quyền hạn chi tiết tiếp tục phân tích tại các mục nghiệp vụ tương ứng.

```mermaid
flowchart TD
    HT["Hội Thánh"] --> TH["Danh sách Tín Hữu Hội Thánh"]
    TH --> CP["Chi Phái"]
    TH --> BN["Ban Ngành"]
    TH --> BCS["Ban Chấp Sự"]
    TH -.-> BCT["Ban Chuyên Trách (sau MVP)"]
    CP --> BDHCP["Ban Điều Hành Chi Phái"]
    BN --> BDHBN["Ban Điều Hành Ban Ngành"]
    BCS --> BTS["Ban Trị Sự (5 Chấp sự)"]
```

Sơ đồ thể hiện nguồn thành viên và quan hệ nghiệp vụ, không phải cấp bậc hành chính hoặc sơ đồ phân quyền. Các tổ chức vẫn trực thuộc Hội Thánh; việc sử dụng chung nguồn hồ sơ không mặc nhiên cấp quyền truy cập hoặc chỉnh sửa toàn bộ danh sách Tín Hữu. Chi tiết phân quyền xem BA-09. Ban Chuyên Trách vẫn tạm hoãn theo D-014.

### Thông tin quản lý Hội Thánh (D-018)

**APPROVED — 01/12/2026.** Mỗi Hội Thánh quản lý một bộ thông tin chính thức riêng, gồm ba nhóm:

#### Thông tin cơ bản do Hội Thánh nhập và quản lý

| STT | Trường thông tin | Yêu cầu |
|---:|---|---|
| 1 | Tên Hội Thánh | Bắt buộc |
| 2 | Tên viết tắt | Không bắt buộc |
| 3 | Hệ phái / Giáo hội trực thuộc | Không bắt buộc |
| 4 | Địa chỉ Hội Thánh | Bắt buộc |
| 5 | Số điện thoại liên hệ | Không bắt buộc |
| 6 | Email Hội Thánh | Không bắt buộc |
| 7 | Website | Không bắt buộc |
| 8 | Logo Hội Thánh | Không bắt buộc |
| 9 | Ngày thành lập | Không bắt buộc |
| 10 | Hình ảnh Hội Thánh | Không bắt buộc |
| 11 | Giới thiệu Hội Thánh | Không bắt buộc |

#### Thông tin nhân sự điều hành

- Ban Chấp Sự lấy từ danh sách Chấp sự; Ban Trị Sự và chức danh lấy từ nghiệp vụ quản lý Ban Trị Sự (BA-06, D-003/D-016). Không nhập lại tên hoặc chức danh trong bộ thông tin cơ bản Hội Thánh. Khi thay đổi nhân sự, thông tin liên quan cập nhật theo dữ liệu nguồn.
- OPEN: vị trí, quan hệ tổ chức và nghiệp vụ quản lý Mục sư quản nhiệm; chưa xác định nguồn hồ sơ, chức danh, quyền hạn hoặc cơ chế quản lý chi tiết.

#### Thông tin thống kê tự động

- Tổng số Tín Hữu, số Tín Hữu nam và nữ: từ danh sách Tín Hữu Hội Thánh.
- Số lượng Chi Phái, Ban Ngành và Chấp sự: từ nghiệp vụ quản lý tương ứng.
- Không nhập thủ công các số liệu này. Tiêu chí tính, phạm vi dữ liệu và nội dung báo cáo chi tiết chốt tại BA-10.

#### Nguyên tắc quản lý

- Người được cấp quyền cập nhật thông tin Hội Thánh của mình; không truy cập hoặc chỉnh sửa trái phép thông tin Hội Thánh khác. Vai trò và quyền chi tiết xem BA-09.
- Đổi tên Hội Thánh không làm mất hoặc thay đổi các quan hệ dữ liệu hiện có.
- Thông tin tài khoản đăng nhập tách biệt với thông tin Hội Thánh.

## BA-02 — Tín hữu
- APPROVED (D-017): sử dụng hồ sơ Tín Hữu chính thức duy nhất theo [mô hình nguồn thành viên BA-01](#mô-hình-nguồn-thành-viên-d-017).
- RECORDED: sinh hoạt đúng một Chi Phái và một Ban Ngành chính; nữ có thể tham gia thêm Ban Phụ Nữ.
- OPEN: các trường hồ sơ, trạng thái sinh hoạt, luồng nhập liệu và ngoại lệ chi tiết.

## BA-03 — Chi Phái
- RECORDED: danh sách tín hữu, Ban Điều Hành, tài chính độc lập. OPEN: chức vụ và quy trình quản lý cụ thể.

## BA-04 — Ban Ngành
- APPROVED: Hội Thánh cấu hình tuổi tối thiểu/tối đa cho từng Ban phân theo tuổi, cho phép không giới hạn tuổi trên; tự phân bổ tín hữu dựa vào ngày sinh và khoảng tuổi. Ban không phân theo tuổi quản lý riêng.
- APPROVED: cấu hình ngày thông báo và ngày giới hạn Tiễn–Đón; xét tuổi tại ngày giới hạn; không chuyển ngay ngày sinh nhật. Thông báo danh sách người tiễn/đón cho quản trị và Ban Điều Hành; sau ngày giới hạn tự cập nhật danh sách. Có thể lặp hằng năm.
- APPROVED: lưu lịch sử chuyển Ban; cảnh báo thiếu ngày sinh, khoảng tuổi chồng lấn hoặc thiếu, và chức vụ bị ảnh hưởng; không tự chuyển nếu thiếu ngày sinh. Giữ Chi Phái và Ban Phụ Nữ bổ sung; bảo toàn lịch sử sinh hoạt, tài chính và hoạt động. Có thể áp dụng cùng cơ chế cho lớp Thiếu Nhi khi cấu hình tuổi.
- APPROVED (yêu cầu trực tiếp): không cố định Ban hoặc số lớp. Mốc tuổi/ngày cụ thể do Hội Thánh đặt, không hardcode.
- Quy tắc bảo lưu đăng ký lớp TCN khi chuyển Ban được quy định tại BA-08 (sau MVP), không là điều kiện hoàn thành BA-04 trong MVP.
- OPEN: chi tiết xử lý ngoại lệ/điều chỉnh thủ công sẽ đặc tả đúng giai đoạn.

### BA-04 — Quản trị và tài chính độc lập Ban Ngành (D-015)

- APPROVED: mỗi Ban Ngành là đơn vị nội bộ trực thuộc Hội Thánh, có phạm vi quản trị, nghiệp vụ và tài chính riêng. Có cơ chế cấp tài khoản và quyền cho người được phân công để trực tiếp thêm/chỉnh sửa thông tin Ban, quản lý danh sách và thông tin Ban viên trong phạm vi được cấp quyền, thống kê Ban viên, nhập thu/chi, theo dõi số dư quỹ, xem thống kê và báo cáo tài chính của Ban. Không phụ thuộc quản trị viên Hội Thánh trong toàn bộ quá trình nhập liệu và quản lý nội bộ.
- APPROVED: người quản trị Ban chỉ thực hiện chức năng trong phạm vi quyền được cấp; thông tin Ban viên liên kết hồ sơ Tín Hữu chính thức của Hội Thánh, không tạo hồ sơ trùng. Không mặc định mỗi Ban là tenant hoặc hệ thống riêng.
- APPROVED (D-015): nguyên tắc tài chính độc lập và phạm vi tác động của giao dịch áp dụng theo [BA-07](#ba-07--tài-chính).
- OPEN (BA-04/BA-09): quy trình cấp/thu hồi quyền quản trị; phạm vi chỉnh sửa hồ sơ Tín Hữu dùng chung (phối hợp BA-02); quyền quản lý nhiều Ban của một người dùng. Các điểm OPEN tài chính xem BA-07. Không mặc định quyền giám sát, sửa hồ sơ chung hay quản lý nhiều Ban đã được duyệt.

## BA-05 — Ban Chuyên Trách (sau MVP — tạm hoãn)
- RECORDED: đơn vị thực hiện nhiệm vụ chuyên môn, ví dụ Ban Trường Chúa Nhật; tài chính độc lập. OPEN: quy trình phân công và quản lý.

## BA-06 — Điều hành
- APPROVED (D-016): Ban Chấp Sự (BCS) là tổ chức điều hành riêng trực thuộc Hội Thánh, do Hội Thánh bầu ra để điều hành công việc của Hội Thánh; phân biệt với Chi Phái, Ban Ngành, Ban Chuyên Trách và Ban Điều Hành của các đơn vị trực thuộc. Ban Chấp Sự thuộc phạm vi nghiệp vụ nền tảng MVP.
- APPROVED (D-003): Ban Trị Sự (BTS) gồm 5 người được bầu từ Ban Chấp Sự; thành viên Ban Trị Sự đồng thời là Chấp sự. Hiển thị: Chấp sự [Tên] — [Chức danh Ban Trị Sự]. Quy định 5 thành viên chỉ áp dụng cho Ban Trị Sự, không áp dụng cho toàn Ban Chấp Sự. D-016 bổ sung D-003, không thay thế hoặc hủy bỏ quy định này.
- RECORDED: Chi Phái/Ban Ngành có Ban Điều Hành; một người có thể đảm nhiệm nhiều vai trò từ một hồ sơ.
- OPEN: số lượng thành viên Ban Chấp Sự; điều kiện trở thành Chấp sự; nhiệm kỳ; danh sách chức danh; quy trình bầu cử; quyền hạn và trách nhiệm cụ thể; phạm vi quản trị và quyền truy cập hệ thống (phối hợp BA-09). Không mặc định các nội dung này đã được phê duyệt.

## BA-07 — Tài chính
- APPROVED (yêu cầu trực tiếp): tài chính Hội Thánh, Chi Phái, Ban Ngành, Ban Chuyên Trách độc lập.
- APPROVED (D-014/D-015): trong MVP, Hội Thánh, Chi Phái và từng Ban Ngành quản lý thu, chi, số dư và báo cáo cơ bản theo đơn vị độc lập. Tài chính Ban Chuyên Trách giữ nguyên nguyên tắc độc lập nhưng tạm hoãn.
- APPROVED: mỗi Ban Ngành có dữ liệu tài chính, sổ thu chi, số dư quỹ và báo cáo riêng; giao dịch của một Ban không tự động làm thay đổi sổ thu chi hoặc số dư quỹ của Hội Thánh, Chi Phái hay Ban khác. Quyền quản trị Ban Ngành xem BA-04.
- PROPOSED: cấu trúc sổ theo từng quỹ, ngày, số tiền, danh mục, nội dung, số dư đầu kỳ và chi tiết báo cáo; không mặc định kế toán kép.
- OPEN: quyền giám sát tài chính Ban Ngành của cấp Hội Thánh; quy trình duyệt, sửa, hủy giao dịch, chứng từ; chuyển quỹ giữa các đơn vị; báo cáo tài chính tổng hợp cấp Hội Thánh. Không tự coi các nội dung này đã được phê duyệt.

## BA-08 — Cơ Đốc Giáo Dục (sau MVP — tạm hoãn)
- APPROVED (yêu cầu trực tiếp): đổi tên phân hệ Trường Chúa Nhật thành Cơ Đốc Giáo Dục, quản lý mọi lớp học Hội Thánh.
- APPROVED (yêu cầu trực tiếp, D-005): lớp TCN tương ứng từng Ban Ngành thực tế; nếu Ban Thiếu Nhi có lớp trực thuộc, tạo lớp TCN tương ứng từng lớp; nếu không chia, một lớp tương ứng Ban. Danh sách học viên đăng ký đầu năm học riêng, không lấy trực tiếp toàn bộ thành viên Ban; điểm danh theo danh sách đăng ký.
- APPROVED (yêu cầu trực tiếp, D-005): Thánh Kinh Hè và Chứng Đạo có cơ chế tạo và quản lý lớp riêng, không phụ thuộc danh sách TCN.
- APPROVED (D-006, liên quan BA-04): khi triển khai Cơ Đốc Giáo Dục sau MVP, chuyển Ban không tự động chuyển lớp TCN; giữ nguyên đăng ký lớp TCN. Quy tắc này không yêu cầu triển khai lớp TCN trong MVP.
- PROPOSED: quản lý chương trình/đợt/lớp/giáo viên/buổi học và lưu lịch sử bằng cơ chế dùng chung; chi tiết chờ chốt.

## BA-09 — Người dùng và quyền hạn
- RECORDED: phân quyền theo Hội Thánh và phạm vi trách nhiệm; cách ly dữ liệu.
- APPROVED (D-014/D-015): xác thực, phân quyền và cách ly dữ liệu là nền tảng MVP; hỗ trợ quyền quản trị theo phạm vi Ban Ngành tại BA-04.
- OPEN: vai trò, ma trận quyền, luồng cấp/thu hồi quyền và các vấn đề quyền quản trị Ban Ngành tại BA-04; không mặc định quyền ngoài phạm vi được cấp.

## BA-10 — Thống kê và báo cáo
- APPROVED (D-014/D-015): thống kê Ban viên và báo cáo tài chính cơ bản theo phạm vi đơn vị trong MVP (BA-04/BA-07); báo cáo nâng cao tạm hoãn.
- OPEN: chỉ số, nội dung và phạm vi báo cáo chi tiết theo nghiệp vụ được chốt; báo cáo tổng hợp cấp Hội Thánh xem BA-07.
