
def extract_group_and_instruction(content, target_name=None):
    text = content
    group_name = "nhóm chung"
    
    # 1. Trích xuất tên nhóm nếu có
    m_grp = re.search(r'\[Nhóm:\s*([^|\]\n]+)', text)
    if m_grp:
        group_name = m_grp.group(1).strip()
        
    # 2. Cắt bỏ context trước đó nếu có [Your current message]
    if "[Your current message]" in text:
        text = text.split("[Your current message]")[-1].strip()
        
    # 3. Cắt bỏ prefix header [Nhóm: ... | Người gửi: ...]
    text = re.sub(r'\[[^\]]+\]', '', text).strip()
    
    # 4. Loại bỏ tag bot và tag nhân sự
    text = re.sub(r'@\s*(?:troly ming|trợ lý ming|ming)\b', '', text, flags=re.IGNORECASE)
    if target_name:
        text = re.sub(rf'@\s*{re.escape(target_name)}\b', '', text, flags=re.IGNORECASE)
        
    clean_instruction = re.sub(r'^\s*[,.:;/-]+\s*', '', text.strip()).strip()
    return group_name, clean_instruction


def create_odoo_directive_task(task_name, staff_name, target_uid, instruction, group_id):
    try:
        models = get_odoo_models()
        today_str = datetime.date.today().strftime('%Y-%m-%d')
        # Tìm Odoo user id
        user_ids = []
        clean_name = staff_name.strip().lower()
        users = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'res.users', 'search_read', [
            ['|', ('name', 'ilike', clean_name), ('login', 'ilike', clean_name)]
        ], {'fields': ['id', 'name'], 'limit': 1})
        if users:
            user_ids = [(6, 0, [users[0]['id']])]

        vals = {
            'name': f"[Checklist Cuối Ngày] {task_name} ({today_str})",
            'project_id': 1,
            'user_ids': user_ids,
            'stage_id': 1,
            'state': '01_in_progress',
            'date_deadline': f"{today_str} 21:30:00",
            'description': f"<p>Chỉ đạo từ Anh Minh: <b>{instruction}</b></p>"
        }
        task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'create', [vals])
        
        # Thêm vào end_of_day_reminders.json để tự động giám sát đôn đốc
        cfg_path = '/opt/goclaw/end_of_day_reminders.json'
        try:
            with open(cfg_path, 'r', encoding='utf-8') as cf:
                rems = json.load(cf)
        except Exception:
            rems = []
        
        rems.append({
            'id': f"eod_{clean_name}_{task_id}",
            'task_name': task_name,
            'staff_name': staff_name,
            'staff_full_name': staff_name,
            'staff_uid': target_uid,
            'odoo_user_id': users[0]['id'] if users else None,
            'group_id': group_id,
            'remind_time': '21:30',
            'escalation_time': '22:15',
            'active': True,
            'last_run_date': today_str,
            'reminded_today': True,
            'remind_count': 1,
            'remind_timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'completed_today': False,
            'completion_proof': '',
            'completion_timestamp': '',
            'escalated_today': False,
            'odoo_task_id': task_id
        })
        with open(cfg_path, 'w', encoding='utf-8') as cf:
            json.dump(rems, cf, ensure_ascii=False, indent=2)

        return task_id
    except Exception as e:
        print(f"Lỗi tạo Odoo task cho chỉ đạo: {e}")
        return None

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
autonomous_action_watchdog.py
Hệ thống Giám sát & Cưỡng chế Thực thi Tự động (Zero-Failure Action Enforcer).

Nhiệm vụ cốt lõi:
1. THEO DÕI CHỈ ĐẠO TRỰC TIẾP TỪ ANH MINH CEO (ACTIVE DIRECTIVE TRACKER):
   - Nhận diện khi Anh Minh chỉ đạo một nhân sự cụ thể trong nhóm (Check in cửa hàng, Báo sự cố, Quản lý...).
   - Bắt đúng danh tính & Zalo UID của nhân sự đó (trong khung giờ -10 phút đến +5 phút của chỉ đạo).
   - Báo ngay cho Anh Minh biết Trợ lý đang nhắn riêng 1-1 cho ai.
   - Nhắn riêng 1-1 cho nhân sự đó kèm chỉ đạo cụ thể.
   - VÒNG LẶP ĐÔN ĐỐC: Đôn đốc mỗi 20 phút CHỈ TRONG GIỜ VẬN HÀNH (06:30 - 22:00).
   - KHUNG GIỜ YÊN TĨNH (QUIET HOURS 22:00 - 06:30): TẠM DỪNG TOÀN BỘ NHẮC NHỞ BAN ĐÊM để nhân viên nghỉ ngơi, không làm phiền!
   - Báo cáo kết quả hoàn tất về cho Anh Minh ngay khi nhân sự xác nhận / gửi ảnh ĐÃ XONG.

2. QUY TRÌNH NGHIỆM THU & ĐÓNG TASK 2 CHIỀU (HUMAN-IN-THE-LOOP TASK VERIFICATION):
   - Khi nhân sự báo "Đã xong task [ID]" -> Ming hỏi người giao việc/quản lý liên quan.
   - Khi quản lý nhắn "Xác nhận [ID]" hoặc "OK [ID]" -> Tự động đóng [HOÀN TẤT] trên Odoo ERP.
   - Thông báo cho cả 2 bên và báo cáo Anh Minh.

3. TỰ ĐỘNG BÙ ĐẮP TASK/CRON KHI CÓ HẸN GIỜ:
   - Tự động tạo Task Odoo chuẩn xác nếu có cam kết giờ hẹn.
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

ODOO_URL = "http://172.18.0.1:18070"
ODOO_DB = "odoo_minghouse"
ODOO_UID = 2
ODOO_API_KEY = "1362a613017363da65d6cbb7b3c831fa68a7a71e"

GATEWAY_WS = "ws://127.0.0.1:18790/ws"
GATEWAY_TOKEN = "eae9134b7b6014847a75303456605872"

CEO_UID = "3322195382887364919" # Anh Dương Vương Minh
INCIDENT_GROUP_ID = "2785144727994011019" # Ming|Báo sự cố
MANAGEMENT_GROUP_ID = "3848125694699364170" # MING|Quản lý
CHECKIN_GROUP_ID = "8819751389331099979" # Check in cửa hàng

PENDING_TASK_FILE = "/opt/goclaw/task_completion_pending.json"
DIRECTIVE_TRACKING_FILE = "/opt/goclaw/ceo_directive_tracking.json"

def is_quiet_hours(now_vn):
    """
    Khung giờ nghỉ ngơi ban đêm: Từ 22:00 đêm đến 06:30 sáng hôm sau.
    Trong khung giờ này:
    - TUYỆT ĐỐI TẠM DỪNG mọi hành động gửi tin nhắn tự động đôn đốc (cả 1-1 lẫn tag nhóm).
    - Giữ trạng thái pending an toàn để tiếp tục đôn đốc vào sáng hôm sau (07:00).
    """
    h = now_vn.hour
    m = now_vn.minute
    if h >= 22 or h < 6 or (h == 6 and m < 30):
        return True
    return False

def get_odoo_models():
    return xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object", allow_none=True)

def send_zalo_message(to, text):
    """Gửi tin nhắn Zalo qua GoClaw WebSocket Gateway bằng Python native"""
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

# ==============================================================================
# 1. QUẢN LÝ CHỈ ĐẠO TRỰC TIẾP CỦA CEO ANH MINH
# ==============================================================================

def load_directives():
    if os.path.exists(DIRECTIVE_TRACKING_FILE):
        try:
            with open(DIRECTIVE_TRACKING_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_directives(data):
    with open(DIRECTIVE_TRACKING_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_zalo_contacts_map():
    cmd = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        "SELECT display_name, sender_id FROM channel_contacts WHERE sender_id != '';"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    contact_map = {}
    if res.returncode == 0 and res.stdout.strip():
        for line in res.stdout.strip().split('\n'):
            if '|' in line:
                name, sid = line.split('|', 1)
                clean_name = name.strip().lower()
                clean_sid = sid.strip()
                # TUYỆT ĐỐI KHÔNG ĐƯA ANH MINH HOẶC BOT VÀO DANH SÁCH NHÂN SỰ NHẬN TASK
                if clean_sid == CEO_UID or "vương minh" in clean_name or "troly" in clean_name or "quản gia" in clean_name or "ming" == clean_name:
                    continue
                contact_map[clean_name] = clean_sid
    return contact_map

def find_target_sender_id(target_name, contact_map):
    t_clean = target_name.strip().lower()
    if t_clean in contact_map:
        return contact_map[t_clean]
    for name, sid in contact_map.items():
        if t_clean in name or name in t_clean:
            return sid
    return None

def check_and_track_ceo_directives(now_vn, now_str):
    directives = load_directives()
    contact_map = get_zalo_contacts_map()

    # 1. Quét tin nhắn của Anh Minh trong 120 phút gần nhất (dùng json_build_object)
    cmd = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        """SELECT json_build_object(
            'session_key', s.session_key, 
            'session_id', s.id, 
            'content', m->>'content', 
            'created_at', m->>'created_at'
           )::text
           FROM sessions s, jsonb_array_elements(s.messages) as m 
           WHERE (m->>'created_at')::timestamptz > NOW() - INTERVAL '120 minutes' 
             AND m->>'role' = 'user'
             AND m->>'content' ILIKE '%Vương Minh%'
           ORDER BY (m->>'created_at')::timestamptz DESC LIMIT 10;"""
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip():
        for line in res.stdout.strip().split('\n'):
            if not line.strip():
                continue
            try:
                obj = json.loads(line.strip())
            except Exception:
                continue

            content = obj.get("content", "")
            session_key = obj.get("session_key", "")
            session_id = obj.get("session_id", "")
            msg_time = obj.get("created_at", "")

            # CHỈ XÉT NGƯỜI GỬI CỦA TIN NHẮN HIỆN TẠI (KHÔNG LẤY TỪ CONTEXT LỊCH SỬ)
            current_msg = content
            if "[Your current message]" in content:
                current_msg = content.split("[Your current message]")[-1]

            is_sent_by_ceo = False
            m_sender = re.search(r'\[(?:.*?Người gửi:\s*)([^\]|]+)', current_msg)
            if m_sender and "vương minh" in m_sender.group(1).lower():
                is_sent_by_ceo = True
            elif obj.get("user_id") == CEO_UID:
                is_sent_by_ceo = True

            # NẾU KHÔNG PHẢI DO ANH MINH GỬI -> BỎ QUA NGAY LẬP TỨC
            if not is_sent_by_ceo:
                continue

            lower = current_msg.lower()

            # Bỏ qua nếu chỉ là thiết lập rule cho bot
            bot_rule_phrases = [
                "vào lúc 6h", "không cần phản hồi", "không cần trả lời từng checkin",
                "cập nhật rule", "update rule", "rule này trong nhóm"
            ]
            if any(p in lower for p in bot_rule_phrases) and not any(f"@{name}" in lower for name in contact_map):
                continue

            # Nhận diện người được giao việc đích danh (@Name)
            tagged_staff_name = None
            tagged_staff_uid = None
            for name, uid in contact_map.items():
                if len(name) < 2:
                    continue
                pattern = rf'@\s*{re.escape(name)}\b'
                if re.search(pattern, lower):
                    tagged_staff_name = name.title()
                    tagged_staff_uid = uid
                    break

            if not tagged_staff_name:
                is_directive = any(kw in lower for kw in [
                    "mang", "dọn", "chuyển", "lau", "làm", "kiểm tra", "sửa", "thay", 
                    "kê lại", "cất", "xem lại", "đem", "chỉnh", "bỏ", "rửa", "quét", "test"
                ])
                if not is_directive:
                    continue

            group_name, instruction_text = extract_group_and_instruction(content, tagged_staff_name)
            
            group_id = None
            if ":group:" in session_key:
                group_id = session_key.split(":group:")[-1]

            directive_id = f"dir_{group_id}_{msg_time[:16].replace('-', '').replace(':', '').replace('T', '_')}"
            
            if directive_id not in directives:
                # Tìm đúng nhân sự tương tác tại thời điểm đó (từ msg_time - 10 phút đến + 5 phút)
                cmd_context = [
                    "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
                    "-t", "-A", "-c",
                    f"""SELECT json_build_object(
                        'content', m->>'content',
                        'created_at', m->>'created_at'
                       )::text
                       FROM sessions s, jsonb_array_elements(s.messages) as m 
                       WHERE s.id = '{session_id}'
                         AND (m->>'created_at')::timestamptz BETWEEN ('{msg_time}'::timestamptz - INTERVAL '10 minutes') AND ('{msg_time}'::timestamptz + INTERVAL '5 minutes')
                         AND m->>'role' = 'user'
                       ORDER BY (m->>'created_at')::timestamptz DESC;"""
                ]
                res_ctx = subprocess.run(cmd_context, capture_output=True, text=True)
                target_name = None
                
                if res_ctx.returncode == 0 and res_ctx.stdout.strip():
                    for ctx_line in res_ctx.stdout.strip().split('\n'):
                        if not ctx_line.strip():
                            continue
                        try:
                            ctx_obj = json.loads(ctx_line.strip())
                            ctx_text = ctx_obj.get("content", "")
                            m_sender = re.search(r'Người gửi:\s*([^\]\n]+)', ctx_text)
                            if m_sender:
                                s_name = m_sender.group(1).strip()
                                if s_name != "Vương Minh" and "trợ lý" not in s_name.lower():
                                    target_name = s_name
                                    break
                        except Exception:
                            continue

                if tagged_staff_name:
                    target_name = tagged_staff_name
                    target_uid = tagged_staff_uid

                if not target_name:
                    if "chậu" in lower:
                        target_name = "Phan Minh Triệu"
                    else:
                        print(f"[{now_str}] Bỏ qua directive {directive_id} vì không xác định được nhân sự đích danh.")
                        continue

                target_uid = find_target_sender_id(target_name, contact_map)
                if not target_uid:
                    print(f"[{now_str}] Bỏ qua directive {directive_id} vì không tìm thấy Zalo UID của {target_name}.")
                    continue

                if target_uid == CEO_UID or target_name in ["Vương Minh", "Dương Vương Minh", "Nhân sự phụ trách", None, ""]:
                    print(f"[{now_str}] BỎ QUA: Tuyệt đối không giao việc hay đôn đốc Anh Minh CEO ({target_name})!")
                    continue

                directives[directive_id] = {
                    "id": directive_id,
                    "session_id": session_id,
                    "group_id": group_id,
                    "ceo_instruction": instruction_text,
                    "target_name": target_name,
                    "target_uid": target_uid,
                    "created_at": now_str,
                    "directive_time": msg_time,
                    "last_reminded_at": now_str,
                    "remind_count": 1,
                    "status": "pending"
                }
                save_directives(directives)

                # Chỉ gửi tin ban đầu nếu không phải nửa đêm
                if not is_quiet_hours(now_vn):
                    if target_uid:
                        dm_msg = (
                            f"🔔 [CHỈ ĐẠO TRỰC TIẾP TỪ ANH MINH CEO]\n"
                            f"Chào bạn {target_name}!\n\n"
                            f"Tại nhóm {group_name}, Anh Minh vừa có chỉ đạo:\n"
                            f"👉 \"{instruction_text}\"\n\n"
                            f"Bạn vui lòng khẩn trương thực hiện ngay. Sau khi làm xong, bạn hãy chụp ảnh gửi lại vào tin nhắn này hoặc tag tên @Trợ lý Ming trong nhóm để mình xác nhận hoàn tất và báo cáo lại Anh Minh nhé! ✨\n\n"
                            f"✨ Tự do, Gắn kết, Hiệu suất."
                        )
                        send_zalo_message(target_uid, dm_msg)
                        print(f"[{now_str}] Đã gửi chỉ đạo 1-1 tới {target_name} ({target_uid})")

                    if group_id:
                        grp_msg = (
                            f"Dạ em báo Anh Minh: Em đã ghi nhận chỉ đạo và đang nhắn riêng 1-1 đôn đốc bạn {target_name} (@{target_name}) thực hiện việc: \"{instruction_text}\".\n\n"
                            f"Em sẽ theo dõi sát và báo cáo lại Anh Minh ngay khi bạn {target_name} hoàn tất ạ! ✨\n\n"
                            f"✨ Tự do, Gắn kết, Hiệu suất."
                        )
                        send_zalo_message(group_id, grp_msg)
                        print(f"[{now_str}] Đã báo cáo Anh Minh trong nhóm {group_id}")

    # 2. XỬ LÝ CÁC CHỈ ĐẠO ĐANG CHỜ (STATUS == 'PENDING')
    for d_id, d in list(directives.items()):
        if d.get("status") != "pending":
            continue

        # LOẠI BỎ NGAY LẬP TỨC CÁC CHỈ ĐẠO LỖI / GIẢ MẠO
        if d.get("target_name") in ["Vương Minh", "Dương Vương Minh", "Nhân sự phụ trách", None, ""] or d.get("target_uid") == CEO_UID or d.get("target_uid") == d.get("group_id"):
            print(f"[{now_str}] Xóa bỏ directive rác: {d_id}")
            del directives[d_id]
            save_directives(directives)
            continue

        target_name = d.get("target_name")
        target_uid = d.get("target_uid")
        group_id = d.get("group_id")
        instruction = d.get("ceo_instruction")
        session_id = d.get("session_id")
        dir_time = d.get("directive_time", "2026-11-22T00:00:00Z")

        # Kiểm tra xem chính nhân sự đó có gửi tin nhắn xác nhận hoàn tất không
        cmd_check = [
            "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
            "-t", "-A", "-c",
            f"""SELECT json_build_object(
                'content', m->>'content',
                'created_at', m->>'created_at'
               )::text
               FROM sessions s, jsonb_array_elements(s.messages) as m 
               WHERE (m->>'created_at')::timestamptz > '{dir_time}'::timestamptz
                 AND m->>'role' = 'user'
                 AND (m->>'content' ILIKE '%{target_name}%' OR (s.user_id = '{target_uid}' AND s.channel = 'zalo-ming-ai'))
               ORDER BY (m->>'created_at')::timestamptz DESC LIMIT 10;"""
        ]
        res_check = subprocess.run(cmd_check, capture_output=True, text=True)
        has_completed = False
        completion_proof = ""

        if res_check.returncode == 0 and res_check.stdout.strip():
            for c_line in res_check.stdout.strip().split('\n'):
                if not c_line.strip():
                    continue
                try:
                    c_obj = json.loads(c_line.strip())
                    c_text = c_obj.get("content", "")
                    c_lower = c_text.lower()
                    if any(kw in c_lower for kw in [
                        "xong rồi", "đã xong", "em làm xong", "em mang rồi", "em dọn rồi", 
                        "đã hoàn thành", "nghiệm thu", "đã cất", "xong ạ", "ok rồi", "đã xong rồi"
                    ]):
                        has_completed = True
                        completion_proof = c_text
                        break
                except Exception:
                    continue

        if has_completed:
            d["status"] = "completed"
            d["completed_at"] = now_str
            d["proof"] = completion_proof
            save_directives(directives)

            if target_uid:
                thank_msg = (
                    f"🎉 Cảm ơn bạn {target_name}!\n"
                    f"Trợ lý Ming đã ghi nhận bạn hoàn tất công việc: \"{instruction}\" và đã báo cáo cho Anh Minh rồi nhé! Chúc bạn một ca làm việc thật vui vẻ và thuận lợi! ✨"
                )
                send_zalo_message(target_uid, thank_msg)

            report_msg = (
                f"📊 [BÁO CÁO TIẾN ĐỘ ĐIỀU HÀNH] @Vương Minh\n\n"
                f"Dạ em báo Anh Minh: Bạn {target_name} đã xác nhận hoàn tất việc: \"{instruction}\" theo đúng chỉ đạo của anh rồi ạ! ✨"
            )
            if group_id:
                send_zalo_message(group_id, report_msg)
            send_zalo_message(CEO_UID, report_msg)
            print(f"[{now_str}] ĐÃ ĐÓNG HOÀN TẤT CHỈ ĐẠO: {instruction} cho {target_name}")

        else:
            # QUY TẮC KHUNG GIỜ NGHỈ NGƠI BAN ĐÊM (22:00 - 06:30):
            # Nếu đang trong giờ nghỉ đêm: TUYỆT ĐỐI KHÔNG GỬI TIN ĐÔN ĐỐC LÀM PHIỀN NHÂN VIÊN!
            if is_quiet_hours(now_vn):
                continue

            last_remind_time = datetime.datetime.strptime(d["last_reminded_at"], '%Y-%m-%d %H:%M:%S')
            time_diff = (now_vn.replace(tzinfo=None) - last_remind_time).total_seconds()
            
            # Đôn đốc mỗi 20 phút CHỈ TRONG GIỜ HOẠT ĐỘNG (06:30 - 22:00)
            if time_diff >= 20 * 60:
                current_count = d.get("remind_count", 1)
                if current_count >= 3:
                    # Đã đôn đốc đủ 3 lần, dừng nhắc tự động để tránh spam làm phiền nhân sự và loãng nhóm
                    d["status"] = "max_reminded"
                    d["last_reminded_at"] = now_str
                    save_directives(directives)
                    stop_report = (
                        f"⚠️ [BÁO CÁO TIẾN ĐỘ] @Vương Minh\n\n"
                        f"Dạ em báo Anh Minh: Em đã gửi đôn đốc bạn {target_name} 3 lần về việc: \"{instruction}\" nhưng chưa nhận được xác nhận hoàn tất. "
                        f"Em xin phép tạm dừng đôn đốc tự động trong nhóm để không làm loãng thông tin và chuyển sang để Anh Minh theo dõi thêm ạ! ✨"
                    )
                    send_zalo_message(CEO_UID, stop_report)
                    print(f"[{now_str}] Đã đạt giới hạn 3 lần đôn đốc cho {target_name}, chuyển status=max_reminded và dừng nhắc.")
                    continue

                d["last_reminded_at"] = now_str
                d["remind_count"] = current_count + 1
                save_directives(directives)

                # Ưu tiên nhắc 1-1 riêng
                if target_uid:
                    dm_remind = (
                        f"⏰ [ĐÔN ĐỐC TIẾN ĐỘ LẦN {d['remind_count']}]\n"
                        f"Bạn {target_name} ơi, bạn đã hoàn tất việc: \"{instruction}\" theo chỉ đạo của Anh Minh chưa ạ?\n"
                        f"Nếu đã xong, bạn nhớ chụp ảnh gửi lại hoặc tag @Trợ lý Ming trong nhóm để mình báo Anh Minh nha!"
                    )
                    send_zalo_message(target_uid, dm_remind)

                # Chỉ tag trong nhóm nếu đã nhắc 1-1 từ lần thứ 2 trở lên
                if group_id and d["remind_count"] >= 2:
                    grp_remind = (
                        f"@{target_name} Dạ bạn {target_name} ơi, bạn đã hoàn tất việc \"{instruction}\" theo chỉ đạo của Anh Minh chưa ạ? "
                        f"Bạn nhớ phản hồi hoặc gửi ảnh nghiệm thu giúp mình để mình báo cáo Anh Minh nha! ✨"
                    )
                    send_zalo_message(group_id, grp_remind)
                print(f"[{now_str}] Đã đôn đốc lần {d['remind_count']} tới {target_name}")
# ==============================================================================
# 2. QUẢN LÝ TIẾN ĐỘ TASK ODOO & NGHIỆM THU 2 CHIỀU
# ==============================================================================

def load_pending():
    if os.path.exists(PENDING_TASK_FILE):
        try:
            with open(PENDING_TASK_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_pending(data):
    with open(PENDING_TASK_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def check_task_verifications(now_vn, now_str):
    cmd = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        """SELECT json_build_object(
            'session_key', s.session_key, 
            'content', m->>'content', 
            'created_at', m->>'created_at'
           )::text
           FROM sessions s, jsonb_array_elements(s.messages) as m 
           WHERE (m->>'created_at')::timestamptz > NOW() - INTERVAL '15 minutes' 
             AND m->>'role' = 'user'
           ORDER BY (m->>'created_at')::timestamptz ASC;"""
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout.strip():
        return

    models = get_odoo_models()
    pending = load_pending()

    for line in res.stdout.strip().split('\n'):
        if not line.strip():
            continue
        try:
            obj = json.loads(line.strip())
        except Exception:
            continue

        session_key = obj.get("session_key", "")
        content = obj.get("content", "")
        lower = content.lower()

        if ("nhắc hẹn" in lower or "hẹn" in lower) and ("camera" in lower or "mạng" in lower):
            check_and_enforce_camera_task(content, session_key, now_vn)

        m_done = re.search(r'(?:đã xong|xong|hoàn thành|nghiệm thu)\s*(?:task|phiếu|công việc)?\s*#?(\d+)', lower)
        if not m_done:
            m_done = re.search(r'(?:task|phiếu)\s*#?(\d+)\s*(?:đã xong|xong|hoàn thành)', lower)

        if m_done:
            tid = int(m_done.group(1))
            tid_str = str(tid)
            tasks = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'search_read', [
                [('id', '=', tid)]
            ], {'fields': ['id', 'name', 'stage_id', 'user_ids', 'description', 'project_id']})

            if tasks:
                task = tasks[0]
                stage_id = task['stage_id'][0] if task.get('stage_id') else 1
                if stage_id != 6:
                    if tid_str not in pending or pending[tid_str].get('status') != 'waiting_verification':
                        verifier_uid = "4218136593749622436" # Anh Phùng Văn Luyện
                        verifier_name = "Anh Phùng Văn Luyện"

                        reporter_uid = session_key.split(':direct:')[-1] if ':direct:' in session_key else None
                        reporter_name = "Nhân sự"
                        m_sender = re.search(r'(?:Người gửi|From):\s*([^\n\]]+)', content)
                        if m_sender:
                            reporter_name = m_sender.group(1).strip()

                        pending[tid_str] = {
                            "task_id": tid,
                            "task_name": task['name'],
                            "reported_by_uid": reporter_uid,
                            "reported_by_name": reporter_name,
                            "verifier_uid": verifier_uid,
                            "verifier_name": verifier_name,
                            "status": "waiting_verification",
                            "reported_at": now_str
                        }
                        save_pending(pending)

                        req_msg = (
                            f"🔔 [YÊU CẦU XÁC NHẬN NGHIỆM THU]\n"
                            f"Dạ em chào {verifier_name}!\n"
                            f"Bạn {reporter_name} vừa báo đã làm xong công việc:\n"
                            f"📋 Task #{tid}: {task['name']}\n\n"
                            f"Anh kiểm tra thực tế giúp em, nếu đạt yêu cầu anh chỉ cần nhắn lại:\n"
                            f"👉 \"Xác nhận {tid}\" hoặc \"OK {tid}\" để em bấm Hoàn tất task trên Odoo ERP nhé!\n"
                            f"(Nếu chưa đạt, anh nhắn \"Chưa đạt {tid}\" kèm lý do để bạn xử lý lại ạ)."
                        )
                        send_zalo_message(verifier_uid, req_msg)

                        reply_target = reporter_uid if reporter_uid else session_key.split(':')[-1]
                        reply_msg = (
                            f"Dạ em ghi nhận bạn {reporter_name} đã báo hoàn tất Task #{tid} rồi nghen!\n"
                            f"Em đã gửi tin nhắn xác nhận nghiệm thu tới {verifier_name}. Ngay khi anh Luyện xác nhận OK, hệ thống sẽ tự động bấm Hoàn tất task trên Odoo ERP giúp bạn nhé! ✨\n\n"
                            f"✨ Tự do, Gắn kết, Hiệu suất."
                        )
                        send_zalo_message(reply_target, reply_msg)
                        print(f"[{now_str}] Đã gửi yêu cầu xác nhận Task #{tid} tới {verifier_name}")

        m_confirm = re.search(r'(?:xác nhận|ok|đồng ý|duyệt|nghiệm thu đạt)\s*#?(\d+)', lower)
        if not m_confirm:
            m_confirm = re.search(r'#?(\d+)\s*(?:ok|xác nhận|duyệt)', lower)

        if m_confirm:
            tid = int(m_confirm.group(1))
            tid_str = str(tid)
            if tid_str in pending and pending[tid_str].get('status') == 'waiting_verification':
                p_info = pending[tid_str]
                models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'write', [
                    [tid],
                    {'stage_id': 6, 'state': '1_done'}
                ])
                p_info['status'] = 'completed'
                p_info['completed_at'] = now_str
                save_pending(pending)

                rep_name = p_info.get('reported_by_name', 'Bạn')
                rep_uid = p_info.get('reported_by_uid')
                ver_name = p_info.get('verifier_name', 'Quản lý')
                ver_uid = p_info.get('verifier_uid')
                t_name = p_info.get('task_name', f'Task #{tid}')

                if rep_uid:
                    msg_done_rep = (
                        f"🎉 [TASK ĐÃ HOÀN TẤT TRÊN ODOO ERP]\n"
                        f"Chào bạn {rep_name}!\n"
                        f"{ver_name} đã xác nhận nghiệm thu công việc của bạn đạt yêu cầu:\n"
                        f"📋 Task #{tid}: {t_name}\n\n"
                        f"Hệ thống đã tự động chuyển task sang trạng thái [HOÀN TẤT] trên Odoo ERP thành công rồi nghen! Cảm ơn bạn rất nhiều! ✨\n\n"
                        f"✨ Tự do, Gắn kết, Hiệu suất."
                    )
                    send_zalo_message(rep_uid, msg_done_rep)

                if ver_uid:
                    msg_done_ver = (
                        f"Dạ em cảm ơn {ver_name}!\n"
                        f"Em đã ghi nhận xác nhận của anh và bấm Hoàn tất Task #{tid} trên Odoo ERP thành công rồi ạ! ✨"
                    )
                    send_zalo_message(ver_uid, msg_done_ver)

                msg_ceo = (
                    f"📊 [BÁO CÁO TIẾN ĐỘ ĐIỀU HÀNH] @Vương Minh\n\n"
                    f"Dạ em báo Anh Minh: Task #{tid} ({t_name}) do bạn {rep_name} phụ trách đã được {ver_name} xác nhận nghiệm thu và hệ thống đã đóng [HOÀN TẤT] trên Odoo ERP thành công rồi ạ! ✨"
                )
                send_zalo_message(MANAGEMENT_GROUP_ID, msg_ceo)
                send_zalo_message(CEO_UID, msg_ceo)
                print(f"[{now_str}] Đã hoàn tất đóng Task #{tid} trên Odoo và gửi thông báo đa chiều!")

def check_and_enforce_camera_task(content, session_key, now_vn):
    models = get_odoo_models()
    today_str = now_vn.strftime('%Y-%m-%d')
    existing = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'search_read', [
        [('name', 'ilike', 'camera'), ('create_date', '>=', today_str)]
    ], {'fields': ['id', 'name'], 'limit': 1})

    if not existing:
        vals = {
            "name": "[Kỹ Thuật Mạng & Camera] Lắp camera, làm gọn quầy và kiểm tra cáp tín hiệu lên phòng Anh Minh",
            "project_id": 8,
            "stage_id": 1,
            "state": "01_in_progress",
            "date_deadline": f"{today_str} 09:00:00",
            "description": f"<p>Tự động tạo bởi Action Watchdog để cưỡng chế thực thi giao việc: {content}</p>"
        }
        task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, 'project.task', 'create', [vals])
        print(f"[{now_vn}] [WATCHDOG] Đã tự động bù đắp tạo Task #{task_id} trên Odoo ERP!")


# ==============================================================================
# DANH BẠ NHÓM CHI NHÁNH & CƠ CHẾ PHÁT THÔNG BÁO TỰ ĐỘNG (CEO BROADCAST)
# ==============================================================================

BRANCH_GENERAL_GROUPS = {
    "5435289813534943299": "MING A3 | Tổng",
    "2170546658158087218": "Goo-Lê Duẩn | Tổng",
    "5944076628365845072": "Goo-A2 | Tổng",
    "8145378988362298919": "Goo Phước Thể | Tổng",
    "6099730162709364619": "Ming PR | Tổng",
}

def check_and_execute_ceo_broadcast_directives(now_vn, now_str):
    directives = load_directives()
    if "broadcast_directives" not in directives:
        directives["broadcast_directives"] = {}
    b_dirs = directives["broadcast_directives"]

    # 1. Quét tin nhắn của Anh Minh trong 60 phút gần nhất
    cmd = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        """SELECT json_build_object(
            'session_key', s.session_key, 
            'session_id', s.id, 
            'content', m->>'content', 
            'created_at', m->>'created_at'
           )::text
           FROM sessions s, jsonb_array_elements(s.messages) as m 
           WHERE (m->>'created_at')::timestamptz > NOW() - INTERVAL '60 minutes' 
             AND m->>'role' = 'user'
             AND m->>'content' ILIKE '%Vương Minh%'
           ORDER BY (m->>'created_at')::timestamptz DESC LIMIT 10;"""
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout.strip():
        return

    for line in res.stdout.strip().split('\n'):
        if not line.strip():
            continue
        try:
            obj = json.loads(line.strip())
        except Exception:
            continue

        content = obj.get("content", "")
        session_key = obj.get("session_key", "")
        session_id = obj.get("session_id", "")
        msg_time = obj.get("created_at", "")

        current_msg = content
        if "[Your current message]" in content:
            current_msg = content.split("[Your current message]")[-1]

        is_sent_by_ceo = False
        m_sender = re.search(r'\[(?:.*?Người gửi:\s*)([^\]|]+)', current_msg)
        if m_sender and "vương minh" in m_sender.group(1).lower():
            is_sent_by_ceo = True
        elif obj.get("user_id") == CEO_UID:
            is_sent_by_ceo = True

        if not is_sent_by_ceo:
            continue

        lower = current_msg.lower()
        broadcast_kws = [
            "thông báo luôn cho các nhóm khác",
            "thông báo cho các nhóm khác",
            "thông báo các nhóm khác",
            "gửi cho các nhóm khác",
            "gửi thông báo này cho các nhóm khác",
            "gửi thông báo cho các nhóm khác",
            "thông báo cho toàn bộ chi nhánh",
            "thông báo toàn bộ chi nhánh",
            "thông báo toàn hệ thống",
            "thông báo cho các chi nhánh",
            "thông báo hết các nhóm khác",
            "phát thông báo cho các nhóm"
        ]
        if not any(kw in lower for kw in broadcast_kws):
            continue

        origin_gid = None
        if ":group:" in session_key:
            origin_gid = session_key.split(":group:")[-1]

        b_id = f"bcast_{origin_gid}_{msg_time[:16].replace('-', '').replace(':', '').replace('T', '_')}"
        if b_id in b_dirs:
            continue

        # Trích xuất nội dung thông báo từ câu trả lời của trợ lý hoặc ngữ cảnh
        cmd_asst = [
            "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
            "-t", "-A", "-c",
            f"""SELECT m->>'content'
               FROM sessions s, jsonb_array_elements(s.messages) as m 
               WHERE s.id = '{session_id}'
                 AND m->>'role' = 'assistant'
                 AND (m->>'created_at')::timestamptz >= '{msg_time}'::timestamptz
               ORDER BY (m->>'created_at')::timestamptz ASC LIMIT 1;"""
        ]
        res_asst = subprocess.run(cmd_asst, capture_output=True, text=True)
        asst_text = res_asst.stdout.strip() if res_asst.returncode == 0 else ""

        announcement_text = ""
        # 1. Tìm trong nội dung trợ lý định dạng giữa --- hoặc bắt đầu bằng THÔNG BÁO
        m_asst = re.search(r'---\s*\n([\s\S]+?)\n\s*---', asst_text)
        if m_asst and "THÔNG BÁO" in m_asst.group(1):
            announcement_text = m_asst.group(1).strip()
        elif "THÔNG BÁO" in asst_text:
            m_th = re.search(r'(THÔNG BÁO[\s\S]+?)(?=\n\s*(?:Em đã triển khai|--|\n\n\n|$))', asst_text)
            if m_th:
                announcement_text = m_th.group(1).strip()

        # 2. Nếu trợ lý chưa soạn, tìm trong context trước [Your current message]
        if not announcement_text and "[Chat messages since your last reply - for context]" in content:
            ctx_part = content.split("[Your current message]")[0]
            m_ctx = re.search(r'(THÔNG BÁO[\s\S]+?)(?=\n\s*(?:\[|Vương Minh|\n\n\n|$))', ctx_part)
            if m_ctx:
                announcement_text = m_ctx.group(1).strip()

        if not announcement_text:
            print(f"[{now_str}] [BROADCAST] Không trích xuất được nội dung thông báo cho directive {b_id}")
            continue

        # Các nhóm chi nhánh đích (loại trừ nhóm nguồn)
        target_groups = {gid: gname for gid, gname in BRANCH_GENERAL_GROUPS.items() if gid != origin_gid}
        
        success_list = []
        failed_list = []
        print(f"[{now_str}] [BROADCAST] Bắt đầu phát thông báo tới {len(target_groups)} chi nhánh...")
        for gid, gname in target_groups.items():
            ok = send_zalo_message(gid, announcement_text)
            if ok:
                success_list.append(gname)
                print(f"  -> {gname}: Thành công")
            else:
                failed_list.append(gname)
                print(f"  -> {gname}: Thất bại")
            time.sleep(1)

        # Gửi tin nhắn xác nhận hoàn tất vào nhóm gốc của Anh Minh
        if origin_gid and success_list:
            confirm_msg = (
                f"Dạ Anh Minh, em đã hoàn tất phát thông báo tới các nhóm chi nhánh theo chỉ đạo:\n" +
                "\n".join([f"• {name}: Đã gửi thành công ✅" for name in success_list]) +
                (f"\n\n⚠️ Chưa gửi được: {', '.join(failed_list)}" if failed_list else "") +
                f"\n\n✨ Tự do, Gắn kết, Hiệu suất."
            )
            send_zalo_message(origin_gid, confirm_msg)

        b_dirs[b_id] = {
            "id": b_id,
            "session_id": session_id,
            "origin_group_id": origin_gid,
            "announcement_text": announcement_text[:200],
            "delivered_groups": success_list,
            "failed_groups": failed_list,
            "broadcast_at": now_str,
            "status": "completed"
        }
        directives["broadcast_directives"] = b_dirs
        save_directives(directives)
        print(f"[{now_str}] [BROADCAST] Đã ghi nhận hoàn tất broadcast directive {b_id}")

def main():
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    now_str = now_vn.strftime('%Y-%m-%d %H:%M:%S')

    check_and_track_ceo_directives(now_vn, now_str)
    check_and_execute_ceo_broadcast_directives(now_vn, now_str)
    check_task_verifications(now_vn, now_str)

if __name__ == '__main__':
    main()
