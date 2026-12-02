#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys

sys.path.insert(0, "/opt/goclaw/scripts")
from autonomous_action_watchdog import send_zalo_message

PILOT_USERS = [
    {"uid": "3322195382887364919", "name": "Anh Minh"},
    {"uid": "2286546296357169558", "name": "Hoàng Ngọc"},
    {"uid": "800492525149003062", "name": "Nguyễn Thị Hồng Vân"},
    {"uid": "7832478623954621343", "name": "Trang Tran"},
    {"uid": "5428716344187981947", "name": "Huỳnh Nguyệt"},
    {"uid": "131714954850459646", "name": "Hồng Hoàng"},
    {"uid": "4218136593749622436", "name": "Anh Luyện"},
]

def run_morning():
    for u in PILOT_USERS:
        msg = (
            f"☀️ Chào {u['name']} buổi sáng!\n"
            "Mình dành 15 phút liệt kê To-do list hôm nay kèm tỷ trọng % cho từng việc (tổng 100%, việc chính tỷ trọng cao hơn) nhé.\n"
            "Ví dụ: 1. Chốt kế hoạch 70%, 2. Họp team 20%, 3. Duyệt bài 10%\n"
            "Nhắn lại cho Ming để đồng bộ lên Odoo ngay ạ!"
        )
        ok = send_zalo_message(u["uid"], msg)
        print(f"[08:00] Sent to {u['name']} ({u['uid']}): {ok}")

def run_evening():
    for u in PILOT_USERS:
        out = subprocess.check_output(
            ["docker", "exec", "goclaw-goclaw-1", "python3", "/app/workspace/odoo_cli.py", "todo_list_today", u["uid"]],
            text=True
        )
        data = json.loads(out)
        items = data.get("items", [])
        pending = [it for it in items if it.get("status") == "pending"]
        if not pending:
            continue
        lines = [f"• {it['index']}. [{it['weight_pct']}%] {it['title']}" for it in pending]
        msg = (
            f"🕔 17:00 rồi {u['name']} ơi, mình cùng chốt To-do hôm nay nhé:\n"
            + "\n".join(lines) + "\n\n"
            "Nhắn gọn cho Ming biết việc nào đã Xong, việc nào chưa xong thì chọn Đóng luôn hay Dời sang ngày mai/mốt để Ming tính % Hiệu suất ngày nha!"
        )
        ok = send_zalo_message(u["uid"], msg)
        print(f"[17:00] Sent to {u['name']} ({u['uid']}): {ok}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["morning", "evening"], required=True)
    args = parser.parse_args()
    if args.mode == "morning":
        run_morning()
    else:
        run_evening()
