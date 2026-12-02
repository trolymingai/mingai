#!/usr/bin/env python3
"""
Every 1 minute:
1. Auto-subscribe Vương Minh (29635), Lê Quang Cường (29646), Hồng Hoàng (29651)
   as followers on any newly created Odoo project.task.
2. Detect any task state/stage changes on Odoo and notify all 3 leaders via 1-1 Zalo DM.
"""
import json
import os
import sys
import xmlrpc.client

sys.path.insert(0, "/opt/goclaw/scripts")
from autonomous_action_watchdog import send_zalo_message

ODOO_URL = "https://erp.mingcoffeemore.com"
ODOO_DB = "odoo_minghouse"
ODOO_UID = 2
ODOO_KEY = "1362a613017363da65d6cbb7b3c831fa68a7a71e"

LEADER_PARTNERS = [29635, 29646, 29651]
LEADER_ZALO_UIDS = [
    "3322195382887364919",  # Vương Minh
    "4389254476838983876",  # Lê Quang Cường
    "131714954850459646",   # Hồng Hoàng
]
STATE_FILE = "/opt/goclaw/scripts/cache/odoo_task_state_snapshot.json"

STATE_LABELS = {
    "01_in_progress": "Đang thực hiện",
    "02_changes_requested": "Cần chỉnh sửa",
    "03_approved": "Đã duyệt",
    "1_done": "Hoàn tất",
    "1_canceled": "Đã hủy",
}

def main():
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    common = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/common", allow_none=True)
    models = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object", allow_none=True)

    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_KEY,
        "project.task", "search_read",
        [[["active", "=", True]]],
        {"fields": ["id", "name", "state", "stage_id", "user_ids", "message_partner_ids"]}
    )

    is_init = not os.path.exists(STATE_FILE)
    prev = {}
    if not is_init:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            prev = json.load(f)

    curr = {}
    for t in tasks:
        tid_str = str(t["id"])
        st = t.get("state") or ""
        stg = t["stage_id"][1] if t.get("stage_id") else ""
        curr[tid_str] = {"state": st, "stage": stg}

        if is_init:
            continue

        # 1. New task -> auto-add 3 leaders as followers
        if tid_str not in prev:
            existing_partners = set(t.get("message_partner_ids") or [])
            missing = [pid for pid in LEADER_PARTNERS if pid not in existing_partners]
            if missing:
                try:
                    models.execute_kw(
                        ODOO_DB, ODOO_UID, ODOO_KEY,
                        "project.task", "message_subscribe",
                        [[t["id"]]],
                        {"partner_ids": missing}
                    )
                    print(f"[Follower] Added {missing} to new Task #{t['id']}")
                except Exception as e:
                    print(f"[Follower Error] Task #{t['id']}: {e}")
            continue

        # 2. State/Stage changed -> notify all 3 leaders via 1-1 DM
        old_st = prev[tid_str].get("state", "")
        old_stg = prev[tid_str].get("stage", "")
        if st != old_st or stg != old_stg:
            st_vn = STATE_LABELS.get(st, st)
            old_vn = STATE_LABELS.get(old_st, old_st)
            msg = (
                f"🔄 [CẬP NHẬT TASK #{t['id']}]\n"
                f"• Việc: {t['name']}\n"
                f"• Trạng thái: {old_vn} ➔ {st_vn} ({stg})"
            )
            for uid in LEADER_ZALO_UIDS:
                send_zalo_message(uid, msg)
            print(f"[Notify] Task #{t['id']} {old_st}->{st}")

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(curr, f, ensure_ascii=False)
    if is_init:
        print(f"Initialized baseline snapshot with {len(curr)} tasks.")

if __name__ == "__main__":
    main()
