---
name: odoo-erp-operations
description: Direct Odoo ERP 19 Operations via High-Speed Python CLI for Ming Coffee. Use when creating tasks, closing checklists, anti-fraud verifications, querying branch status, and onboarding staff into Odoo ERP.
---

# Odoo ERP Operations Skill (Ming Coffee System)

Ming AI manages all Odoo ERP 19 interactions using the high-speed local CLI: `odoo_cli` (hoặc `python3 odoo_cli.py`).
**CRITICAL SECURITY RULE:** Do NOT use `curl -X POST` or `curl -d` (they are blocked by safety policy). ALWAYS run `odoo_cli <command>` using the `exec` tool.

---

## 1. Đồng Bộ Hoàn Tất Checklist Ca Của Nhân Viên
Mỗi khi nhân sự báo cáo hoàn tất việc ca làm qua Zalo (chat nhóm hoặc chat 1-1):
```bash
odoo_cli sync_checklist "<Chi nhánh>" "<Tiêu đề công việc>" "<Tên hoặc SĐT nhân sự>" "done" "<Ghi chú / Số liệu đo thực tế>"
```
*Tự động tìm kiếm task hoặc tạo mới, gán người phụ trách, gắn nhãn xanh [Đạt chuẩn], chuyển stage Hoàn tất và ghi số liệu vào Chatter Odoo.*

---

## 2. Cơ Chế Chống Gian Lận & Cắm Cờ Bất Thường (Anti-Fraud Flagging)
Khi phát hiện nhân viên trả lời bừa, số liệu sai chuẩn F&B, báo vội (speed-run), hoặc nghi vấn gian lận:
```bash
odoo_cli flag_anomaly "<Chi nhánh hoặc Task ID>" "<Tiêu đề việc>" "<Tên nhân sự>" "<Lý do cảnh báo>" "[Số liệu nghi vấn]"
```
*Lập tức chuyển State sang '02_changes_requested' (Cần đối soát), cắm sao đỏ ưu tiên (Priority 1), gắn tag đỏ 'Nghi vấn báo ảo' và gửi cảnh báo đỏ lên Chatter cho Cửa hàng trưởng/CEO.*

---

## 3. Xác Thực Số Liệu Chuẩn F&B (Golden Standards Verification)
Kiểm tra xem số liệu nhân viên gửi có nằm trong dải an toàn của Ming Coffee hay không:
```bash
odoo_cli verify_metrics "<loại thông số>" "<giá trị>"
```
*Các loại thông số hỗ trợ:*
- `tu_mat`: 2.0 ~ 5.0 °C (Tủ mát quầy bar / tủ sữa)
- `tu_dong`: -18.0 ~ -14.0 °C (Tủ đông đá / nguyên liệu)
- `noi_hoi`: 1.1 ~ 1.3 bar (Áp suất boiler máy pha)
- `chiet_xuat`: 8.5 ~ 9.5 bar (Áp suất pump chiết xuất)
- `shot_time`: 25.0 ~ 30.0 giây (Thời gian chiết xuất espresso)
- `shot_out`: 35.0 ~ 38.0 g (Trọng lượng nước cốt espresso từ 18g bột)

---

## 4. Onboarding Nhân Sự & Tự Động Tạo Tài Khoản
Khi nhân sự mới cung cấp thông tin:
```bash
odoo_cli onboard_employee "<Họ tên>" "<Số điện thoại>" "<Email>" "<Chi nhánh>" "<Lịch làm / Ca>"
```

---

## 5. Tra Cứu Task & Danh Sách
- Tra cứu công việc của 1 nhân viên cụ thể:
  `odoo_cli get_staff_tasks "<Tên hoặc SĐT nhân viên>"`
- Tra cứu toàn bộ việc của chi nhánh:
  `odoo_cli get_tasks "<Chi nhánh>"`
- Danh sách chi nhánh:
  `odoo_cli list_branches`

---

## 6. Ghi Nhận Khen Thưởng & Tuyên Dương Nhân Sự Vào Odoo
Khi CEO hoặc Cửa hàng trưởng khen ngợi, tuyên dương hoặc ghi nhận điểm cộng cho nhân viên:
```bash
odoo_cli add_recognition "<Tên hoặc SĐT nhân sự>" "<Nội dung khen ngợi / hành động tử tế>" "[Phân loại]"
```
*Lưu ý: Nếu nhân sự chưa có trên hệ thống Odoo, CLI sẽ trả về status "error" với thông báo không tìm thấy. AI KHÔNG ĐƯỢC bịa đặt là đã cập nhật, mà phải báo thật là chưa có hồ sơ và hướng dẫn cung cấp thông tin để tạo hồ sơ.*

---

## 7. Kiểm Soát Tuân Thủ Vòng Lặp Kín & Ma Trận Leo Thang (Closed-Loop SLA)
- Kiểm tra trạng thái hoàn thành checklist ca hôm nay:
  `odoo_cli check_shift_compliance "<Chi nhánh>" "<open / close>"`
- Kích hoạt ma trận leo thang khi quá hạn:
  `odoo_cli escalate_shift "<Chi nhánh>" "<open / close>" "<level: 1|2|3>" "<Lý do trễ hạn>"`


---

## 9. Thăm Dò Nhịp Đập Nhân Sự Hàng Ngày (Daily HR Pulse - 14:30)
Chủ động lấy câu hỏi văn hóa/thăm dò nhịp đập nhân sự theo đúng thứ trong tuần để đăng **DUY NHẤT** vào nhóm Zalo **"MING-Nơi chốn thứ 2"** (`6214157677241296400`). **TUYỆT ĐỐI KHÔNG** gửi dạng tin nhắn này vào các nhóm chi nhánh khác:
```bash
odoo_cli send_daily_hr_pulse "<Chi nhánh>"
```
*Tự động xoay vòng 5 trục khảo sát theo ngày trong tuần:*
- **Thứ 2 (Trục A):** Công bằng & minh bạch (Lịch ca tuần mới).
- **Thứ 3 (Trục B):** Hành xử & lắng nghe (Phối hợp giờ cao điểm ca trưa).
- **Thứ 4 (Trục D):** Kèm cặp & đào tạo (Hỗ trợ bạn mới bỡ ngỡ máy móc).
- **Thứ 5 (Trục C):** Làm gương & chú tâm (Khơi gợi lời khen/sự chú tâm).
- **Thứ 6 (Trục E):** Tương trợ đồng đội (Chuẩn bị tinh thần cuối tuần đông khách).
- **Thứ 7 & CN (Trục T):** Cảm nhận chung & Gắn kết (Lời cảm ơn tuần làm việc).

---

## 4. Quét Giám Sát Ca & Kích Hoạt Leo Thang CHT (Watchdog Escalation)
Tự động quét toàn bộ 6 chi nhánh xem cửa hàng nào chưa nộp checklist và sinh cảnh báo cho CHT:
```bash
odoo_cli escalate_missing_shifts [open|close]
```
*Tự động cắm cờ Leo thang Level 2 lên Odoo và trả về thông điệp cảnh báo cá nhân hóa cho từng Quản lý (CHT).*

---

## 5. Báo Cáo Flash Tức Thì Dành Cho CEO (Executive Flash Report)
Tạo tóm tắt ngắn gọn 5-6 dòng gửi riêng cho CEO Dương Vương Minh qua Zalo cá nhân:
```bash
odoo_cli get_ceo_executive_flash_report [open|close]
```
*Tổng hợp nhanh: Tỷ lệ hoàn tất của 6 chi nhánh, nhiệt độ tủ mát (Min/Max so với chuẩn 2-4°C), áp suất máy pha (so với chuẩn 1.1-1.2 bar), cảnh báo trễ hạn và chốt két.*

---

## 6. Ghi Nhận Checklist Trực Tiếp Từ Hội Thoại Zalo (NLP Quick Check-in)
Khi nhân sự báo cáo bằng lời nhắn ngắn trong nhóm Zalo hoặc chat riêng:
```bash
odoo_cli record_shift_survey "<Chi nhánh>" "<open|close>" "<Họ tên>" "<Nhiệt độ tủ mát>" "<Áp suất nồi hơi>" "<Tiền két>" "<Ghi chú>"
```
*Đồng thời lưu một bản ghi hoàn tất vào `survey.user_input` của Odoo Survey và đồng bộ task trên Odoo ERP.*

---

## 7. Giao Việc & Bổ Sung Nhiệm Vụ Phát Sinh Trong Ngày (Ad-hoc Tasks)
Khi CHT hoặc CEO giao việc đột xuất cho chi nhánh trong ngày:
```bash
odoo_cli add_adhoc_task "<Chi nhánh>" "<Tiêu đề việc>" "[Tên nhân sự]" "[Hạn chót]" "[Mức độ ưu tiên: 0/1]"
```
*Tạo task trên Odoo Project của chi nhánh đó, gắn tag đỏ 'Nhiệm vụ phát sinh' và tự động tính vào tiến độ ca.*

---

## 10. Quản Lý To-Do List Ngày & Đo Hiệu Suất Theo Tỷ Trọng (%)
- Tạo danh sách To-Do trong ngày (tổng `weight_pct` bắt buộc = 100):
  `odoo_cli todo_create_batch "<Zalo_UID>" '[{"title":"...","weight_pct":70},{"title":"...","weight_pct":30}]'`
- Xem danh sách To-Do hôm nay:
  `odoo_cli todo_list_today "<Zalo_UID>"`
- Chốt sổ cuối ngày (`status`: `done` | `cancelled` | `rescheduled`, nếu `rescheduled` thêm `"days": 1` hoặc `2`):
  `odoo_cli todo_close_day "<Zalo_UID>" '[{"index":1,"status":"done"},{"index":2,"status":"rescheduled","days":1}]'`
- Xem bảng tổng hợp hiệu suất tháng:
  `odoo_cli todo_monthly_score "[MM/YYYY]"`

- Ghi bình luận / yêu cầu hỗ trợ của nhân sự lên Chatter của Task:
  `odoo_cli comment_task <task_id> "<Tên NV>" "<Nội dung>"`

- Báo cáo sự cố / yêu cầu hỗ trợ ERP hoặc AI lên nhóm AI CORE TEAM - MING & giao Task 48h cho Hồng Hoàng:
  `odoo_cli escalate_ai_it_support "<Tên người gửi>" "<Nguồn>" "<Nội dung>"`
