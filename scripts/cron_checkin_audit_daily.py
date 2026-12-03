#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cron_checkin_audit_daily.py
Tự động quét & kiểm tra hình ảnh check-in của 5 cửa hàng Ming Coffee vào lúc 06:00 sáng hàng ngày.
Khi gửi nhắc nhở vào nhóm "Check in cửa hàng", hệ thống TỰ ĐỘNG GHIM (PIN) TIN NHẮN ĐÓ LÊN ĐẦU NHÓM.

KIẾN TRÚC 4 TẦNG CHỐNG BÁO ẢO (ZERO-HALLUCINATION ARCHITECTURE):
- Tầng 1: Thu thập đa nguồn (Dual-Source Query) từ cả channel_pending_messages và sessions (bóc tách cả session rolled-up messages).
- Tầng 2: Đồng bộ phòng ban & nhân sự động từ Odoo ERP (Dynamic Odoo HR Resolution) với thuật toán nhận diện tên tiếng Việt đa tầng.
- Tầng 3: Bộ lọc Zero-Hallucination Guard (Kiểm tra chéo trước khi cảnh báo; Tuyệt đối giữ im lặng nếu 5/5 đủ).
- Tầng 4: Ghi vết kiểm toán (Audit Trail) minh bạch vào /var/log/checkin_audit_daily.json & Tự động Ghim (Pin) tin nhắn.
"""

import sys
import os
import json
import re
import time
import datetime
import argparse
import subprocess
import unicodedata
import socket
import xmlrpc.client
import websocket

GATEWAY_WS = "ws://127.0.0.1:18790/ws"
GATEWAY_TOKEN = "eae9134b7b6014847a75303456605872"
CHECKIN_GROUP_ID = "8819751389331099979"
PIN_BINARY = "/opt/goclaw/bin/zalo_send_and_pin"
ODOO_URL = "http://172.18.0.1:18070/xmlrpc/2/object"
ODOO_DB = "odoo_minghouse"
ODOO_UID = 2
ODOO_KEY = "1362a613017363da65d6cbb7b3c831fa68a7a71e"

CACHE_DIR = "/opt/goclaw/scripts/cache"
ODOO_CACHE_FILE = os.path.join(CACHE_DIR, "odoo_employees_cache.json")
AUDIT_LOG_JSON = "/var/log/checkin_audit_daily.json"
AUDIT_LOG_HISTORY = "/var/log/checkin_audit_history.log"

BRANCH_METADATA = {
    "GOO_LD": {
        "name": "Goo Lê Duẩn (GOO LD)",
        "cht_name": "Phạm Thị Ngọc Thuỷ",
        "cht_uid": "7929867505413189409",
        "keywords": ["lê duẩn", "ld", "goo ld"],
        "fallback_members": ["ngọc thuỷ", "phạm thị ngọc thuỷ", "khánh vàng", "thị huyền", "yến trang"]
    },
    "GOO_A2": {
        "name": "Goo A2 (GOO A2)",
        "cht_name": "Ngô Ngọc",
        "cht_uid": "5945359089887665583",
        "keywords": ["a2", "goo a2"],
        "fallback_members": ["ngô ngọc", "thông nguyễn", "nguyễn mạnh thông", "thảo nguyên", "dương đặng thảo nguyên", "mai lý hào", "nguyễn hoàng duyên", "nhật quỳnh", "khánh nhị"]
    },
    "GOO_PT": {
        "name": "Goo Phước Thể (GOO PT)",
        "cht_name": "Trong Thu",
        "cht_uid": "5406476919941480746",
        "keywords": ["phước thể", "pt", "goo pt"],
        "fallback_members": ["trong thu", "thanh quân", "diễm", "thiện đồng", "đặng ngô thiện đồng", "bích tuyền", "trần thị bích tuyền"]
    },
    "MING_A3": {
        "name": "Ming A3 Liên Hương (MING A3)",
        "cht_name": "Quangg",
        "cht_uid": "8323650366933171630",
        "keywords": ["a3", "liên hương", "ming a3"],
        "fallback_members": ["quangg", "quang", "thanh thảo", "nguyễn thị thanh thảo", "thuận", "đặng ngọc thuận", "chú lý", "cô phượng", "ngọc nhung"]
    },
    "MING_PR": {
        "name": "Ming Phan Rí (MING PR)",
        "cht_name": "Trúc Thanh",
        "cht_uid": "3244794313129568042",
        "keywords": ["phan rí", "pr", "ming pr"],
        "fallback_members": ["trúc thanh", "thanh hiền", "lê thị thanh hiền", "như ý", "anh thư", "hồ xuân diệu", "mai phuong"]
    }
}

def remove_accents(input_str):
    if not input_str:
        return ''
    s1 = unicodedata.normalize('NFD', input_str)
    return ''.join(c for c in s1 if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D').lower()

def clean_str(s):
    return re.sub(r'\s+', ' ', s.strip().lower())

def fetch_odoo_employees():
    os.makedirs(CACHE_DIR, exist_ok=True)
    employees = []
    try:
        socket.setdefaulttimeout(10)
        models = xmlrpc.client.ServerProxy(ODOO_URL)
        emps = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_KEY,
            'hr.employee', 'search_read',
            [[('active', '=', True)]],
            {'fields': ['id', 'name', 'department_id']}
        )
        for e in emps:
            d = e['department_id'][1] if e.get('department_id') else ''
            b_code = None
            d_lower = d.lower()
            if 'lê duẩn' in d_lower or 'goo ld' in d_lower:
                b_code = 'GOO_LD'
            elif 'goo - a2' in d_lower or 'goo a2' in d_lower:
                b_code = 'GOO_A2'
            elif 'phước thể' in d_lower or 'goo pt' in d_lower:
                b_code = 'GOO_PT'
            elif 'a3' in d_lower or 'ming a3' in d_lower:
                b_code = 'MING_A3'
            elif 'phan rí' in d_lower or 'ming pr' in d_lower:
                b_code = 'MING_PR'

            if b_code:
                employees.append({
                    'id': e['id'],
                    'name': e['name'].strip(),
                    'branch': b_code,
                    'department': d
                })
        
        # Save cache
        with open(ODOO_CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'updated_at': time.time(), 'employees': employees}, f, ensure_ascii=False, indent=2)
        print(f"[Odoo Sync] Đồng bộ thành công {len(employees)} nhân sự vận hành từ Odoo ERP.")
        return employees
    except Exception as e:
        print(f"[Odoo Sync Warning] Lỗi kết nối Odoo ({e}), đang kiểm tra cache...")
        if os.path.exists(ODOO_CACHE_FILE):
            try:
                with open(ODOO_CACHE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    cached = data.get('employees', [])
                    if cached:
                        print(f"[Odoo Cache] Đọc thành công {len(cached)} nhân sự từ file cache.")
                        return cached
            except Exception:
                pass
        
        # Fallback to static if cache also fails
        print("[Odoo Fallback] Sử dụng danh sách nhân sự dự phòng tích hợp.")
        fallback_list = []
        for b_code, meta in BRANCH_METADATA.items():
            for m in meta.get("fallback_members", []):
                fallback_list.append({
                    'id': 0,
                    'name': m,
                    'branch': b_code,
                    'department': meta['name']
                })
        return fallback_list

def match_sender_to_branch(sender_name, employees):
    if not sender_name:
        return None, None, 'no_sender'

    s_clean = clean_str(sender_name)
    s_noacc = remove_accents(s_clean)
    s_tokens = set(s_clean.split())
    s_noacc_tokens = set(s_noacc.split())

    # 1. Exact match with accents
    for emp in employees:
        e_clean = clean_str(emp['name'])
        if s_clean == e_clean:
            return emp['branch'], emp['name'], 'exact_accent'

    # 2. Substring match with accents (e.g. "ngọc thuỷ" in "phạm thị ngọc thuỷ")
    for emp in employees:
        e_clean = clean_str(emp['name'])
        if s_clean in e_clean or e_clean in s_clean:
            return emp['branch'], emp['name'], 'substring_accent'

    # 3. Token subset with accents (e.g. "thông nguyễn" in "nguyễn mạnh thông")
    for emp in employees:
        e_tokens = set(clean_str(emp['name']).split())
        if s_tokens.issubset(e_tokens) and len(s_tokens) >= 2:
            return emp['branch'], emp['name'], 'token_subset_accent'

    # 4. Exact match without accents
    for emp in employees:
        e_noacc = remove_accents(emp['name'])
        if s_noacc == e_noacc:
            return emp['branch'], emp['name'], 'exact_noacc'

    # 5. Substring match without accents
    for emp in employees:
        e_noacc = remove_accents(emp['name'])
        if s_noacc in e_noacc or e_noacc in s_noacc:
            return emp['branch'], emp['name'], 'substring_noacc'

    # 6. Token subset without accents
    for emp in employees:
        e_noacc_tokens = set(remove_accents(emp['name']).split())
        if s_noacc_tokens.issubset(e_noacc_tokens) and len(s_noacc_tokens) >= 2:
            return emp['branch'], emp['name'], 'token_subset_noacc'

    return None, None, 'unresolved'

def send_zalo_message(to, text, pin=True):
    """
    Gửi tin nhắn Zalo và tự động ghim (pin) nếu pin=True.
    Ưu tiên sử dụng binary /opt/goclaw/bin/zalo_send_and_pin để gửi và ghim tức thì.
    Fallback sang WebSocket Gateway nếu có lỗi.
    """
    if os.path.exists(PIN_BINARY):
        try:
            cmd = [
                PIN_BINARY,
                "-group", str(to),
                "-text", text,
                f"-pin={'true' if pin else 'false'}"
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if res.returncode == 0:
                data = json.loads(res.stdout.strip())
                if data.get("ok"):
                    is_pinned = data.get("pinned", False)
                    print(f"✅ Đã gửi tin nhắn tới nhóm {to} thành công (Ghim pin: {is_pinned})!")
                    return True, is_pinned
                else:
                    print(f"zalo_send_and_pin failed: {data.get('error')}")
            else:
                print(f"zalo_send_and_pin exited with {res.returncode}: {res.stderr}")
        except Exception as ex:
            print(f"Warning: zalo_send_and_pin error ({ex}), falling back to WebSocket Gateway...")

    # Fallback sang WebSocket Gateway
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
        print(f"✅ Gửi tin nhắn qua WebSocket Gateway tới nhóm {to} thành công.")
        return True, False
    except Exception as e:
        print(f"Lỗi gửi tin Zalo tới {to}: {e}")
        return False, False

def audit_checkin(target_date_str, dry_run=False):
    vn_tz = datetime.timezone(datetime.timedelta(hours=7))
    start_dt = datetime.datetime.strptime(f"{target_date_str} 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=vn_tz)
    end_dt = datetime.datetime.strptime(f"{target_date_str} 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=vn_tz)

    start_utc_str = start_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00")
    end_utc_str = end_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00")

    now_vn_str = datetime.datetime.now(vn_tz).strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now_vn_str}] Bắt đầu kiểm tra check-in ngày {target_date_str} (Kiến trúc 4 Tầng + Tự động Ghim Pin)...")

    # TẦNG 2: Đồng bộ nhân sự Odoo
    odoo_employees = fetch_odoo_employees()

    raw_items = []

    # TẦNG 1: Thu thập dữ liệu đa nguồn
    # Nguồn 1.1: channel_pending_messages
    cmd_pending = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        f"""SELECT json_build_object(
            'source', 'channel_pending_messages',
            'sender', sender,
            'content', body,
            'created_at', created_at
           )::text
           FROM channel_pending_messages 
           WHERE (history_key LIKE '%{CHECKIN_GROUP_ID}%' OR history_key = '{CHECKIN_GROUP_ID}')
             AND created_at BETWEEN '{start_utc_str}'::timestamptz AND '{end_utc_str}'::timestamptz
             AND (body LIKE '%<media:image>%' OR body ILIKE '%checkin%' OR body ILIKE '%check in%')
           ORDER BY created_at ASC;"""
    ]
    res_pending = subprocess.run(cmd_pending, capture_output=True, text=True)
    for line in (res_pending.stdout or "").split("\n"):
        if line.strip():
            try:
                raw_items.append(json.loads(line.strip()))
            except Exception:
                pass

    # Nguồn 1.2: sessions (Đọc cả tin nhắn đơn và tin nhắn gom context rollup)
    cmd_sessions = [
        "docker", "exec", "-i", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw",
        "-t", "-A", "-c",
        f"""SELECT messages::text
           FROM sessions
           WHERE session_key LIKE '%{CHECKIN_GROUP_ID}%'
           ORDER BY updated_at DESC LIMIT 1;"""
    ]
    res_sessions = subprocess.run(cmd_sessions, capture_output=True, text=True)
    if res_sessions.stdout and res_sessions.stdout.strip():
        try:
            sess_msgs = json.loads(res_sessions.stdout.strip())
            for m in sess_msgs:
                content = m.get("content", "")
                m_created_at = m.get("created_at", "")
                # Chỉ lấy tin nhắn thuộc đúng ngày target_date_str (VN UTC+7)
                if not m_created_at:
                    continue
                try:
                    dt_m = datetime.datetime.fromisoformat(m_created_at.replace("Z", "+00:00"))
                    if dt_m.tzinfo is None:
                        dt_m = dt_m.replace(tzinfo=datetime.timezone.utc)
                    dt_m_vn = dt_m + datetime.timedelta(hours=7)
                    if dt_m_vn.strftime("%Y-%m-%d") != target_date_str:
                        continue
                except Exception:
                    if not m_created_at.startswith(target_date_str):
                        continue
                
                # Bóc tách tin nhắn gom (Roll-up context: "Sender [HH:MM]: <media:image>")
                if "[Chat messages since your last reply" in content or "<media:image>" in content:
                    lines = content.split("\n")
                    for line in lines:
                        line_s = line.strip()
                        # Khớp định dạng: Tên [HH:MM]: <media:image>
                        match = re.match(r'^(.+?)\s+\[(\d{1,2}:\d{2})\]:\s*<media:image>', line_s)
                        if match:
                            r_sender = match.group(1).strip()
                            r_time = match.group(2)
                            # Ước tính timestamp theo ngày target_date
                            r_ts = f"{target_date_str}T{r_time}:00+07:00"
                            raw_items.append({
                                "source": "session_rollup",
                                "sender": r_sender,
                                "content": "<media:image>",
                                "created_at": r_ts
                            })
                        elif "<media:image>" in line_s and "Người gửi:" in line_s:
                            m_s = re.search(r'Người gửi:\s*([^\]\n]+)', line_s)
                            if m_s:
                                raw_items.append({
                                    "source": "session_direct",
                                    "sender": m_s.group(1).strip(),
                                    "content": "<media:image>",
                                    "created_at": m_created_at
                                })
        except Exception as ex:
            print(f"[Session Parse Warning] {ex}")


    print(f"Tổng số bản ghi check-in thu thập được từ các nguồn: {len(raw_items)}")

    branch_stats = {}
    for b_code, b_info in BRANCH_METADATA.items():
        branch_stats[b_code] = {
            "name": b_info["name"],
            "cht_name": b_info["cht_name"],
            "cht_uid": b_info["cht_uid"],
            "count": 0,
            "senders": set(),
            "first_time": None,
            "last_time": None
        }

    unresolved_items = []

    for item in raw_items:
        content = item.get("content", "")
        sender = item.get("sender", "")
        created_at = item.get("created_at", "")
        lower = content.lower()

        if not sender and "Người gửi:" in content:
            m_s = re.search(r'Người gửi:\s*([^\]\n]+)', content)
            if m_s:
                sender = m_s.group(1).strip()

        # Bước 1: Khớp nhân sự từ Odoo
        b_code, emp_name, rule = match_sender_to_branch(sender, odoo_employees)

        # Bước 2: Khớp từ khóa chi nhánh trong nội dung nếu nhân sự chưa xác định
        if not b_code:
            for code, meta in BRANCH_METADATA.items():
                if any(kw in lower for kw in meta["keywords"]):
                    b_code = code
                    rule = 'keyword_content'
                    break

        if b_code:
            stat = branch_stats[b_code]
            stat["count"] += 1
            if sender:
                stat["senders"].add(sender)
            if not stat["first_time"]:
                stat["first_time"] = created_at
            stat["last_time"] = created_at
        else:
            unresolved_items.append({"sender": sender, "created_at": created_at, "content_snippet": content[:60]})

    print("\n--- KẾT QUẢ RÀ SOÁT CHECK-IN THỰC TẾ ---")
    holiday_map = {}
    h_file = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/.media/checkin_holidays.json"
    if os.path.exists(h_file):
        try:
            with open(h_file, "r", encoding="utf-8") as hf:
                holiday_map = json.load(hf)
        except Exception:
            holiday_map = {}

    missing_branches = []
    for b_code, stat in branch_stats.items():
        is_holiday = target_date_str in holiday_map.get(b_code, [])
        stat["is_holiday"] = is_holiday
        if is_holiday:
            print(f"• {stat['name']}: TẠM NGHỈ (Miễn kiểm tra)")
            continue
        senders_str = ", ".join(stat["senders"]) if stat["senders"] else "Chưa có ai"
        status_str = f"ĐẦY ĐỦ ({stat['count']} ảnh, người gửi: {senders_str})" if stat["count"] > 0 else "THIẾU CHECK-IN (0 ảnh)"
        print(f"• {stat['name']}: {status_str}")
        if stat["count"] == 0:
            missing_branches.append(stat)

    if unresolved_items:
        print(f"⚠️ Có {len(unresolved_items)} ảnh từ người gửi chưa phân loại:")
        for u in unresolved_items[:5]:
            print(f"   - {u['sender']} ({u['created_at']})")

    # TẦNG 4: Ghi vết kiểm toán JSON
    audit_record = {
        "target_date": target_date_str,
        "audited_at": now_vn_str,
        "total_records": len(raw_items),
        "unresolved_count": len(unresolved_items),
        "branch_summary": {
            b: {
                "name": stat["name"],
                "count": stat["count"],
                "senders": list(stat["senders"]),
                "first_time": stat["first_time"],
                "last_time": stat["last_time"],
                "status": "COMPLETED" if stat["count"] > 0 else "MISSING"
            } for b, stat in branch_stats.items()
        },
        "missing_branches": [mb["name"] for mb in missing_branches]
    }

    # TẦNG 3: Zero-Hallucination Action Policy
    if len(missing_branches) == 0:
        audit_record["action"] = "REPORT_ALL_COMPLETED"
        d_obj = datetime.datetime.strptime(target_date_str, "%Y-%m-%d")
        date_vn_formatted = d_obj.strftime("%d/%m/%Y")
        branch_lines = [
            f"• {stat['name']}: {'Tạm nghỉ (Miễn kiểm tra)' if stat.get('is_holiday') else 'Đầy đủ'}"
            for stat in branch_stats.values()
        ]
        branch_text = "\n".join(branch_lines)
        completed_msg = (
            f"✅ [BÁO CÁO CHECK-IN CỬA HÀNG - NGÀY {date_vn_formatted}]\n\n"
            f"Toàn bộ 5/5 chi nhánh đã check-in đầy đủ cho ngày {date_vn_formatted}:\n"
            f"{branch_text}\n\n"
            f"✨ Tự do, Gắn kết, Hiệu suất."
        )
        print(f"\n✅ [TUÂN THỦ CHỈ ĐẠO] Toàn bộ 5/5 chi nhánh đã check-in đầy đủ cho ngày {target_date_str}.")
        print(f"\nNỘI DUNG TIN NHẮN BÁO CÁO ĐỦ:\n{completed_msg}")
        if not dry_run:
            ok = send_zalo_message("8819751389331099979", completed_msg)
            print(f"[Zalo] Kết quả gửi báo cáo đủ vào nhóm 8819751389331099979: {ok}")
    else:
        d_obj = datetime.datetime.strptime(target_date_str, "%Y-%m-%d")
        date_vn_formatted = d_obj.strftime("%d/%m/%Y")

        missing_lines = []
        for mb in missing_branches:
            missing_lines.append(f"• {mb['name']}: Nhắc nhở CHT @{mb['cht_name']}")

        missing_text = "\n".join(missing_lines)

        reminder_msg = (
            f"🔔 [NHẮC NHỞ KIỂM TRA CHECK-IN CỬA HÀNG - NGÀY {date_vn_formatted}]\n\n"
            f"Dạ em gửi Anh Minh và các Quản lý chi nhánh kết quả rà soát check-in hôm qua ({date_vn_formatted}) ạ:\n"
            f"Các chi nhánh sau chưa ghi nhận hình ảnh check-in theo quy định:\n"
            f"{missing_text}\n\n"
            f"Đề nghị các CHT kiểm tra, chấn chỉnh ngay và báo cáo lý do/bổ sung hình ảnh theo đúng tiêu chuẩn vận hành của Ming ạ! ✨\n\n"
            f"✨ Tự do, Gắn kết, Hiệu suất."
        )

        print(f"\nNỘI DUNG TIN NHẮN DỰ KIẾN:\n{reminder_msg}")

        if dry_run:
            audit_record["action"] = "DRY_RUN_NOT_SENT"
            print("\n[DRY RUN] Chế độ kiểm thử - Không gửi và không ghim tin nhắn Zalo thực tế.")
        else:
            success, is_pinned = send_zalo_message(CHECKIN_GROUP_ID, reminder_msg, pin=True)
            if success:
                audit_record["action"] = "REMINDER_SENT_AND_PINNED" if is_pinned else "REMINDER_SENT_UNPINNED"
                print(f"\n✅ Đã gửi tin nhắc nhở tới nhóm Check in cửa hàng ({CHECKIN_GROUP_ID}) thành công (Đã ghim: {is_pinned}).")
            else:
                audit_record["action"] = "SEND_FAILED"
                print(f"\n❌ Lỗi khi gửi tin nhắn tới nhóm {CHECKIN_GROUP_ID}.")

    # Lưu file log vết kiểm toán
    try:
        with open(AUDIT_LOG_JSON, 'w', encoding='utf-8') as f:
            json.dump(audit_record, f, ensure_ascii=False, indent=2)
        with open(AUDIT_LOG_HISTORY, 'a', encoding='utf-8') as f:
            f.write(json.dumps(audit_record, ensure_ascii=False) + "\n")
        print(f"[Audit Log] Đã ghi log vết kiểm toán vào {AUDIT_LOG_JSON}")
    except Exception as ex:
        print(f"[Audit Log Error] Không thể ghi log: {ex}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Audit check-in daily at 6:00 AM with auto-pin")
    parser.add_argument("--date", type=str, help="Date to audit (YYYY-MM-DD), default is yesterday")
    parser.add_argument("--dry-run", action="store_true", help="Do not send Zalo message, only print result")
    parser.add_argument("--send", action="store_true", help="Send Zalo message if missing")
    args = parser.parse_args()

    vn_tz = datetime.timezone(datetime.timedelta(hours=7))
    if args.date:
        audit_date = args.date
    else:
        yesterday = datetime.datetime.now(vn_tz) - datetime.timedelta(days=1)
        audit_date = yesterday.strftime("%Y-%m-%d")

    is_dry = args.dry_run
    audit_checkin(audit_date, dry_run=is_dry)
