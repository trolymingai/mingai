#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
end_of_day_task_enforcer.py
Hệ thống Quản trị Khép kín Nhắc việc Cuối ngày & Nghiệm thu 2 Chiều (Closed-Loop Task Enforcer)
Phát triển theo yêu cầu chuẩn hóa từ Anh Minh (23/11/2026):

MẮT XÍCH 1: Lên lịch & Khởi tạo Task/Checklist trên Odoo ERP.
MẮT XÍCH 2: Gửi nhắc nhở 1-1 đúng giờ + Báo cáo bằng chứng nhắc việc về cho Anh Minh & Nhóm.
MẮT XÍCH 3: Lắng nghe phản hồi nghiệm thu 2 chiều từ nhân sự (Zalo tin nhắn/ảnh hoặc Odoo) -> Tự động đóng [HOÀN TẤT] Task Odoo.
MẮT XÍCH 4: Đôn đốc lần 2 & Cảnh báo đỏ vượt cấp cho Anh Minh nếu quá hạn kết thúc ca mà chưa làm.
"""

import sys
import os
import json
import re
import time
import datetime
import subprocess
import xmlrpc.client
import websocket

# Cấu hình Odoo ERP
ODOO_URL = os.environ.get("ODOO_URL", "http://172.18.0.1:18070")
ODOO_DB = os.environ.get("ODOO_DB", "odoo_minghouse")
ODOO_UID = int(os.environ.get("ODOO_UID", "2"))
ODOO_API_KEY = os.environ.get("ODOO_API_KEY", "1362a613017363da65d6cbb7b3c831fa68a7a71e")

# Cấu hình Gateway Zalo
GATEWAY_WS = "ws://127.0.0.1:18790/ws"
GATEWAY_TOKEN = "eae9134b7b6014847a75303456605872"

# Danh tính & Kênh liên lạc
CEO_UID = "3322195382887364919"  # Anh Dương Vương Minh
CONFIG_FILE = "/opt/goclaw/end_of_day_reminders.json"

DEFAULT_REMINDERS = [
    {
        "id": "eod_hieu_shopee",
        "task_name": "Kiểm tra đơn hàng trên Shopee trước khi ra về",
        "staff_name": "Hiếu",
        "staff_full_name": "Phạm Thị Hiếu",
        "staff_uid": "3951994559754200053",
        "odoo_user_id": 75,
        "group_id": "5450125342991836303", # Nhóm BẾP|Bán hàng
        "remind_time": "21:30",            # 21:30 hàng ngày
        "escalation_time": "22:15",        # 22:15 cảnh báo quá hạn
        "active": True,
        "last_run_date": "",
        "reminded_today": False,
        "remind_count": 0,
        "remind_timestamp": "",
        "completed_today": False,
        "completion_proof": "",
        "completion_timestamp": "",
        "escalated_today": False,
        "odoo_task_id": None
    }
]

def get_vn_time():
    vn_tz = datetime.timezone(datetime.timedelta(hours=7))
    return datetime.datetime.now(vn_tz)

def send_zalo_message(to, text):
    """Gửi tin nhắn Zalo qua GoClaw WebSocket Gateway"""
    try:
        ws = websocket.create_connection(GATEWAY_WS, timeout=10)
        connect_req = {
            "type": "req",
            "id": "auth",
            "method": "connect",
            "params": {"token": GATEWAY_TOKEN, "user_id": "system"}
        }
        ws.send(json.dumps(connect_req))
        ws.recv()

        send_req = {
            "type": "req",
            "id": f"msg_{int(time.time() * 1000)}",
            "method": "send",
            "params": {
                "channel": "zalo-ming-ai",
                "to": str(to),
                "message": text
            }
        }
        ws.send(json.dumps(send_req))
        res = ws.recv()
        ws.close()
        return True
    except Exception as e:
        print(f"Lỗi gửi tin Zalo tới {to}: {e}")
        return False

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return DEFAULT_REMINDERS
    return DEFAULT_REMINDERS

def save_config(data):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def sync_or_create_odoo_task(rem, today_str):
    """Đảm bảo Task Odoo tồn tại cho ngày hôm nay"""
    try:
        models = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object", allow_none=True)
        task_name = f"[Checklist Cuối Ngày] {rem['task_name']} ({today_str})"
        
        # Tìm xem hôm nay đã có task này chưa
        existing = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            'project.task', 'search_read',
            [[('name', '=', task_name), ('project_id', '=', 1)]],
            {'fields': ['id', 'state', 'stage_id'], 'limit': 1}
        )
        if existing:
            rem["odoo_task_id"] = existing[0]['id']
            # Nếu trên Odoo người dùng đã bấm Done thì cập nhật luôn
            if existing[0].get('state') == '1_done':
                rem["completed_today"] = True
                rem["completion_proof"] = "Được nhân sự đánh dấu Hoàn tất trực tiếp trên Odoo ERP"
            return existing[0]['id']

        # Nếu chưa có thì tạo mới Task trên Odoo
        vals = {
            'name': task_name,
            'project_id': 1, # Vận Hành - Toàn Hệ Thống (Chung)
            'user_ids': [(4, rem['odoo_user_id'])],
            'description': f"<p>Nhiệm vụ cuối ngày do Anh Minh giao.<br/>Nhân sự phụ trách: <b>{rem['staff_full_name']}</b>.<br/>Quy định: Kiểm tra và xác nhận hoàn tất trước khi ra về.</p>",
            'date_deadline': f"{today_str} 22:00:00",
            'state': '01_in_progress'
        }
        task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'create', [vals])
        rem["odoo_task_id"] = task_id
        print(f"Đã tạo Task Odoo ID {task_id} cho {rem['staff_name']}: {task_name}")
        return task_id
    except Exception as e:
        print(f"Lỗi kết nối Odoo sync task: {e}")
        return None

def complete_odoo_task(task_id):
    """Đánh dấu Task Odoo hoàn tất (state = 1_done)"""
    if not task_id:
        return False
    try:
        models = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object", allow_none=True)
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            'project.task', 'write',
            [[task_id], {'stage_id': 6, 'state': '1_done'}]
        )
        print(f"Đã đóng Task Odoo ID {task_id} thành trạng thái 1_done [HOÀN TẤT]")
        return True
    except Exception as e:
        print(f"Lỗi đóng Task Odoo: {e}")
        return False

def check_staff_confirmation(staff_uid, staff_name, group_id, since_time_str):
    """Quét PostgreSQL kiểm tra xem nhân sự có gửi tin nhắn xác nhận Đã Xong hoặc gửi ảnh không"""
    cmd = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        f"""SELECT json_build_object(
            'content', m->>'content',
            'created_at', m->>'created_at'
           )::text
           FROM sessions s, jsonb_array_elements(s.messages) as m 
           WHERE (m->>'created_at')::timestamptz > ('{since_time_str}' || '+07')::timestamptz
             AND m->>'role' = 'user'
             AND (s.user_id = '{staff_uid}' OR (s.session_key LIKE '%{group_id}%' AND m->>'content' ILIKE '%{staff_name}%'))
           ORDER BY (m->>'created_at')::timestamptz DESC LIMIT 5;"""
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip():
        for line in res.stdout.strip().split('\n'):
            if not line.strip():
                continue
            try:
                obj = json.loads(line.strip())
                text = obj.get("content", "")
                lower = text.lower()
                
                # Bắt các từ khóa xác nhận hoàn thành
                has_completed = any(kw in lower for kw in [
                    "xong rồi", "đã xong", "xong ạ", "em làm xong", "em check xong", 
                    "check xong rồi", "hoàn thành", "ok rồi", "xong roi", "check roi",
                    "da check", "dạ xong", "em gửi ạ"
                ])
                # Hoặc nhân sự gửi ảnh nghiệm thu
                if "<media:image>" in text or "[hình ảnh]" in lower:
                    has_completed = True

                if has_completed:
                    return True, text
            except Exception:
                continue
    return False, ""

def run_enforcer():
    now_vn = get_vn_time()
    today_str = now_vn.strftime('%Y-%m-%d')
    now_hm = now_vn.strftime('%H:%M')
    now_str = now_vn.strftime('%Y-%m-%d %H:%M:%S')

    reminders = load_config()
    changed = False

    for rem in reminders:
        if not rem.get("active", True):
            continue

        # Reset dữ liệu nếu sang ngày mới
        if rem.get("last_run_date") != today_str:
            rem["last_run_date"] = today_str
            rem["reminded_today"] = False
            rem["remind_count"] = 0
            rem["remind_timestamp"] = ""
            rem["completed_today"] = False
            rem["completion_proof"] = ""
            rem["completion_timestamp"] = ""
            rem["escalated_today"] = False
            rem["odoo_task_id"] = None
            changed = True

        # Đảm bảo Task trên Odoo đã được khởi tạo
        if not rem.get("odoo_task_id"):
            sync_or_create_odoo_task(rem, today_str)
            changed = True

        task_name = rem["task_name"]
        staff_name = rem["staff_name"]
        staff_uid = rem["staff_uid"]
        group_id = rem["group_id"]
        remind_time = rem["remind_time"]
        escalation_time = rem.get("escalation_time", "22:15")

        # ----------------------------------------------------------------------
        # MẮT XÍCH 2: KÍCH HOẠT NHẮC VIỆC ĐÚNG GIỜ + BÁO CÁO BẰNG CHỨNG CHO CEO
        # ----------------------------------------------------------------------
        if now_hm >= remind_time and not rem.get("reminded_today"):
            # 1. Nhắn riêng 1-1 cho nhân sự
            dm_text = (
                f"🔔 [NHẮC VIỆC CUỐI NGÀY - TỪ ANH MINH CEO]\n\n"
                f"Chào bạn {staff_name}!\n"
                f"Đã đến giờ cuối ca, bạn nhớ thực hiện hạng mục quan trọng này trước khi ra về nhé:\n"
                f"👉 \"{task_name}\"\n\n"
                f"Sau khi kiểm tra xong, bạn chỉ cần nhắn \"Đã xong\" (kèm ảnh chụp màn hình nếu có) vào tin nhắn này để hệ thống ghi nhận hoàn tất và báo cáo lại Anh Minh nha! ✨\n\n"
                f"✨ Tự do, Gắn kết, Hiệu suất."
            )
            send_zalo_message(staff_uid, dm_text)

            # 2. Báo cáo bằng chứng nhắc việc về cho Anh Minh & Nhóm (Proof of Reminder)
            proof_report = (
                f"⏱️ [BÁO CÁO NHẮC VIỆC CUỐI NGÀY]\n\n"
                f"Dạ em báo Anh Minh:\n"
                f"Hệ thống vừa gửi tin nhắn riêng 1-1 đôn đốc bạn @{staff_name} thực hiện:\n"
                f"👉 \"{task_name}\" vào lúc {now_hm}.\n\n"
                f"Hệ thống đang theo dõi và sẽ báo cáo nghiệm thu ngay khi bạn {staff_name} hoàn tất ạ! ✨"
            )
            if group_id:
                send_zalo_message(group_id, proof_report)
            send_zalo_message(CEO_UID, proof_report)

            rem["reminded_today"] = True
            rem["remind_count"] = 1
            rem["remind_timestamp"] = now_str
            changed = True
            print(f"[{now_str}] ĐÃ GỬI NHẮC VIỆC 1-1 TỚI {staff_name} VÀ BÁO CÁO BẰNG CHỨNG TỚI CEO ANH MINH")

        # ----------------------------------------------------------------------
        # MẮT XÍCH 3: LẮNG NGHE PHẢN HỒI NGHIỆM THU 2 CHIỀU (VERIFICATION)
        # ----------------------------------------------------------------------
        if rem.get("reminded_today") and not rem.get("completed_today"):
            has_done, proof = check_staff_confirmation(staff_uid, staff_name, group_id, rem["remind_timestamp"])
            if has_done:
                rem["completed_today"] = True
                rem["completion_proof"] = proof
                rem["completion_timestamp"] = now_str
                changed = True

                # Đóng task trên Odoo ERP
                complete_odoo_task(rem.get("odoo_task_id"))

                # Gửi lời cảm ơn tới nhân sự
                thank_text = (
                    f"🎉 Cảm ơn bạn {staff_name}!\n"
                    f"Troly Ming đã ghi nhận bạn hoàn tất công việc: \"{task_name}\" và đã báo cáo cho Anh Minh rồi nhé!\n"
                    f"Chúc bạn tan ca vui vẻ và có buổi tối thật ngon giấc! ✨"
                )
                send_zalo_message(staff_uid, thank_text)

                # Báo cáo nghiệm thu hoàn tất cho Anh Minh
                clean_proof = re.sub(r'\[.*?\]', '', proof).strip()
                if "<media:image>" in clean_proof:
                    clean_proof = "Đã gửi ảnh nghiệm thu"

                ceo_done_report = (
                    f"📊 [BÁO CÁO NGHIỆM THU HOÀN TẤT] @Vương Minh\n\n"
                    f"Dạ em báo Anh Minh:\n"
                    f"Bạn @{staff_name} đã xác nhận hoàn thành chỉ đạo: \"{task_name}\" vào lúc {now_hm}!\n"
                    f"📌 Minh chứng nghiệm thu: \"{clean_proof}\"\n"
                    f"✅ Task trên hệ thống Odoo ERP đã được đánh dấu [HOÀN TẤT].\n\n"
                    f"✨ Tự do, Gắn kết, Hiệu suất."
                )
                if group_id:
                    send_zalo_message(group_id, ceo_done_report)
                send_zalo_message(CEO_UID, ceo_done_report)
                print(f"[{now_str}] NHÂN SỰ {staff_name} ĐÃ XÁC NHẬN HOÀN TẤT -> ĐÃ BÁO CÁO CEO & ĐÓNG TASK ODOO")

            else:
                # ------------------------------------------------------------------
                # MẮT XÍCH 4: ĐÔN ĐỐC LẦN 2 & CẢNH BÁO QUÁ HẠN (ESCALATION)
                # ------------------------------------------------------------------
                remind_dt = datetime.datetime.strptime(rem["remind_timestamp"], '%Y-%m-%d %H:%M:%S')
                diff_minutes = (now_vn.replace(tzinfo=None) - remind_dt).total_seconds() / 60

                # Đôn đốc lần 2 sau 20 phút nếu chưa phản hồi
                if diff_minutes >= 20 and rem.get("remind_count") == 1:
                    dm_remind2 = (
                        f"⏰ [ĐÔN ĐỐC TIẾN ĐỘ LẦN 2]\n"
                        f"Bạn {staff_name} ơi, sắp kết thúc ca rồi, bạn đã kiểm tra đơn Shopee xong chưa ạ?\n"
                        f"Bạn nhớ nhắn tin \"Đã xong\" để Troly Ming kịp báo cáo lại Anh Minh trước khi bạn ra về nha! ✨"
                    )
                    send_zalo_message(staff_uid, dm_remind2)
                    rem["remind_count"] = 2
                    changed = True
                    print(f"[{now_str}] Đã đôn đốc lần 2 tới {staff_name}")

                # Cảnh báo quá hạn nếu đến giờ escalation (ví dụ 22:15) mà vẫn chưa làm
                if now_hm >= escalation_time and not rem.get("escalated_today"):
                    overdue_alert = (
                        f"⚠️ [CẢNH BÁO QUÁ HẠN CUỐI NGÀY] @Vương Minh\n\n"
                        f"Dạ em báo Anh Minh và Quản lý phụ trách:\n"
                        f"Đã quá giờ kết thúc ca ({now_hm}) nhưng bạn @{staff_name} vẫn CHƯA xác nhận hoàn tất nhiệm vụ:\n"
                        f"👉 \"{task_name}\"\n\n"
                        f"Hệ thống đã gửi đôn đốc 2 lần nhưng chưa nhận được phản hồi nghiệm thu. Kính đề nghị Quản lý kiểm tra và liên hệ trực tiếp với nhân sự ạ!"
                    )
                    if group_id:
                        send_zalo_message(group_id, overdue_alert)
                    send_zalo_message(CEO_UID, overdue_alert)
                    rem["escalated_today"] = True
                    changed = True
                    print(f"[{now_str}] ĐÃ PHÁT CẢNH BÁO ĐỎ QUÁ HẠN CHO CEO ANH MINH!")

    if changed:
        save_config(reminders)

if __name__ == '__main__':
    run_enforcer()
