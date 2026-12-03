#!/usr/bin/env python3
"""
Every Sunday 07:00 VN (01:00 CET): Summarize weekly issues from ceo_private_issues.md
and send a private 1-1 executive brief with practical Ming-context solutions to Anh Minh CEO.
"""
import datetime
import os
import sys

sys.path.insert(0, "/opt/goclaw/scripts")
from autonomous_action_watchdog import send_zalo_message

CEO_UID = "3322195382887364919"
ISSUES_FILE = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/company_kb/ceo_private_issues.md"

def main():
    if not os.path.exists(ISSUES_FILE):
        return
    with open(ISSUES_FILE, "r", encoding="utf-8") as f:
        lines = [l.strip() for l in f.readlines() if l.strip().startswith("- **[")]

    if not lines:
        return

    recent = "\n".join(lines[-15:])
    now_vn = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)).strftime("%d/%m/%Y")
    msg = (
        f"📋 [BÁO CÁO KÍN CUỐI TUẦN DÀNH RIÊNG ANH MINH - {now_vn}]\n\n"
        f"Dạ em tổng hợp các sự vụ/vấn đề nội bộ đã âm thầm ghi nhận trong tuần từ nhóm MING|Quản lý:\n\n"
        f"{recent}\n\n"
        f"💡 Đề xuất hướng xử lý thực tế:\n"
        f"1. Đối với sự cố thiếu nhân sự ca sáng / giao hàng (như Goo A2): Rà soát lại khung giờ cao điểm 07:00–10:00 để điều phối chéo 1 nhân sự part-time hỗ trợ pha chế & giao hàng, đảm bảo các bạn kịp ăn sáng giữ sức khỏe.\n"
        f"2. Hẹn trao đổi 1-1 nhanh với CHT phụ trách (VD: Ngô Ngọc) để tháo gỡ điểm nghẽn xếp lịch ca ngay đầu tuần.\n\n"
        f"✨ Tự do, Gắn kết, Hiệu suất."
    )
    ok = send_zalo_message(CEO_UID, msg)
    print("SUNDAY_BRIEF_SENT:", ok)

if __name__ == "__main__":
    main()
