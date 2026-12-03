#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ming Coffee - Odoo ERP Operations CLI Tool
High-speed internal CLI for Ming AI to manage tasks, checklists, anti-fraud verifications, and employee onboarding.
Fully synchronizes staff checklists and operational tasks to Odoo ERP 19.
"""

import sys
import re
import os
import json
import datetime
import xmlrpc.client

ODOO_URL = os.environ.get("ODOO_URL", "http://172.18.0.1:18070")
ODOO_DB = os.environ.get("ODOO_DB", "odoo_minghouse")
ODOO_UID = int(os.environ.get("ODOO_UID", "2"))
ODOO_API_KEY = os.environ.get("ODOO_API_KEY", "1362a613017363da65d6cbb7b3c831fa68a7a71e")

def get_models():
    return xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object")

def get_vn_time():
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    return now_vn.strftime("%Y-%m-%d %H:%M:%S")

def list_branches():
    models = get_models()
    branches = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "ming.branch", "search_read", [[]],
        {"fields": ["id", "name", "code", "brand"]}
    )
    print(json.dumps({"status": "success", "data": branches}, ensure_ascii=False, indent=2))

def list_projects():
    models = get_models()
    projects = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.project", "search_read", [[]],
        {"fields": ["id", "name"]}
    )
    print(json.dumps({"status": "success", "data": projects}, ensure_ascii=False, indent=2))

def find_project_id(identifier):
    models = get_models()
    try:
        pid = int(identifier)
        return pid
    except ValueError:
        pass
    
    raw = str(identifier).strip()
    clean_id = raw.upper()
    
    # Priority mapping table
    # Matches branch keywords in group names or branch codes
    rules = [
        # Phước Thể
        (["PHƯỚC THỂ", "PHUOC THE", "PT", "GOO-PT", "GOO PT"], "Vận Hành - GOO Phước Thể"),
        # Ming A3 (Liên Hương)
        (["A3", "MING A3", "MING-A3"], "Vận Hành - Ming A3 (Liên Hương)"),
        # Ming Phan Rí
        (["PHAN RÍ", "PHAN RI", "PR", "MING-PR", "MING PR"], "Vận Hành - Ming Phan Rí"),
        # GOO Lê Duẩn
        (["LÊ DUẨN", "LE DUAN", "LD", "GOO-LD", "GOO LD"], "Vận Hành - GOO-LD"),
        # GOO A2
        (["A2", "GOO-A2", "GOO A2"], "Vận Hành - GOO-A2"),
        # Ming Liên Hương
        (["LIÊN HƯƠNG", "LIEN HUONG", "LH", "MING-LH"], "Vận Hành - Ming Liên Hương"),
        # Sự cố & Bảo trì
        (["SỰ CỐ", "SU CO", "BÁO SỰ CỐ", "BẢO TRÌ", "BAO TRI"], "Bảo Trì & Báo Sự Cố Toàn Hệ Thống"),
        # Bán hàng / Chung
        (["BÁN HÀNG", "BAN HANG", "CSKH"], "Vận Hành - Toàn Hệ Thống (Chung)"),
    ]
    
    target_name = None
    for keywords, proj_name in rules:
        for kw in keywords:
            if kw in clean_id:
                target_name = proj_name
                break
        if target_name:
            break
            
    if not target_name:
        target_name = raw

    projects = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.project", "search_read",
        [[["name", "ilike", target_name]]],
        {"fields": ["id", "name"]}
    )
    if projects:
        return projects[0]["id"]
    return 1 # default to general

def get_or_create_tag(tag_name, color=1):
    """
    Get or create tag in project.tags.
    Colors in Odoo: 1=Red, 4=Blue, 10=Green, 2=Orange
    """
    try:
        models = get_models()
        existing = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.tags", "search_read",
            [[["name", "=", tag_name]]],
            {"fields": ["id", "name"]}
        )
        if existing:
            return existing[0]["id"]
        tag_id = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.tags", "create",
            [{"name": tag_name, "color": color}]
        )
        return tag_id
    except Exception:
        return None


def remove_accents(input_str):
    if not input_str:
        return ""
    import unicodedata
    nfkd = unicodedata.normalize('NFKD', str(input_str))
    return ''.join([c for c in nfkd if not unicodedata.combining(c)]).replace('đ', 'd').replace('Đ', 'D').lower().strip()

def find_employee(emp_identifier):
    if not emp_identifier:
        return None
    models = get_models()
    query = str(emp_identifier).strip()
    domain = [
        "|", "|", "|", "|",
        ["name", "ilike", query],
        ["work_phone", "ilike", query],
        ["mobile_phone", "ilike", query],
        ["work_email", "ilike", query],
        ["additional_note", "ilike", query]
    ]
    employees = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "search_read",
        [domain],
        {"fields": ["id", "name", "work_phone", "mobile_phone", "work_email", "user_id", "department_id"]}
    )
    if employees:
        emp = employees[0]
        user_id = emp["user_id"][0] if emp.get("user_id") else None
        phone = emp["work_phone"] or emp["mobile_phone"] or ""
        dept = emp["department_id"][1] if emp.get("department_id") else ""
        return {
            "id": emp["id"],
            "user_id": user_id,
            "name": emp["name"],
            "phone": phone,
            "email": emp["work_email"] or "",
            "department": dept,
            "job_title": emp.get("job_title")
        }

    # Fallback: unaccented fuzzy matching across all active employees
    clean_q = remove_accents(query)
    all_emps = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "search_read",
        [[("active", "=", True)]],
        {"fields": ["id", "name", "work_phone", "mobile_phone", "work_email", "user_id", "department_id", "job_title"]}
    )
    for emp in all_emps:
        emp_clean = remove_accents(emp.get("name") or "")
        if clean_q == emp_clean or (len(clean_q) >= 4 and (clean_q in emp_clean or emp_clean in clean_q)):
            user_id = emp["user_id"][0] if emp.get("user_id") else None
            phone = emp.get("work_phone") or emp.get("mobile_phone") or ""
            dept = emp["department_id"][1] if emp.get("department_id") else ""
            return {
                "id": emp["id"],
                "user_id": user_id,
                "name": emp["name"],
                "phone": phone,
                "email": emp.get("work_email") or "",
                "department": dept,
                "job_title": emp.get("job_title")
            }
    return None

def get_tasks(project_id_or_name=None):
    models = get_models()
    domain = []
    if project_id_or_name:
        pid = find_project_id(project_id_or_name)
        domain.append(["project_id", "=", pid])
    
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [domain],
        {"fields": ["id", "name", "project_id", "stage_id", "state", "priority", "user_ids", "create_date", "write_date", "description"], "limit": 20, "order": "id desc"}
    )
    print(json.dumps({"status": "success", "count": len(tasks), "data": tasks}, ensure_ascii=False, indent=2))

def create_task(project_id_or_name, title, description="", emp_identifier=None):
    models = get_models()
    pid = find_project_id(project_id_or_name)
    now_vn = get_vn_time()
    
    vals = {
        "name": title,
        "project_id": pid,
        "stage_id": 1, # Hộp thư đến
        "state": "01_in_progress",
        "priority": "0"
    }
    
    emp_info = find_employee(emp_identifier) if emp_identifier else None
    if emp_info:
        if emp_info.get("user_id"):
            vals["user_ids"] = [(4, emp_info["user_id"])]
        desc_extra = f"<p><strong>Nhân sự phụ trách:</strong> {emp_info['name']} ({emp_info['phone']}) - {emp_info['department']}<br/><strong>Thời gian giao:</strong> {now_vn}</p>"
        vals["description"] = f"<p>{description}</p>{desc_extra}" if description else desc_extra
    else:
        if description:
            vals["description"] = f"<p>{description}</p>"

    task_id = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "create",
        [vals]
    )
    
    # Post chatter
    chatter_msg = f"📋 <b>Giao việc / Checklist ca mới</b><br/>- Tiêu đề: {title}<br/>- Thời gian: {now_vn}"
    if emp_info:
        chatter_msg += f"<br/>- Người thực hiện: <b>{emp_info['name']}</b> ({emp_info['phone']})"
    try:
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "message_post",
            [[task_id]],
            {"body": chatter_msg, "message_type": "comment"}
        )
    except Exception:
        pass

    print(json.dumps({
        "status": "success",
        "task_id": task_id,
        "title": title,
        "project_id": pid,
        "assigned_to": emp_info["name"] if emp_info else None,
        "message": f"Tạo task #{task_id} thành công trên Odoo ERP."
    }, ensure_ascii=False, indent=2))



LEADER_PARTNER_IDS = [29635, 29646, 29651]  # Vương Minh, Lê Quang Cường, Hồng Hoàng

def subscribe_leaders(task_id):
    try:
        models = get_models()
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "message_subscribe",
            [[int(task_id)]],
            {"partner_ids": LEADER_PARTNER_IDS}
        )
        return True
    except Exception:
        return False


def add_checkin_holiday(branch, dates_csv):
    h_file = "/app/workspace/.media/checkin_holidays.json"
    b_low = (branch or "").lower()
    b_code = None
    if any(k in b_low for k in ["lê duẩn", "ld", "le duan"]):
        b_code = "GOO_LD"
    elif any(k in b_low for k in ["a2", "goo-a2"]):
        b_code = "GOO_A2"
    elif any(k in b_low for k in ["phước thể", "pt", "phuoc the"]):
        b_code = "GOO_PT"
    elif any(k in b_low for k in ["a3", "liên hương", "lien huong"]):
        b_code = "MING_A3"
    elif any(k in b_low for k in ["phan rí", "pr", "phan ri"]):
        b_code = "MING_PR"
    if not b_code:
        print(json.dumps({"status": "error", "error": f"Không nhận diện được chi nhánh: {branch}"}, ensure_ascii=False))
        return

    data = {}
    if os.path.exists(h_file):
        try:
            with open(h_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}

    dates = [d.strip() for d in str(dates_csv).split(",") if d.strip()]
    existing = set(data.get(b_code, []))
    existing.update(dates)
    data[b_code] = sorted(existing)
    with open(h_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps({"status": "success", "branch_code": b_code, "dates": data[b_code]}, ensure_ascii=False))


def _send_ws_msg(to_id, message_text):
    import base64, os, socket, struct
    token = os.environ.get("GOCLAW_GATEWAY_TOKEN", "")
    if not token:
        return False
    try:
        s = socket.create_connection(("127.0.0.1", 18790), timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall((
            "GET /ws HTTP/1.1\r\n"
            "Host: 127.0.0.1:18790\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk

        def send_frame(payload_str):
            data = payload_str.encode("utf-8")
            mask = os.urandom(4)
            header = bytearray([0x81])
            n = len(data)
            if n < 126:
                header.append(0x80 | n)
            elif n < 65536:
                header.append(0x80 | 126)
                header.extend(struct.pack("!H", n))
            else:
                header.append(0x80 | 127)
                header.extend(struct.pack("!Q", n))
            header.extend(mask)
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            s.sendall(bytes(header) + masked)

        send_frame(json.dumps({"type": "req", "id": "auth", "method": "connect", "params": {"token": token, "user_id": "system"}}))
        s.recv(4096)
        send_frame(json.dumps({
            "type": "req",
            "id": f"ws_{to_id}_{int(datetime.datetime.now().timestamp()*1000)}",
            "method": "send",
            "params": {"channel": "zalo-ming-ai", "to": str(to_id), "message": message_text}
        }))
        s.recv(4096)
        s.close()
        return True
    except Exception:
        return False

def escalate_ai_it_support(reporter_name, source_ctx, issue_text):
    models = get_models()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    deadline_utc = (now_utc + datetime.timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
    deadline_vn = (now_vn + datetime.timedelta(hours=48)).strftime("%d/%m/%Y %H:%M")

    tag_id = get_or_create_tag("IT / AI Support", color=1)
    title = f"[Hỗ trợ ERP/AI] {issue_text.strip()[:70]}"
    desc = (
        f"<p><b>Yêu cầu hỗ trợ / Báo lỗi ERP & AI</b></p>"
        f"<p>• <b>Người báo:</b> {reporter_name}<br/>"
        f"• <b>Nguồn:</b> {source_ctx}<br/>"
        f"• <b>Thời gian:</b> {now_vn.strftime('%d/%m/%Y %H:%M')}<br/>"
        f"• <b>Hạn xử lý (48h):</b> {deadline_vn}<br/>"
        f"• <b>Nội dung chi tiết:</b> {issue_text}</p>"
    )
    tid = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "create",
        [{
            "name": title,
            "project_id": 8,
            "user_ids": [(6, 0, [26])],  # Hồng Hoàng
            "date_deadline": deadline_utc,
            "priority": "1",
            "description": desc,
            "tag_ids": [(6, 0, [tag_id])] if tag_id else False,
        }]
    )
    subscribe_leaders(tid)

    NL = chr(10)
    core_msg = (
        f"🚨 [YÊU CẦU HỖ TRỢ ERP / AI - TASK #{tid}]{NL}{NL}"
        f"@Hồng Hoàng có yêu cầu hỗ trợ / báo lỗi mới cần xử lý trong 48 giờ (Hạn: {deadline_vn}):{NL}"
        f"• Người gửi: {reporter_name} ({source_ctx}){NL}"
        f"• Nội dung: {issue_text}{NL}"
        f"• Link Odoo: https://erp.mingcoffeemore.com/odoo/project/8/tasks/{tid}{NL}{NL}"
        f"✨ Tự do, Gắn kết, Hiệu suất."
    )
    dm_hoang = (
        f"⏰ [ĐÔN ĐỐC HỖ TRỢ ERP / AI - TASK #{tid}]{NL}{NL}"
        f"Chào Hồng Hoàng, hệ thống vừa tiếp nhận yêu cầu hỗ trợ từ {reporter_name} ({source_ctx}) và giao Task #{tid} cho bạn (hạn 48h đến {deadline_vn}):{NL}"
        f"\"{issue_text}\"{NL}{NL}"
        f"Bạn kiểm tra xử lý sớm và cập nhật hoàn tất trên Odoo nhé!"
    )
    dm_ceo = (
        f"📌 [BÁO CÁO TẠO TASK HỖ TRỢ ERP/AI - #{tid}]{NL}"
        f"• Người báo: {reporter_name} ({source_ctx}){NL}"
        f"• Phụ trách: Hồng Hoàng (Hạn 48h: {deadline_vn}){NL}"
        f"• Nội dung: {issue_text[:150]}"
    )

    ok_core = _send_ws_msg("7937926048680102404", core_msg)
    ok_hoang = _send_ws_msg("131714954850459646", dm_hoang)
    ok_ceo = _send_ws_msg("3322195382887364919", dm_ceo)

    print(json.dumps({
        "status": "success",
        "task_id": tid,
        "deadline_vn": deadline_vn,
        "notified_core_group": ok_core,
        "notified_hong_hoang_dm": ok_hoang,
        "notified_ceo_dm": ok_ceo,
    }, ensure_ascii=False, indent=2))

def comment_task(task_id, emp_identifier, comment_text):
    models = get_models()
    task_id = int(task_id)
    now_vn = get_vn_time()
    emp_info = find_employee(emp_identifier) if emp_identifier else None
    who = emp_info["name"] if emp_info else (emp_identifier or "Nhân sự")
    body = f"💬 <b>[Bình luận / Hỗ trợ qua Zalo]</b><br/>• <b>Nhân sự:</b> {who}<br/>• <b>Thời gian:</b> {now_vn}<br/>• <b>Nội dung:</b> {comment_text}"
    models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "message_post",
        [[task_id]],
        {"body": body, "message_type": "comment", "subtype_xmlid": "mail.mt_comment"}
    )
    print(json.dumps({"status": "success", "task_id": task_id, "author": who, "message": f"Đã ghi chú lên Chatter của Task #{task_id}."}, ensure_ascii=False))

def _send_ceo_dm_ws(message_text):
    import base64, hashlib, os, socket, struct
    token = os.environ.get("GOCLAW_GATEWAY_TOKEN", "")
    if not token:
        return False
    try:
        s = socket.create_connection(("127.0.0.1", 18790), timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET /ws HTTP/1.1\r\n"
            "Host: 127.0.0.1:18790\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        s.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk

        def send_frame(payload_str):
            data = payload_str.encode("utf-8")
            mask = os.urandom(4)
            header = bytearray([0x81])
            n = len(data)
            if n < 126:
                header.append(0x80 | n)
            elif n < 65536:
                header.append(0x80 | 126)
                header.extend(struct.pack("!H", n))
            else:
                header.append(0x80 | 127)
                header.extend(struct.pack("!Q", n))
            header.extend(mask)
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            s.sendall(bytes(header) + masked)

        send_frame(json.dumps({"type": "req", "id": "auth", "method": "connect", "params": {"token": token, "user_id": "system"}}))
        s.recv(4096)
        for uid_target in ["3322195382887364919", "4389254476838983876", "131714954850459646"]:
            send_frame(json.dumps({
                "type": "req",
                "id": f"ceo_{uid_target}_{int(datetime.datetime.now().timestamp()*1000)}",
                "method": "send",
                "params": {"channel": "zalo-ming-ai", "to": uid_target, "message": message_text}
            }))
            s.recv(4096)
        s.close()
        return True
    except Exception:
        return False

def complete_task(task_id, emp_identifier=None, note=""):
    models = get_models()
    task_id = int(task_id)
    now_vn = get_vn_time()
    emp_info = find_employee(emp_identifier) if emp_identifier else None
    
    vals = {
        "stage_id": 6, # Hoàn tất
        "state": "1_done"
    }
    
    tag_ok = get_or_create_tag("Đạt chuẩn", color=10)
    if tag_ok:
        vals["tag_ids"] = [(4, tag_ok)]
    
    if emp_info and emp_info.get("user_id"):
        vals["user_ids"] = [(4, emp_info["user_id"])]
        
    models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "write",
        [[task_id], vals]
    )
    
    # Post chatter
    chatter_msg = f"✅ <b>Hoàn tất checklist qua Zalo</b><br/>- Thời gian hoàn tất: {now_vn}"
    if emp_info:
        chatter_msg += f"<br/>- Nhân sự hoàn tất: <b>{emp_info['name']}</b> ({emp_info['phone']})"
    if note:
        chatter_msg += f"<br/>- Ghi chú / Số liệu báo cáo: {note}"
        
    try:
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "message_post",
            [[task_id]],
            {"body": chatter_msg, "message_type": "comment"}
        )
    except Exception:
        pass

    print(json.dumps({
        "status": "success",
        "task_id": task_id,
        "completed_by": emp_info["name"] if emp_info else "Nhân viên",
        "message": f"Task #{task_id} đã cập nhật sang trạng thái Hoàn tất trên Odoo ERP."
    }, ensure_ascii=False, indent=2))

def flag_anomaly(task_id_or_branch, title, emp_identifier, reason, metrics=""):
    """
    Flags a task as suspicious or anomalous (Anti-Fraud mechanism):
    - Sets state to '02_changes_requested' (Cần đối soát / Yêu cầu thay đổi)
    - Sets priority to '1' (Cắm sao ưu tiên cảnh báo đỏ)
    - Adds red tag 'Nghi vấn báo ảo'
    - Posts high-visibility alert to Odoo chatter for Store Manager / CEO
    """
    models = get_models()
    now_vn = get_vn_time()
    emp_info = find_employee(emp_identifier) if emp_identifier else None
    emp_name = emp_info["name"] if emp_info else str(emp_identifier)
    
    # Check if first arg is an existing task ID
    task_id = None
    try:
        task_id = int(task_id_or_branch)
    except ValueError:
        pass
        
    tag_fraud = get_or_create_tag("Nghi vấn báo ảo", color=1) # Red tag
    tag_anomaly = get_or_create_tag("Báo cáo bất thường", color=2) # Orange tag
    
    if task_id:
        # Existing task update
        vals = {
            "state": "02_changes_requested",
            "priority": "1"
        }
        tag_commands = []
        if tag_fraud:
            tag_commands.append((4, tag_fraud))
        if tag_anomaly:
            tag_commands.append((4, tag_anomaly))
        if tag_commands:
            vals["tag_ids"] = tag_commands
        if emp_info and emp_info.get("user_id"):
            vals["user_ids"] = [(4, emp_info["user_id"])]
            
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[task_id], vals])
    else:
        # Create new flagged task in branch project
        branch = task_id_or_branch
        pid = find_project_id(branch)
        new_vals = {
            "name": f"⚠️ [CẢNH BÁO] {title.strip()}",
            "project_id": pid,
            "stage_id": 1,
            "state": "02_changes_requested",
            "priority": "1",
            "description": f"<p style='color:red;'><strong>CẢNH BÁO BẤT THƯỜNG / NGHI VẤN GIAN LẬN BÁO CÁO</strong></p><p><strong>Nhân sự:</strong> {emp_name}<br/><strong>Lý do:</strong> {reason}<br/><strong>Số liệu ghi nhận:</strong> {metrics}<br/><strong>Thời gian:</strong> {now_vn}</p>"
        }
        tag_commands = []
        if tag_fraud:
            tag_commands.append((4, tag_fraud))
        if tag_anomaly:
            tag_commands.append((4, tag_anomaly))
        if tag_commands:
            new_vals["tag_ids"] = tag_commands
        if emp_info and emp_info.get("user_id"):
            new_vals["user_ids"] = [(4, emp_info["user_id"])]
            
        task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [new_vals])

    # Chatter high-visibility alert
    alert_chatter = (
        f"🚨 <b style='color:#dc3545;'>[CẢNH BÁO BẤT THƯỜNG / NGHI VẤN BÁO ẢO]</b><br/>"
        f"- <b>Nhân sự:</b> {emp_name} ({emp_info['phone'] if emp_info else 'Zalo'})<br/>"
        f"- <b>Hạng mục:</b> {title}<br/>"
        f"- <b>Lý do nghi vấn:</b> <span style='color:#dc3545;'>{reason}</span><br/>"
        f"- <b>Số liệu/Phản hồi:</b> {metrics if metrics else 'Không có hoặc sai chuẩn'}<br/>"
        f"- <b>Thời gian ghi nhận:</b> {now_vn}<br/>"
        f"⚠️ <i>Đề nghị Cửa hàng trưởng kiểm tra lại camera quầy hoặc đối soát thực tế trước khi xác nhận hoàn thành ca.</i>"
    )
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": alert_chatter, "message_type": "comment"})
    except Exception:
        pass

    print(json.dumps({
        "status": "flagged",
        "task_id": task_id,
        "title": title,
        "employee": emp_name,
        "state": "02_changes_requested",
        "priority": "1 (Star Alert)",
        "tags": ["Nghi vấn báo ảo", "Báo cáo bất thường"],
        "reason": reason,
        "message": f"Task #{task_id} đã bị CẮM CỜ CẢNH BÁO (Flagged) trên Odoo ERP do nghi vấn gian lận/bất thường."
    }, ensure_ascii=False, indent=2))

def sync_checklist(branch, title, emp_identifier, status="done", note=""):
    """
    High-level smart sync for staff checklist with Anti-Fraud routing:
    - If status is 'flagged', 'suspicious', 'bat_thuong' -> routes to flag_anomaly()
    - If status is 'done' -> searches or creates task, tags 'Đạt chuẩn', records metrics in chatter.
    """
    models = get_models()
    pid = find_project_id(branch)
    emp_info = find_employee(emp_identifier) if emp_identifier else None
    now_vn = get_vn_time()
    
    clean_status = status.lower().strip()
    if clean_status in ["flag", "flagged", "anomaly", "bat_thuong", "nghi_van", "gian_lan"]:
        flag_anomaly(branch, title, emp_identifier, reason=note or "Nghi vấn báo cáo ảo hoặc sai số chuẩn", metrics=note)
        return

    # Search today's task matching title
    existing = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["project_id", "=", pid], ["name", "ilike", title.strip()]]],
        {"fields": ["id", "name", "stage_id", "state"], "limit": 1, "order": "id desc"}
    )
    
    tag_ok = get_or_create_tag("Đạt chuẩn", color=10) # Green
    
    if existing:
        task_id = existing[0]["id"]
        vals = {}
        if clean_status in ["done", "hoantat", "hoàn tất", "ok"]:
            vals["stage_id"] = 6 # Hoàn tất
            vals["state"] = "1_done"
            vals["priority"] = "0"
            if tag_ok:
                vals["tag_ids"] = [(4, tag_ok)]
        if emp_info and emp_info.get("user_id"):
            vals["user_ids"] = [(4, emp_info["user_id"])]
            
        if vals:
            models.execute_kw(
                ODOO_DB, ODOO_UID, ODOO_API_KEY,
                "project.task", "write",
                [[task_id], vals]
            )
            
        chatter = f"✅ <b>Checklist ca được đồng bộ từ Zalo</b><br/>- Nhân viên: <b>{emp_info['name'] if emp_info else emp_identifier}</b><br/>- Trạng thái: Hoàn tất<br/>- Thời gian: {now_vn}"
        if note:
            chatter += f"<br/>- Số liệu / Ghi chú xác thực: {note}"
        try:
            models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter, "message_type": "comment"})
        except Exception:
            pass
            
        print(json.dumps({
            "status": "success",
            "action": "updated",
            "task_id": task_id,
            "title": existing[0]["name"],
            "branch": branch,
            "employee": emp_info["name"] if emp_info else emp_identifier,
            "stage": "Hoàn tất",
            "message": f"Đã đồng bộ hoàn tất checklist #{task_id} lên Odoo ERP cho {emp_info['name'] if emp_info else emp_identifier}."
        }, ensure_ascii=False, indent=2))
        return
        
    # If not existing, create directly
    is_done = clean_status in ["done", "hoantat", "hoàn tất", "ok"]
    new_vals = {
        "name": title.strip(),
        "project_id": pid,
        "stage_id": 6 if is_done else 1,
        "state": "1_done" if is_done else "01_in_progress",
        "priority": "0",
        "description": f"<p>{note}</p><p><strong>Nhân sự:</strong> {emp_info['name'] if emp_info else emp_identifier}<br/><strong>Thời gian:</strong> {now_vn}</p>"
    }
    if is_done and tag_ok:
        new_vals["tag_ids"] = [(4, tag_ok)]
    if emp_info and emp_info.get("user_id"):
        new_vals["user_ids"] = [(4, emp_info["user_id"])]
        
    task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [new_vals])
    
    chatter = f"✅ <b>Checklist ca mới đồng bộ từ Zalo</b><br/>- Nhân viên: <b>{emp_info['name'] if emp_info else emp_identifier}</b><br/>- Trạng thái: {'Hoàn tất' if is_done else 'Đang xử lý'}<br/>- Thời gian: {now_vn}"
    if note:
        chatter += f"<br/>- Số liệu / Ghi chú xác thực: {note}"
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter, "message_type": "comment"})
    except Exception:
        pass

    print(json.dumps({
        "status": "success",
        "action": "created",
        "task_id": task_id,
        "title": title.strip(),
        "branch": branch,
        "employee": emp_info["name"] if emp_info else emp_identifier,
        "stage": "Hoàn tất" if is_done else "Đang xử lý",
        "message": f"Tạo mới và đồng bộ checklist #{task_id} lên Odoo ERP cho {emp_info['name'] if emp_info else emp_identifier}."
    }, ensure_ascii=False, indent=2))

def verify_metrics(metric_type, value_str):
    """
    Validates operational metrics against Ming Coffee F&B Golden Standards:
    - tu_dong: -18.0 to -14.0 C
    - tu_mat: 2.0 to 5.0 C
    - noi_hoi: 1.1 to 1.3 bar
    - chiet_xuat: 8.5 to 9.5 bar
    - shot_time: 25.0 to 30.0 seconds
    - dose_yield: 18.0 - 18.5g in -> 36.0 - 38.0g out
    """
    standards = {
        "tu_dong": {"name": "Nhiệt độ Tủ Đông", "min": -18.0, "max": -14.0, "unit": "°C"},
        "tu_mat": {"name": "Nhiệt độ Tủ Mát Quầy Bar", "min": 2.0, "max": 5.0, "unit": "°C"},
        "noi_hoi": {"name": "Áp suất Nồi hơi (Boiler)", "min": 1.1, "max": 1.3, "unit": "bar"},
        "chiet_xuat": {"name": "Áp suất Chiết xuất (Pump)", "min": 8.5, "max": 9.5, "unit": "bar"},
        "shot_time": {"name": "Thời gian Chiết xuất Espresso", "min": 25.0, "max": 30.0, "unit": "giây"},
        "shot_out": {"name": "Lượng Espresso Chiết xuất", "min": 35.0, "max": 38.0, "unit": "g"}
    }
    
    mtype = metric_type.lower().strip()
    rule = standards.get(mtype)
    if not rule:
        print(json.dumps({
            "status": "error",
            "message": f"Loại thông số '{metric_type}' không tồn tại trong chuẩn quy định. Danh sách chuẩn: {list(standards.keys())}"
        }, ensure_ascii=False, indent=2))
        return

    try:
        val = float(value_str.replace("°C", "").replace("bar", "").replace("g", "").replace("s", "").strip())
    except ValueError:
        print(json.dumps({
            "status": "invalid",
            "valid": False,
            "metric": rule["name"],
            "input": value_str,
            "message": f"Không thể phân tích giá trị số từ '{value_str}'."
        }, ensure_ascii=False, indent=2))
        return

    is_valid = rule["min"] <= val <= rule["max"]
    result = {
        "status": "success",
        "valid": is_valid,
        "metric": rule["name"],
        "input_value": val,
        "standard_range": f"{rule['min']} ~ {rule['max']} {rule['unit']}",
        "message": "Thông số chuẩn xác và đạt tiêu chuẩn chất lượng." if is_valid else f"Thông số BẤT THƯỜNG! Nằm ngoài dải chuẩn an toàn ({rule['min']} ~ {rule['max']} {rule['unit']}). Cần kiểm tra ngay!"
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

def get_staff_tasks(emp_identifier):
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        print(json.dumps({"status": "error", "message": f"Không tìm thấy nhân viên: {emp_identifier}"}, ensure_ascii=False, indent=2))
        return
        
    user_id = emp_info.get("user_id")
    if not user_id:
        print(json.dumps({"status": "error", "message": f"Nhân viên {emp_info['name']} chưa liên kết tài khoản Odoo."}, ensure_ascii=False, indent=2))
        return
        
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["user_ids", "in", [user_id]]]],
        {"fields": ["id", "name", "project_id", "stage_id", "state", "priority", "create_date", "write_date"], "limit": 10, "order": "id desc"}
    )
    print(json.dumps({
        "status": "success",
        "employee": emp_info["name"],
        "phone": emp_info["phone"],
        "tasks_count": len(tasks),
        "data": tasks
    }, ensure_ascii=False, indent=2))

def onboard_employee(name, phone, email, branch_code, work_schedule=""):
    models = get_models()
    existing = find_employee(phone) or find_employee(email)
    if existing:
        print(json.dumps({
            "status": "exists",
            "employee_id": existing["id"],
            "name": existing["name"],
            "message": f"Nhân viên đã tồn tại trên Odoo ERP (ID: {existing['id']})."
        }, ensure_ascii=False, indent=2))
        return

    b_clean = branch_code.upper().strip()
    dept_map = {
        "A3": "Ming A3 (Liên Hương)",
        "MING-A3": "Ming A3 (Liên Hương)",
        "MING A3": "Ming A3 (Liên Hương)",
        "LH": "Ming Liên Hương",
        "MING-LH": "Ming Liên Hương",
        "MING LIÊN HƯƠNG": "Ming Liên Hương",
        "PR": "Ming Phan Rí",
        "MING-PR": "Ming Phan Rí",
        "MING PHAN RÍ": "Ming Phan Rí",
        "LD": "GOO-LD",
        "GOO-LD": "GOO-LD",
        "A2": "GOO-A2",
        "GOO-A2": "GOO-A2",
        "PT": "Chi nhánh GOO Phước Thể",
        "GOO-PT": "Chi nhánh GOO Phước Thể",
        "GOO PT": "Chi nhánh GOO Phước Thể",
        "PHƯỚC THỂ": "Chi nhánh GOO Phước Thể",
        "PHUOC THE": "Chi nhánh GOO Phước Thể"
    }
    target_dept_name = dept_map.get(b_clean, branch_code)
    depts = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.department", "search_read",
        [[["name", "ilike", target_dept_name]]],
        {"fields": ["id", "name"]}
    )
    dept_id = depts[0]["id"] if depts else False
    dept_name = depts[0]["name"] if depts else target_dept_name

    user_vals = {
        "name": name,
        "login": email if email else phone,
        "email": email,
        "groups_id": [(6, 0, [1])]
    }
    try:
        user_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "res.users", "create", [user_vals])
    except Exception:
        users = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "res.users", "search_read", [[["login", "=", email if email else phone]]], {"fields": ["id"]})
        user_id = users[0]["id"] if users else False

    emp_vals = {
        "name": name,
        "work_phone": phone,
        "mobile_phone": phone,
        "work_email": email,
        "department_id": dept_id,
        "additional_note": f"Lịch làm việc / Ca: {work_schedule}" if work_schedule else "",
    }
    if user_id:
        emp_vals["user_id"] = user_id

    emp_id = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "create",
        [emp_vals]
    )

    now_vn = get_vn_time()
    chatter_msg = f"🎉 <b>Chào mừng nhân sự mới vào hệ thống Ming Coffee!</b><br/>- Họ tên: <b>{name}</b><br/>- SĐT: {phone}<br/>- Chi nhánh: {dept_name}<br/>- Ca/Lịch làm: {work_schedule}<br/>- Thời gian: {now_vn}"
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "hr.employee", "message_post", [[emp_id]], {"body": chatter_msg, "message_type": "comment"})
    except Exception:
        pass

    print(json.dumps({
        "status": "success",
        "employee_id": emp_id,
        "user_id": user_id,
        "name": name,
        "phone": phone,
        "email": email,
        "department": dept_name,
        "work_schedule": work_schedule,
        "message": f"Tạo hồ sơ nhân viên thành công trên Odoo ERP (ID: {emp_id})."
    }, ensure_ascii=False, indent=2))

def search_employee(query):
    models = get_models()
    query = query.strip()
    domain = ["|", "|", "|", ["name", "ilike", query], ["work_phone", "ilike", query], ["mobile_phone", "ilike", query], ["work_email", "ilike", query]]
    employees = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "search_read",
        [domain],
        {"fields": ["id", "name", "work_phone", "mobile_phone", "work_email", "department_id", "job_title", "user_id"]}
    )
    print(json.dumps({"status": "success", "count": len(employees), "data": employees}, ensure_ascii=False, indent=2))


def add_recognition(employee_name, reason, tag="Tuyên dương"):
    """
    Ghi nhận hành động tích cực / tuyên dương / điểm cộng vào Chatter hồ sơ nhân sự trên Odoo ERP.
    """
    emp = find_employee(employee_name)
    if not emp:
        print(json.dumps({
            "status": "error",
            "message": f"Không tìm thấy nhân viên '{employee_name}' trên hệ thống Odoo để ghi nhận. Vui lòng kiểm tra lại họ tên hoặc tạo hồ sơ nhân viên trước."
        }, ensure_ascii=False, indent=2))
        return

    models = get_models()
    now_vn = get_vn_time()
    dept = emp.get("department") or "Ming Coffee"
    chatter_body = f"""
    🌟 <b>[ĐIỂM CỘNG - TUYÊN DƯƠNG CA LÀM VIỆC]</b><br/>
    - <b>Nhân sự:</b> {emp['name']}<br/>
    - <b>Chi nhánh:</b> {dept}<br/>
    - <b>Phân loại:</b> {tag}<br/>
    - <b>Hành động ghi nhận:</b> {reason}<br/>
    - <b>Thời gian ghi nhận:</b> {now_vn}<br/>
    - <b>Người ghi nhận:</b> Ban Điều Hành / CEO
    """
    try:
        msg_id = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "hr.employee", "message_post",
            [[emp["id"]]],
            {"body": chatter_body, "message_type": "comment", "subtype_xmlid": "mail.mt_comment"}
        )
        print(json.dumps({
            "status": "success",
            "employee_id": emp["id"],
            "employee_name": emp["name"],
            "department": dept,
            "message_id": msg_id,
            "message": f"Đã cập nhật điểm cộng và tuyên dương vào hồ sơ nhân sự của {emp['name']} trên hệ thống Odoo thành công."
        }, ensure_ascii=False, indent=2))
    except Exception as e:
        print(json.dumps({
            "status": "error",
            "message": f"Lỗi khi gửi ghi nhận lên Odoo: {str(e)}"
        }, ensure_ascii=False, indent=2))


def check_shift_compliance(branch, shift_type="open"):
    """
    Kiểm tra xem ca làm việc hôm nay của chi nhánh đã hoàn tất checklist và gửi số liệu chưa.
    shift_type: 'open' (Mở ca 06:30) hoặc 'close' (Đóng ca 22:00).
    """
    models = get_models()
    pid = find_project_id(branch)
    today = datetime.date.today().strftime("%Y-%m-%d")
    
    title_keyword = "Mở Ca" if str(shift_type).lower() in ["open", "mở ca", "mo_ca", "sang"] else "Đóng Ca"
    
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["project_id", "=", pid], ["name", "ilike", title_keyword], ["create_date", ">=", today]]],
        {"fields": ["id", "name", "stage_id", "state", "user_ids", "write_date", "description"], "limit": 1}
    )
    
    if not tasks:
        print(json.dumps({
            "status": "missing",
            "branch": branch,
            "shift_type": shift_type,
            "message": f"Chưa có báo cáo checklist {title_keyword} cho chi nhánh {branch} hôm nay ({today})."
        }, ensure_ascii=False, indent=2))
        return False
        
    t = tasks[0]
    is_done = t.get("state") == "1_done"
    print(json.dumps({
        "status": "completed" if is_done else "in_progress",
        "task_id": t["id"],
        "title": t["name"],
        "branch": branch,
        "shift_type": shift_type,
        "is_done": is_done,
        "assigned_user": t.get("user_ids"),
        "last_update": t.get("write_date"),
        "message": f"Checklist {title_keyword} của {branch} hiện đang: {'ĐÃ HOÀN TẤT' if is_done else 'ĐANG XỬ LÝ (CHƯA HOÀN TẤT)'}."
    }, ensure_ascii=False, indent=2))
    return is_done

def escalate_shift(branch, shift_type="open", level="1", reason=""):
    """
    Kích hoạt ma trận leo thang (Escalation Matrix) cho ca làm việc bị trễ:
    - Level 1 (Nhắc nhở ca trực - T+15m): Tạo/Ghi chú task Odoo, yêu cầu khẩn cấp nộp số liệu.
    - Level 2 (Báo động CHT - T+30m): Set Priority=1 (High), Stage=Changes Requested/Warning, ghi cảnh báo đỏ.
    - Level 3 (Báo động CEO - T+45m): Cắm cờ Anomaly, ghi nhận biên bản vi phạm vận hành lên Odoo.
    """
    models = get_models()
    pid = find_project_id(branch)
    today = datetime.date.today().strftime("%Y-%m-%d")
    now_vn = get_vn_time()
    
    title_keyword = "Mở Ca" if str(shift_type).lower() in ["open", "mở ca", "mo_ca", "sang"] else "Đóng Ca"
    task_title = f"Checklist {title_keyword} - {branch} - {today}"
    
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["project_id", "=", pid], ["name", "ilike", title_keyword], ["create_date", ">=", today]]],
        {"fields": ["id", "name", "stage_id", "state", "priority"], "limit": 1}
    )
    
    lvl = str(level).strip()
    tag_name = f"Leo thang Level {lvl}"
    tag_id = get_or_create_tag(tag_name, color=1 if lvl in ["2", "3"] else 2)
    
    if tasks:
        task_id = tasks[0]["id"]
    else:
        new_task = {
            "name": task_title,
            "project_id": pid,
            "stage_id": 1,
            "state": "01_in_progress",
            "priority": "1" if lvl in ["2", "3"] else "0",
            "description": f"<p>Tự động tạo từ ma trận leo thang trễ hạn {title_keyword}.</p>"
        }
        task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [new_task])
        
    write_vals = {"priority": "1" if lvl in ["2", "3"] else "0"}
    if tag_id:
        write_vals["tag_ids"] = [(4, tag_id)]
    models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[task_id], write_vals])
    
    chatter_msg = f"""
    ⚠️ <b>[CẢNH BÁO LEO THANG VẬN HÀNH - LEVEL {lvl}]</b><br/>
    - <b>Hạng mục:</b> {task_title}<br/>
    - <b>Mức độ:</b> Level {lvl} ({'Nhắc nhở ca trực' if lvl == '1' else 'Báo động CHT' if lvl == '2' else 'Báo cáo CEO vi phạm'})<br/>
    - <b>Lý do:</b> {reason or 'Quá hạn checklist nhưng chưa có số liệu / bằng chứng hoàn tất'}<br/>
    - <b>Thời gian:</b> {now_vn}
    """
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter_msg, "message_type": "comment"})
    except Exception:
        pass
        
    print(json.dumps({
        "status": "success",
        "action": "escalated",
        "level": lvl,
        "task_id": task_id,
        "branch": branch,
        "message": f"Đã kích hoạt leo thang Level {lvl} thành công cho {branch} trên Odoo ERP."
    }, ensure_ascii=False, indent=2))




TODO_DB_PATH = "/app/workspace/.media/daily_todos.sqlite"
TODO_PROJECT_ID = 10
TODO_PILOT_USERS = {
    "3322195382887364919": {"name": "Vương Minh", "odoo_uid": 10, "team": "CEO"},
    "2286546296357169558": {"name": "Hoàng Ngọc", "odoo_uid": 25, "team": "Marketing"},
    "800492525149003062": {"name": "Nguyễn Thị Hồng Vân", "odoo_uid": 12, "team": "Marketing"},
    "7832478623954621343": {"name": "Trang Tran", "odoo_uid": 33, "team": "Marketing"},
    "5428716344187981947": {"name": "Huỳnh Nguyệt", "odoo_uid": 15, "team": "R&D"},
    "131714954850459646": {"name": "Hồng Hoàng", "odoo_uid": 26, "team": "IT Dev"},
    "4218136593749622436": {"name": "Phùng Văn Luyện", "odoo_uid": 11, "team": "Sản Xuất"},
}

def _init_todo_db():
    import sqlite3
    conn = sqlite3.connect(TODO_DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zalo_uid TEXT NOT NULL,
            staff_name TEXT NOT NULL,
            work_date TEXT NOT NULL,
            item_index INTEGER NOT NULL,
            title TEXT NOT NULL,
            weight_pct INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            rescheduled_to TEXT,
            odoo_task_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(zalo_uid, work_date, item_index)
        )
    """)
    conn.commit()
    return conn

def todo_create_batch(zalo_uid, items_json):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    work_date = now_vn.strftime("%Y-%m-%d")
    now_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")
    items = json.loads(items_json) if isinstance(items_json, str) else items_json

    total_pct = sum(int(it["weight_pct"]) for it in items)
    if total_pct != 100:
        print(json.dumps({"status": "error", "error": f"Tổng tỷ trọng hiện tại là {total_pct}%, phải bằng 100%.", "total_pct": total_pct}, ensure_ascii=False))
        return

    user_info = TODO_PILOT_USERS.get(str(zalo_uid), {"name": str(zalo_uid), "odoo_uid": None, "team": "General"})
    models = get_models()
    tag_id = get_or_create_tag("To-Do Ngày", color=2)
    conn = _init_todo_db()

    # Clear existing pending items for today if user re-submits their daily plan
    conn.execute("DELETE FROM daily_todos WHERE zalo_uid = ? AND work_date = ? AND status = 'pending'", (str(zalo_uid), work_date))

    created = []
    for idx, it in enumerate(items, start=1):
        title = it["title"].strip()
        pct = int(it["weight_pct"])
        task_vals = {
            "name": f"[{pct}%] {title}",
            "project_id": TODO_PROJECT_ID,
            "date_deadline": f"{work_date} 17:00:00",
            "description": f"To-Do Ngày {work_date} | Nhân sự: {user_info['name']} | Tỷ trọng: {pct}%",
            "tag_ids": [(6, 0, [tag_id])] if tag_id else False,
        }
        if user_info.get("odoo_uid"):
            task_vals["user_ids"] = [(6, 0, [user_info["odoo_uid"]])]
        tid = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [task_vals])
        conn.execute(
            "INSERT OR REPLACE INTO daily_todos (zalo_uid, staff_name, work_date, item_index, title, weight_pct, status, odoo_task_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)",
            (str(zalo_uid), user_info["name"], work_date, idx, title, pct, tid, now_str, now_str)
        )
        created.append({"index": idx, "title": title, "weight_pct": pct, "odoo_task_id": tid})

    conn.commit()
    conn.close()
    print(json.dumps({"status": "success", "work_date": work_date, "staff": user_info["name"], "total_pct": 100, "items": created}, ensure_ascii=False, indent=2))

def todo_list_today(zalo_uid):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    work_date = now_vn.strftime("%Y-%m-%d")
    now_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")
    conn = _init_todo_db()
    rows = conn.execute(
        "SELECT item_index, title, weight_pct, status, odoo_task_id FROM daily_todos WHERE zalo_uid = ? AND work_date = ? ORDER BY item_index",
        (str(zalo_uid), work_date)
    ).fetchall()

    # Sync real-time state from Odoo so tasks ticked Done directly in Odoo are never re-reminded
    tids = [r[4] for r in rows if r[4] and r[3] == "pending"]
    odoo_states = {}
    if tids:
        try:
            models = get_models()
            otasks = models.execute_kw(
                ODOO_DB, ODOO_UID, ODOO_API_KEY,
                "project.task", "read",
                [tids],
                {"fields": ["id", "state"]}
            )
            odoo_states = {t["id"]: t.get("state") for t in otasks}
        except Exception:
            pass

    items = []
    for idx, title, pct, st, tid in rows:
        ost = odoo_states.get(tid)
        if st == "pending" and ost:
            if ost in ["1_done", "1_approved", "done"]:
                st = "done"
                conn.execute("UPDATE daily_todos SET status = 'done', updated_at = ? WHERE zalo_uid = ? AND work_date = ? AND item_index = ?", (now_str, str(zalo_uid), work_date, idx))
            elif ost in ["1_canceled", "cancel"]:
                st = "cancelled"
                conn.execute("UPDATE daily_todos SET status = 'cancelled', updated_at = ? WHERE zalo_uid = ? AND work_date = ? AND item_index = ?", (now_str, str(zalo_uid), work_date, idx))
        items.append({"index": idx, "title": title, "weight_pct": pct, "status": st, "odoo_task_id": tid})

    conn.commit()
    conn.close()
    print(json.dumps({"status": "success", "work_date": work_date, "items": items}, ensure_ascii=False, indent=2))

def todo_close_day(zalo_uid, updates_json):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    work_date = now_vn.strftime("%Y-%m-%d")
    now_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")
    updates = json.loads(updates_json) if isinstance(updates_json, str) else updates_json

    models = get_models()
    conn = _init_todo_db()
    for u in updates:
        idx = int(u["index"])
        st = u["status"] # done | cancelled | rescheduled
        resched_days = int(u.get("days", 1))
        row = conn.execute(
            "SELECT odoo_task_id, title, weight_pct FROM daily_todos WHERE zalo_uid = ? AND work_date = ? AND item_index = ?",
            (str(zalo_uid), work_date, idx)
        ).fetchone()
        if not row:
            continue
        tid, title, pct = row
        resched_date = None
        if st == "done":
            if tid:
                models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[tid], {"state": "1_done"}])
        elif st == "cancelled":
            if tid:
                models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[tid], {"state": "1_canceled"}])
        elif st == "rescheduled":
            resched_date = (now_vn + datetime.timedelta(days=resched_days)).strftime("%Y-%m-%d")
            if tid:
                models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[tid], {"date_deadline": f"{resched_date} 17:00:00"}])
        conn.execute(
            "UPDATE daily_todos SET status = ?, rescheduled_to = ?, updated_at = ? WHERE zalo_uid = ? AND work_date = ? AND item_index = ?",
            (st, resched_date, now_str, str(zalo_uid), work_date, idx)
        )
    conn.commit()
    rows = conn.execute(
        "SELECT item_index, title, weight_pct, status, rescheduled_to FROM daily_todos WHERE zalo_uid = ? AND work_date = ? ORDER BY item_index",
        (str(zalo_uid), work_date)
    ).fetchall()
    conn.close()

    score = sum(r[2] for r in rows if r[3] == "done")
    summary = [{"index": r[0], "title": r[1], "weight_pct": r[2], "status": r[3], "rescheduled_to": r[4]} for r in rows]
    print(json.dumps({"status": "success", "work_date": work_date, "daily_score_pct": score, "items": summary}, ensure_ascii=False, indent=2))

def todo_monthly_score(month_str=None):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    if not month_str:
        month_str = now_vn.strftime("%Y-%m")
    elif "/" in month_str:
        m, y = month_str.split("/")
        month_str = f"{y}-{m.zfill(2)}"
    conn = _init_todo_db()
    rows = conn.execute(
        "SELECT staff_name, work_date, SUM(CASE WHEN status = 'done' THEN weight_pct ELSE 0 END) AS day_score FROM daily_todos WHERE work_date LIKE ? GROUP BY staff_name, work_date",
        (f"{month_str}%",)
    ).fetchall()
    conn.close()

    by_staff = {}
    for name, wdate, dscore in rows:
        by_staff.setdefault(name, []).append(dscore)
    board = [
        {"staff": name, "days_logged": len(scores), "avg_score_pct": round(sum(scores) / len(scores), 1)}
        for name, scores in sorted(by_staff.items())
    ]
    print(json.dumps({"status": "success", "month": month_str, "leaderboard": board}, ensure_ascii=False, indent=2))


def log_contribution(employee_name, source_ctx, content):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    now_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")
    kb_path = "/app/workspace/company_kb/dong_gop_nhan_su.md"
    entry = f"- **[{now_str}]** **{employee_name}** ({source_ctx}): {content.strip()}\n"
    try:
        with open(kb_path, "a", encoding="utf-8") as f:
            f.write(entry)
    except Exception as e:
        print(json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False))
        return
    pt_res = add_interaction_point(employee_name, f"Đóng góp ({source_ctx}): {content[:120]}", source_ctx, 1)
    print(json.dumps({"status": "success", "employee": employee_name, "kb_file": kb_path, "points": pt_res}, ensure_ascii=False))

def add_interaction_point(employee_name, reason="", branch="Ming Coffee", points=1):
    models = get_models()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    month_str = now_vn.strftime("%m/%Y")
    now_vn_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")

    emp = find_employee(employee_name) if employee_name and str(employee_name).lower() != "ẩn danh" else None
    emp_label = emp["name"] if emp else (employee_name or "Nhân viên ẩn danh")
    if emp_label == "Nhân viên ẩn danh":
        return {"status": "skipped", "reason": "anonymous"}

    pid = find_project_id("Vận Hành - Toàn Hệ Thống (Chung)") or 1
    tag_id = get_or_create_tag("Điểm tương tác", color=10)
    task_title = f"[Điểm Tương Tác {month_str}] {emp_label}"

    existing = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["project_id", "=", pid], ["name", "=", task_title]]],
        {"fields": ["id", "allocated_hours", "description"], "limit": 1}
    )

    if existing:
        task_id = existing[0]["id"]
        new_total = float(existing[0].get("allocated_hours") or 0.0) + float(points)
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "write",
            [[task_id], {"allocated_hours": new_total}]
        )
    else:
        new_total = float(points)
        task_vals = {
            "name": task_title,
            "project_id": pid,
            "allocated_hours": new_total,
            "description": f"Theo dõi Điểm thưởng tương tác tháng {month_str} của {emp_label} (tổng hợp từ nhóm MING-Nơi chốn thứ 2).",
            "tag_ids": [(6, 0, [tag_id])] if tag_id else False,
        }
        if emp and emp.get("user_id"):
            uid = emp["user_id"][0] if isinstance(emp["user_id"], list) else emp["user_id"]
            task_vals["user_ids"] = [(6, 0, [uid])]
        task_id = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "create",
            [task_vals]
        )

    models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "message_post",
        [[task_id]],
        {
            "body": f"⭐ <b>+{points} Điểm tương tác</b> ({now_vn_str})<br/>• <b>Chi nhánh:</b> {branch}<br/>• <b>Nội dung:</b> {reason or 'Tương tác Daily HR Pulse'}<br/>• <b>Tổng điểm tháng {month_str}:</b> {int(new_total) if new_total.is_integer() else new_total}",
            "message_type": "comment",
            "subtype_xmlid": "mail.mt_comment"
        }
    )
    return {"status": "success", "task_id": task_id, "employee": emp_label, "month": month_str, "total_points": new_total}

def engagement_monthly_report(month_str=None):
    models = get_models()
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    if not month_str:
        month_str = now_vn.strftime("%m/%Y")
    prefix = f"[Điểm Tương Tác {month_str}] "
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["name", "=like", f"{prefix}%"]]],
        {"fields": ["id", "name", "allocated_hours"], "order": "allocated_hours desc"}
    )
    board = [
        {
            "employee": t["name"].replace(prefix, "", 1),
            "points": int(t["allocated_hours"]) if float(t.get("allocated_hours") or 0).is_integer() else t.get("allocated_hours"),
            "task_id": t["id"],
        }
        for t in tasks
    ]
    print(json.dumps({"status": "success", "month": month_str, "leaderboard": board}, ensure_ascii=False, indent=2))

def log_hr_pulse(branch, employee_name, pillar, sentiment, content, is_confidential=False):
    models = get_models()
    now_vn = get_vn_time()
    emp = find_employee(employee_name) if employee_name and str(employee_name).lower() != "ẩn danh" else None
    
    pillar_map = {
        "A": "Trục A: Công bằng & Minh bạch (Phân ca / Thưởng phạt / Thông báo)",
        "B": "Trục B: Hành xử & Lắng nghe (Tôn trọng lúc đông khách / Phản hồi)",
        "C": "Trục C: Làm gương văn hóa (Đúng hẹn / Nhận lỗi / Chuẩn công thức)",
        "D": "Trục D: Vận hành & Kèm cặp (Ca trơn tru / Hướng dẫn đào tạo)",
        "E": "Trục E: Quan hệ đội ngũ (Tương trợ / Hòa nhập / Giải quyết mâu thuẫn)",
        "T": "Trục T: Cảm nhận & Gắn kết chung"
    }
    pillar_desc = pillar_map.get(str(pillar).upper(), pillar)
    confidential_badge = "🔒 [BẢO MẬT - CHRO & CEO]" if is_confidential else "🌱 [CHIA SẺ NỘI BỘ - HR & CHT]"
    pt_res = add_interaction_point(emp_label, content, branch, 1)
    emp_label = emp["name"] if emp else (employee_name or "Nhân viên ẩn danh")
    
    chatter_body = (
        f"💬 <b>[NHỊP ĐẬP NHÂN SỰ - HR PULSE & GÓC NHÌN BỊ THIẾU]</b><br/>"
        f"- <b>Chi nhánh:</b> {branch}<br/>"
        f"- <b>Nhân sự:</b> {emp_label}<br/>"
        f"- <b>Chủ đề:</b> {pillar_desc}<br/>"
        f"- <b>Mức độ hài lòng / Đánh giá:</b> {sentiment}<br/>"
        f"- <b>Góc nhìn / Ý kiến chia sẻ:</b> {content}<br/>"
        f"- <b>Phân quyền xem:</b> {confidential_badge}<br/>"
        f"- <b>Thời gian ghi nhận:</b> {now_vn}<br/>"
        f"- <b>Kênh tiếp nhận:</b> Ming AI (Giám đốc Nhân sự & HRBP)"
    )
    
    logged_target = []
    if emp:
        try:
            models.execute_kw(
                ODOO_DB, ODOO_UID, ODOO_API_KEY,
                "hr.employee", "message_post",
                [[emp["id"]]],
                {"body": chatter_body, "message_type": "comment", "subtype_xmlid": "mail.mt_comment"}
            )
            logged_target.append(f"Hồ sơ nhân viên {emp['name']}")
        except Exception:
            pass

    pid = find_project_id(branch)
    try:
        tag_id = get_or_create_tag("HR Pulse", color=4)
        task_data = {
            "name": f"[HR Insight] {str(pillar_desc)[:25]} - {branch}",
            "project_id": pid,
            "description": chatter_body,
            "tag_ids": [(6, 0, [tag_id])] if tag_id else False
        }
        task_id = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "create",
            [task_data]
        )
        logged_target.append(f"Dự án Odoo (Task #{task_id})")
    except Exception:
        pass

    print(json.dumps({
        "status": "success",
        "branch": branch,
        "employee": emp_label,
        "pillar": pillar_desc,
        "sentiment": sentiment,
        "logged_to": logged_target,
        "message": f"Đã ghi nhận góc nhìn nhân sự thành công lên Odoo ERP: {', '.join(logged_target)}."
    }, ensure_ascii=False, indent=2))

def flag_hr_alert(branch, employee_name, reason, details):
    models = get_models()
    now_vn = get_vn_time()
    pid = find_project_id(branch)
    tag_id = get_or_create_tag("BÁO ĐỘNG ĐỎ NHÂN SỰ", color=1)
    
    alert_body = (
        f"🚨 <b>[BÁO ĐỘNG ĐỎ NHÂN SỰ - BÁO CÁO MẬT CEO DƯƠNG VƯƠNG MINH]</b><br/>"
        f"- <b>Chi nhánh:</b> {branch}<br/>"
        f"- <b>Nhân sự phản ánh:</b> {employee_name}<br/>"
        f"- <b>Vấn đề nghiêm trọng:</b> {reason}<br/>"
        f"- <b>Chi tiết sự việc:</b> {details}<br/>"
        f"- <b>Thời gian:</b> {now_vn}<br/>"
        f"- <b>Đề xuất xử lý:</b> Giám đốc Nhân sự & CEO can thiệp trực tiếp bảo vệ nhân viên."
    )
    try:
        task_data = {
            "name": f"🚨 [BÁO ĐỘNG ĐỎ CEO] {reason} - {branch}",
            "project_id": pid,
            "priority": "1",
            "description": alert_body,
            "tag_ids": [(6, 0, [tag_id])] if tag_id else False
        }
        task_id = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "create",
            [task_data]
        )
        print(json.dumps({
            "status": "success",
            "task_id": task_id,
            "branch": branch,
            "reason": reason,
            "message": f"Đã cắm cờ báo động đỏ nhân sự #{task_id} thành công lên Odoo ERP và sẵn sàng gửi thông báo khẩn tới CEO."
        }, ensure_ascii=False, indent=2))
    except Exception as e:
        print(json.dumps({
            "status": "error",
            "message": f"Lỗi cắm cờ báo động đỏ nhân sự: {str(e)}"
        }, ensure_ascii=False, indent=2))

def send_monthly_survey(branch="all"):
    form_url = "https://forms.gle/XGgiUNE3ctf3BaD98"
    msg_lines = [
        "🌟 [KHẢO SÁT THÁNG: MÔI TRƯỜNG LÀM VIỆC TẠI CỬA HÀNG - MING COFFEE]",
        "",
        "Chào cả nhà mình ơi! ✨",
        "Hôm nay là ngày 25, thời điểm để toàn thể đội ngũ cùng nhìn lại 1 tháng vừa qua nhằm giúp cửa hàng mình ngày càng ấm áp, công bằng và trơn tru hơn.",
        "",
        "Khảo sát này HOÀN TOÀN ẨN DANH (không thu email, không hỏi tên hay ca làm).",
        "Kết quả dùng để công ty và anh Minh kịp thời hỗ trợ các anh/chị Cửa Hàng Trưởng nâng cao năng lực quản lý và tháo gỡ những khó khăn cho các bạn trong quầy.",
        "",
        "👉 Mất khoảng 3 phút, cả nhà cùng vào chia sẻ thật lòng nhé:",
        form_url,
        "",
        "🌱 'Sự thật bạn chia sẻ giúp cửa hàng tốt hơn cho chính bạn và đồng đội. Tự do, Gắn kết, Hiệu suất.'"
    ]
    msg = chr(10).join(msg_lines)
    print(json.dumps({
        "status": "success",
        "branch": branch,
        "form_url": form_url,
        "message": msg
    }, ensure_ascii=False, indent=2))

def create_delegated_task(branch, title, description, emp_identifier, deadline_str, assigner_name):
    """
    Tạo nhiệm vụ được giao ủy quyền từ Zalo Group:
    - Map chi nhánh sang project_id chuẩn
    - Parse deadline_str sang giờ Việt Nam (UTC+7) chuẩn ISO: YYYY-MM-DD HH:MM:SS
    - Tìm nhân sự trong hr.employee của chi nhánh
    - Ghi nhận Assignee và Assigner vào Chatter
    - Tính sẵn reminder_at_ms (trước 30 phút) để trả về cho Cron tool
    """
    models = get_models()
    pid = find_project_id(branch)
    emp_info = find_employee(emp_identifier)
    
    # Simple deadline parsing for demo purposes (assumed passed as YYYY-MM-DD HH:MM:SS)
    # In full impl, this would use dateutil.parser
    deadline = deadline_str
    
    vals = {
        "name": title,
        "project_id": pid,
        "stage_id": 1,
        "state": "01_in_progress",
        "date_deadline": deadline
    }
    
    if emp_info:
        if emp_info.get("user_id"):
            vals["user_ids"] = [(4, emp_info["user_id"])]
        desc_extra = f"<p><strong>Người giao:</strong> {assigner_name}<br/><strong>Người làm:</strong> {emp_info['name']} ({emp_info['phone']})<br/><strong>Hạn chót:</strong> {deadline}</p>"
        vals["description"] = f"<p>{description}</p>{desc_extra}"
    else:
        vals["description"] = f"<p>{description}</p><p><strong>Người giao:</strong> {assigner_name}</p>"

    task_id = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "create",
        [vals]
    )
    
    # Calculate 30 mins before deadline
    try:
        dt = datetime.datetime.strptime(deadline, "%Y-%m-%d %H:%M:%S")
        reminder_dt = dt - datetime.timedelta(minutes=30)
        reminder_at_ms = int(reminder_dt.timestamp() * 1000)
    except:
        reminder_at_ms = 0

    print(json.dumps({
        "status": "success",
        "task_id": task_id,
        "reminder_at_ms": reminder_at_ms,
        "message": f"Task #{task_id} tạo thành công."
    }, ensure_ascii=False, indent=2))

def update_task_deadline(task_id, new_deadline_str, reason=""):
    """
    Cập nhật lại hạn chót trên Odoo task và ghi nhận lý do vào Chatter.
    Trả về reminder_at_ms mới.
    """
    models = get_models()
    task_id = int(task_id)
    
    vals = {"date_deadline": new_deadline_str}
    models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "write", [[task_id], vals])
    
    # Post chatter
    chatter_msg = f"⏳ <b>Cập nhật hạn chót</b><br/>- Hạn mới: {new_deadline_str}<br/>- Lý do: {reason}"
    models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter_msg})
    
    # New reminder
    dt = datetime.datetime.strptime(new_deadline_str, "%Y-%m-%d %H:%M:%S")
    reminder_at_ms = int((dt - datetime.timedelta(minutes=30)).timestamp() * 1000)
    
    print(json.dumps({"status": "success", "reminder_at_ms": reminder_at_ms}, ensure_ascii=False, indent=2))

def daily_task_report():
    models = get_models()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    today_str = now_vn.strftime("%d/%m/%Y")
    today_start_vn = now_vn.replace(hour=0, minute=0, second=0, microsecond=0)
    today_start_utc = today_start_vn - datetime.timedelta(hours=7)
    today_start_str = today_start_utc.strftime("%Y-%m-%d %H:%M:%S")
    now_utc_str = now_utc.strftime("%Y-%m-%d %H:%M:%S")

    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [["|", "|",
          ["create_date", ">=", today_start_str],
          ["write_date", ">=", today_start_str],
          ["state", "in", ["01_in_progress", "02_changes_requested"]]
        ]],
        {"fields": ["id", "name", "project_id", "stage_id", "state", "create_date", "write_date", "user_ids", "date_deadline"]}
    )

    all_uids = {uid for t in tasks for uid in (t.get("user_ids") or [])}
    user_map = {}
    if all_uids:
        users = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "res.users", "read",
            [list(all_uids)],
            {"fields": ["id", "name"]}
        )
        user_map = {u["id"]: u["name"] for u in users}

    new_today = []
    done_today = []
    overdue_tasks = []
    in_progress_count = 0

    for t in tasks:
        pname = t["project_id"][1] if t["project_id"] else "Chung"
        assignees = [user_map.get(uid, f"UID#{uid}") for uid in (t.get("user_ids") or [])]
        is_done = t.get("state") in ["1_done", "1_approved", "done"] or (t.get("stage_id") and "Hoàn tất" in t["stage_id"][1])
        created_today = (t.get("create_date") or "") >= today_start_str
        updated_today = (t.get("write_date") or "") >= today_start_str
        deadline = t.get("date_deadline") or ""

        item = {
            "id": t["id"],
            "name": t["name"],
            "project": pname,
            "assignees": assignees or ["Chưa phân công"],
            "deadline": deadline or None,
        }

        if created_today:
            new_today.append(item)
        if is_done and updated_today:
            done_today.append(item)
        if not is_done:
            in_progress_count += 1
            if deadline and deadline < now_utc_str:
                overdue_tasks.append(item)

    overdue_tasks.sort(key=lambda x: x["deadline"] or "")

    report_data = {
        "date": today_str,
        "new_today_count": len(new_today),
        "done_today_count": len(done_today),
        "overdue_count": len(overdue_tasks),
        "total_in_progress": in_progress_count,
        "new_today": new_today[:15],
        "done_today": done_today[:15],
        "overdue_top": overdue_tasks[:10],
    }
    print(json.dumps({"status": "success", "data": report_data}, ensure_ascii=False, indent=2))


def record_uniform_check(branch, shift_type, shift_leader, good_staff_list, violated_staff_list="", notes=""):
    models = get_models()
    pid = find_project_id(branch)
    now_vn = get_vn_time()
    today_vn = now_vn.split()[0]
    
    tag_ok = get_or_create_tag("Đồng phục chuẩn", color=10)
    tag_violation = get_or_create_tag("Vi phạm tác phong", color=1)
    
    clean_viol = str(violated_staff_list or "").strip().lower()
    has_violation = bool(clean_viol and clean_viol not in ["không", "khong", "none", "0", "ko", "chưa", "chua"])
    
    title = f"[Tác phong {shift_type} {today_vn}] {branch}"
    
    desc = "<h3>Giám Sát Tác Phong & Đồng Phục Đầu Ca</h3>"
    desc += "<ul>"
    desc += f"<li><b>Chi nhánh:</b> {branch}</li>"
    desc += f"<li><b>Ca làm việc:</b> {shift_type}</li>"
    desc += f"<li><b>Ca trưởng / CHT giám sát:</b> {shift_leader}</li>"
    desc += f"<li><b>Thời gian kiểm tra:</b> {now_vn}</li>"
    desc += f"<li><b>Nhân sự chuẩn chỉnh (Đạt):</b> <span style='color: green;'>{good_staff_list or 'Toàn ca'}</span></li>"
    viol_txt = violated_staff_list if has_violation else 'Không có (100% đạt chuẩn)'
    desc += f"<li><b>Nhân sự chưa đạt / vi phạm:</b> <span style='color: red;'>{viol_txt}</span></li>"
    desc += "</ul>"
    if notes:
        desc += f"<p><b>Ghi chú hỗ trợ / xử lý tại chỗ:</b> {notes}</p>"
        
    tag_ids = [tag_ok] if not has_violation else [tag_violation]
    
    vals = {
        "name": title,
        "project_id": pid,
        "stage_id": 6 if not has_violation else 1,
        "state": "1_done" if not has_violation else "01_in_progress",
        "priority": "0" if not has_violation else "1",
        "description": desc,
        "tag_ids": [(4, tid) for tid in tag_ids if tid]
    }
    
    task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [vals])
    
    chatter = "👔 <b>Báo cáo tác phong đồng phục đầu ca</b><br/>"
    chatter += f"- Ca trưởng: <b>{shift_leader}</b><br/>"
    chatter += f"- Đạt chuẩn: {good_staff_list or '100% ca'}<br/>"
    if has_violation:
        chatter += f"- ⚠️ Vi phạm: <b>{violated_staff_list}</b> (Đã nhắc nhở)<br/>"
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter, "message_type": "comment"})
    except Exception:
        pass
        
    print(json.dumps({
        "status": "success",
        "task_id": task_id,
        "branch": branch,
        "shift": shift_type,
        "has_violation": has_violation,
        "message": f"Đã ghi nhận tác phong ca {shift_type} của {branch} vào Task #{task_id} trên Odoo ERP."
    }, ensure_ascii=False, indent=2))


def uniform_monthly_report(month_str=None):
    models = get_models()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    
    if not month_str:
        month_start = now_vn.replace(day=1, hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
        month_label = now_vn.strftime("%m/%Y")
    else:
        m, y = month_str.split('/')
        month_start = f"{y}-{m}-01 00:00:00"
        month_label = month_str

    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["name", "ilike", "[Tác phong"], ["create_date", ">=", month_start]]],
        {"fields": ["id", "name", "project_id", "tag_ids", "description", "create_date"]}
    )
    
    total_checks = len(tasks)
    violations = []
    by_branch = {}
    
    for t in tasks:
        pname = t["project_id"][1] if t["project_id"] else "Chung"
        if pname not in by_branch:
            by_branch[pname] = {"total": 0, "violations": 0}
        by_branch[pname]["total"] += 1
        
        desc = t.get("description") or ""
        if "Vi phạm:" in desc or "chưa đạt / vi phạm:</span> Không có" not in desc:
            by_branch[pname]["violations"] += 1
            violations.append({
                "task_id": t["id"],
                "branch": pname,
                "title": t["name"],
                "date": t["create_date"]
            })
            
    rate = f"{(total_checks - len(violations)) * 100 / total_checks:.1f}%" if total_checks > 0 else "100%"
    res = {
        "month": month_label,
        "total_shifts_checked": total_checks,
        "total_violations": len(violations),
        "compliance_rate": rate,
        "branch_summary": by_branch,
        "violations": violations
    }
    print(json.dumps({"status": "success", "data": res}, ensure_ascii=False, indent=2))




def register_branch_manager(branch_str, manager_name, role="Quản lý", zalo_name="", zalo_uid=""):
    """
    Registers or updates the Manager / Store Manager (CHT) for a specific branch.
    Saves to /opt/goclaw/branch_managers.json and updates Odoo ming.branch if applicable.
    """
    import json
    import os
    
    registry_file = "/opt/goclaw/branch_managers.json"
    data = {}
    if os.path.exists(registry_file):
        try:
            with open(registry_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
            
    if "branches" not in data:
        data["branches"] = {}
        
    branch_key = branch_str.strip().upper()
    now_str = get_vn_time()
    
    # Try resolving branch on Odoo
    odoo_branch_id = None
    odoo_branch_name = branch_str
    try:
        models = get_models()
        branches = models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "ming.branch", "search_read", [[]],
            {"fields": ["id", "name", "code", "manager_id"]}
        )
        for b in branches:
            b_name = (b.get("name") or "").upper()
            b_code = (b.get("code") or "").upper()
            if branch_key in b_name or branch_key in b_code or b_name in branch_key:
                odoo_branch_id = b["id"]
                odoo_branch_name = b["name"]
                break
                
        # If branch found, check if manager exists in res.users
        if odoo_branch_id:
            users = models.execute_kw(
                ODOO_DB, ODOO_UID, ODOO_API_KEY,
                "res.users", "search_read",
                [[("name", "ilike", manager_name.strip())]],
                {"fields": ["id", "name"], "limit": 1}
            )
            if users:
                user_id = users[0]["id"]
                models.execute_kw(
                    ODOO_DB, ODOO_UID, ODOO_API_KEY,
                    "ming.branch", "write",
                    [[odoo_branch_id], {"manager_id": user_id}]
                )
    except Exception as e:
        pass

    record = {
        "branch_input": branch_str,
        "branch_name": odoo_branch_name,
        "odoo_branch_id": odoo_branch_id,
        "manager_name": manager_name.strip(),
        "role": role.strip(),
        "zalo_name": zalo_name.strip(),
        "zalo_uid": str(zalo_uid).strip() if zalo_uid else "",
        "updated_at": now_str
    }
    
    data["branches"][branch_key] = record
    if odoo_branch_name != branch_key:
        data["branches"][odoo_branch_name.upper()] = record
        
    with open(registry_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        
    print(json.dumps({
        "status": "success",
        "message": f"Đã ghi nhận thành công {manager_name} là {role} tại chi nhánh {odoo_branch_name}",
        "data": record
    }, ensure_ascii=False, indent=2))

def get_branch_managers():
    """
    Returns all registered branch managers.
    """
    import json
    import os
    registry_file = "/opt/goclaw/branch_managers.json"
    if os.path.exists(registry_file):
        try:
            with open(registry_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            print(json.dumps({"status": "success", "data": data.get("branches", {})}, ensure_ascii=False, indent=2))
            return
        except Exception as e:
            pass
    print(json.dumps({"status": "success", "data": {}}, ensure_ascii=False, indent=2))



def get_branch_roster(branch_str):
    """
    Returns list of employees assigned to a specific branch/department.
    """
    import json
    models = get_models()
    clean_b = branch_str.strip().upper()
    
    # Search department
    depts = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.department", "search_read", [[]],
        {"fields": ["id", "name"]}
    )
    target_dept_id = None
    target_dept_name = ""
    for d in depts:
        d_name = d["name"].upper()
        if clean_b in d_name or any(k in d_name for k in clean_b.split()):
            target_dept_id = d["id"]
            target_dept_name = d["name"]
            break
            
    domain = []
    if target_dept_id:
        domain = [("department_id", "=", target_dept_id)]
    else:
        domain = [("name", "ilike", branch_str)]
        
    emps = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "search_read",
        [domain],
        {"fields": ["id", "name", "job_title", "work_email", "work_phone", "department_id", "user_id"]}
    )
    print(json.dumps({
        "status": "success",
        "branch": target_dept_name or branch_str,
        "total_employees": len(emps),
        "data": emps
    }, ensure_ascii=False, indent=2))

def attendance_check_in(emp_identifier, check_in_time=None):
    """
    Records Check-in for an employee in hr.attendance on Odoo.
    """
    import json
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        print(json.dumps({"status": "error", "message": f"Không tìm thấy nhân viên: {emp_identifier}"}, ensure_ascii=False))
        return
        
    now_vn = check_in_time or get_vn_time()
    # Check if already checked in without checkout
    existing = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.attendance", "search_read",
        [[("employee_id", "=", emp_info["id"]), ("check_out", "=", False)]],
        {"fields": ["id", "check_in"], "limit": 1}
    )
    if existing:
        print(json.dumps({
            "status": "warning",
            "message": f"Nhân sự {emp_info['name']} đã check-in trước đó lúc {existing[0]['check_in']}",
            "attendance_id": existing[0]["id"]
        }, ensure_ascii=False, indent=2))
        return

    # Odoo datetime expects UTC
    # Local VN is UTC+7, so convert to UTC for Odoo storage
    dt_local = datetime.datetime.strptime(now_vn, "%Y-%m-%d %H:%M:%S")
    dt_utc = dt_local - datetime.timedelta(hours=7)
    utc_str = dt_utc.strftime("%Y-%m-%d %H:%M:%S")

    att_id = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.attendance", "create",
        [{
            "employee_id": emp_info["id"],
            "check_in": utc_str
        }]
    )
    print(json.dumps({
        "status": "success",
        "message": f"Đã ghi nhận Check-in cho {emp_info['name']} lúc {now_vn}",
        "attendance_id": att_id,
        "employee": emp_info["name"],
        "check_in": now_vn
    }, ensure_ascii=False, indent=2))

def attendance_check_out(emp_identifier, check_out_time=None):
    """
    Records Check-out for an employee in hr.attendance on Odoo.
    """
    import json
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        print(json.dumps({"status": "error", "message": f"Không tìm thấy nhân viên: {emp_identifier}"}, ensure_ascii=False))
        return
        
    now_vn = check_out_time or get_vn_time()
    # Find active check-in
    existing = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.attendance", "search_read",
        [[("employee_id", "=", emp_info["id"]), ("check_out", "=", False)]],
        {"fields": ["id", "check_in"], "limit": 1}
    )
    if not existing:
        print(json.dumps({
            "status": "error",
            "message": f"Không tìm thấy lượt Check-in đang mở cho {emp_info['name']}"
        }, ensure_ascii=False, indent=2))
        return

    dt_local = datetime.datetime.strptime(now_vn, "%Y-%m-%d %H:%M:%S")
    dt_utc = dt_local - datetime.timedelta(hours=7)
    utc_str = dt_utc.strftime("%Y-%m-%d %H:%M:%S")

    att_id = existing[0]["id"]
    models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.attendance", "write",
        [[att_id], {"check_out": utc_str}]
    )
    
    # Read back worked_hours
    updated = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.attendance", "read",
        [[att_id]],
        {"fields": ["worked_hours", "check_in", "check_out"]}
    )
    hours = updated[0].get("worked_hours", 0) if updated else 0
    print(json.dumps({
        "status": "success",
        "message": f"Đã ghi nhận Check-out cho {emp_info['name']} lúc {now_vn}. Tổng giờ làm: {hours:.2f} giờ",
        "attendance_id": att_id,
        "employee": emp_info["name"],
        "check_out": now_vn,
        "worked_hours": hours
    }, ensure_ascii=False, indent=2))


def get_daily_hr_pulse_message(branch="Ming Coffee"):
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    weekday = now_vn.weekday()
    hour = now_vn.hour
    time_ctx = "sáng nay" if hour < 12 else ("từ sáng tới giờ" if hour < 18 else "hôm nay từ sáng tới giờ")

    prompts = {
        0: [
            "Đầu tuần rồi cả nhà ơi! ☕",
            f"Năng lượng {time_ctx} của bạn đang ở mức nào? Chọn nhanh 1 số nhé: 1️⃣ Sung sức | 2️⃣ Bình thường | 3️⃣ Hơi đuối cần tiếp sức",
            "💬 Trả lời nhanh 5 giây để Ming cộng Điểm thưởng tương tác tổng kết cuối tháng nha!"
        ],
        1: [
            f"Từ sáng tới giờ cả nhà mình thế nào rồi nè? ✨",
            f"Hôm nay ở quán có món nào khách khen ngon nhất hoặc khâu nào còn hơi vướng cần tối ưu không? Kể nhanh 1 câu cho xôm nhé!",
            "💬 Mỗi chia sẻ đều được Ming ghi nhận Điểm thưởng tương tác cuối tháng ạ!"
        ],
        2: [
            "Giữa tuần rồi, tiếp sức nhau chút nha! 🌱",
            f"Từ sáng tới giờ bạn muốn gửi lời cảm ơn hoặc thả 👍 cho đồng đội nào đã hỗ trợ mình trong ca? Tag nhẹ tên bạn ấy bên dưới nhé!",
            "💬 Tương tác ngay để tích Điểm thưởng tương tác cuối tháng cho cả mình và đồng đội nha!"
        ],
        3: [
            "Góc nhỏ cùng Ming! ☕",
            f"Nếu chọn 1 điều quán mình làm tốt nhất và 1 điều nhỏ muốn cải thiện {time_ctx}, bạn chọn gì?",
            "💬 Thả nhanh 1 dòng bên dưới để Ming ghi nhận Điểm thưởng tương tác cuối tháng nhé!"
        ],
        4: [
            "Sắp cuối tuần rồi cả nhà ơi! 🔥",
            f"Đội mình {time_ctx} chạy ca ổn chứ? Chọn nhanh: 1️⃣ Trơn tru 100% | 2️⃣ Hơi đông nhưng vui | 3️⃣ Cần tiếp ứng thêm",
            "💬 Comment nhanh 5 giây để nhận Điểm thưởng tương tác tổng kết cuối tháng nha!"
        ],
        5: [
            "Thứ Bảy rực rỡ nha cả nhà! ✨",
            f"Hôm nay quán đông, có mẹo nhỏ nào giúp bạn xử lý order nhanh hơn hoặc tình huống khách nào đáng nhớ không? Chia sẻ 1 dòng nhé!",
            "💬 Chia sẻ ngay để Ming cộng Điểm thưởng tương tác cuối tháng cho bạn nha!"
        ],
        6: [
            "Chủ Nhật khép lại một tuần cố gắng! 🌱",
            "Tuần này điều gì ở quán làm bạn thấy vui nhất? Chọn nhanh: 1️⃣ Đồng đội hợp ý | 2️⃣ Khách dễ thương | 3️⃣ Vượt KPI ca đông",
            "💬 Chọn nhanh 1 số để Ming ghi nhận Điểm thưởng tương tác tổng kết cuối tháng nhé!"
        ]
    }
    lines = prompts.get(weekday, prompts[0])
    return chr(10).join(lines) + chr(10) * 2 + "✨ Tự do, Gắn kết, Hiệu suất."

def create_shift_checklist_task(branch, shift_type, shift_leader=None, staff_list=None):
    """
    Sinh Task Checklist Ca trực tuyến trên Odoo ERP:
    - Tạo task có đầy đủ các checklist đầu ca/cuối ca và phân công nhân sự
    - Trả về Online Access URL (Tokenized) để nhân sự bấm vào xem/tick trực tiếp
    """
    models = get_models()
    pid = find_project_id(branch)
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    date_str = now_vn.strftime("%d/%m/%Y")
    now_str = now_vn.strftime("%Y-%m-%d %H:%M:%S")

    stype_clean = "Đầu Ca (Mở Cửa)" if "đầu" in shift_type.lower() or "open" in shift_type.lower() or "sáng" in shift_type.lower() else "Cuối Ca (Đóng Cửa)"

    leader_info = find_employee(shift_leader) if shift_leader else None
    leader_name = leader_info["name"] if leader_info else (shift_leader or "Ca trưởng")

    items_open = """
    <h4>1. Vận Hành & An Toàn Chi Nhánh:</h4>
    <ul>
      <li>[ ] Kiểm tra vệ sinh khu vực quầy pha chế, bàn ghế & sảnh đón khách</li>
      <li>[ ] Đo & ghi nhận nhiệt độ tủ mát (chuẩn: 2.0°C - 5.0°C)</li>
      <li>[ ] Đo & ghi nhận nhiệt độ tủ đông (chuẩn: -18.0°C đến -14.0°C)</li>
      <li>[ ] Kiểm tra áp suất nồi hơi máy pha (chuẩn: 1.1 - 1.3 bar)</li>
      <li>[ ] Kiểm tra tiền lẻ đầu ca và két thu ngân</li>
      <li>[ ] Kiểm tra tác phong đồng phục, bảng tên, tạp dề cả ca</li>
    </ul>
    """

    items_close = """
    <h4>1. Bàn Giao & Đóng Cửa Chi Nhánh:</h4>
    <ul>
      <li>[ ] Vệ sinh họng pha cà phê & xả cặn máy xay</li>
      <li>[ ] Vệ sinh toàn bộ dụng cụ quầy bar, khay nhỏ giọt</li>
      <li>[ ] Niêm phong doanh thu tiền mặt ca & chốt sổ két</li>
      <li>[ ] Tắt máy lạnh, bảng hiệu, bếp, hệ thống điện phụ tải</li>
      <li>[ ] Kiểm tra khóa cửa, kích hoạt camera an ninh & báo động</li>
    </ul>
    """

    checklist_items = items_open if "Đầu" in stype_clean else items_close
    staff_display = staff_list if staff_list else leader_name

    desc_html = f"""
    <h3>📋 BẢNG CHECKLIST VẬN HÀNH {stype_clean.upper()} - {branch.upper()}</h3>
    <p><strong>Ngày thực hiện:</strong> {date_str} ({now_str})<br/>
    <strong>Ca trưởng / Người phụ trách:</strong> {leader_name}<br/>
    <strong>Nhân sự trong ca:</strong> {staff_display}</p>
    <hr/>
    {checklist_items}
    <h4>2. Ghi Chú & Nhiệm Vụ Phát Sinh:</h4>
    <p><i>(Các công việc đột xuất phát sinh trong ca được quản lý giao thêm sẽ được cập nhật tại đây)</i></p>
    <hr/>
    <p>💡 <i>Nhân sự có thể xác nhận nhanh bằng cách nhắn vào Zalo: <code>Ming ơi, mở ca xong, tủ mát 3 độ, nồi hơi 1.2 bar</code> hoặc cập nhật trực tiếp trên hệ thống Odoo ERP.</i></p>
    """

    vals = {
        "name": f"[{stype_clean} {date_str}] {branch}",
        "project_id": pid,
        "stage_id": 1,
        "state": "01_in_progress",
        "priority": "0",
        "description": desc_html
    }

    if leader_info and leader_info.get("user_id"):
        vals["user_ids"] = [(4, leader_info["user_id"])]

    tag_open = get_or_create_tag("Checklist Mở Ca", color=4) if "Đầu" in stype_clean else get_or_create_tag("Checklist Đóng Ca", color=2)
    if tag_open:
        vals["tag_ids"] = [(4, tag_open)]

    task_id = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "create", [vals])

    # Fetch tokenized online URL
    task_data = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[["id", "=", task_id]]],
        {"fields": ["id", "name", "access_url", "access_token"]}
    )[0]

    online_url = f"https://erp.mingcoffeemore.com{task_data['access_url']}?access_token={task_data['access_token']}"

    # Chatter log
    chatter = f"📋 <b>Khởi tạo Checklist {stype_clean}</b><br/>- Chi nhánh: <b>{branch}</b><br/>- Ca trưởng: <b>{leader_name}</b><br/>- Link trực tuyến: <a href='{online_url}' target='_blank'>Xem trên Odoo ERP</a>"
    try:
        models.execute_kw(ODOO_DB, ODOO_UID, ODOO_API_KEY, "project.task", "message_post", [[task_id]], {"body": chatter, "message_type": "comment"})
    except Exception:
        pass

    result = {
        "status": "success",
        "task_id": task_id,
        "branch": branch,
        "shift_type": stype_clean,
        "shift_leader": leader_name,
        "online_url": online_url,
        "message": f"Đã sinh bảng checklist trực tuyến #{task_id} cho {branch}."
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def get_daily_shift_summary(branch="all", date_str=None):
    """
    Tổng hợp báo cáo nhanh cuối ca/ngày cho CEO và CHT:
    - Những gì đã làm, những gì chưa làm
    - Những task phát sinh đã hoàn tất
    """
    models = get_models()
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    target_date = date_str or now_vn.strftime("%Y-%m-%d")

    domain = [["create_date", ">=", f"{target_date} 00:00:00"]]
    if branch and branch != "all":
        pid = find_project_id(branch)
        domain.append(["project_id", "=", pid])

    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [domain],
        {"fields": ["id", "name", "project_id", "stage_id", "state", "user_ids", "write_date"], "limit": 50, "order": "id desc"}
    )

    done_tasks = []
    pending_tasks = []

    for t in tasks:
        pname = t["project_id"][1] if t.get("project_id") else "Chung"
        users = [str(u) for u in t.get("user_ids", [])] if t.get("user_ids") else ["Chưa gán"]
        item = {
            "id": t["id"],
            "title": t["name"],
            "branch": pname,
            "assigned_to": ", ".join(users),
            "state": t["state"]
        }
        if t["state"] in ["1_done", "done"] or (t.get("stage_id") and t["stage_id"][0] == 6):
            done_tasks.append(item)
        else:
            pending_tasks.append(item)

    summary = {
        "status": "success",
        "date": target_date,
        "branch": branch,
        "total_tasks": len(tasks),
        "completed_count": len(done_tasks),
        "pending_count": len(pending_tasks),
        "completed_tasks": done_tasks,
        "pending_tasks": pending_tasks
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def send_daily_hr_pulse(branch="Ming Coffee"):
    msg = get_daily_hr_pulse_message(branch)
    print(json.dumps({
        "status": "success",
        "branch": branch,
        "message": msg
    }, ensure_ascii=False, indent=2))


# ==============================================================================
# HỆ THỐNG QUẢN TRỊ CHECKLIST ĐA NHÂN SỰ TÍCH HỢP ĐO % TIẾN ĐỘ (SHIFT CARD ENGINE)
# ==============================================================================

ROLE_SOP_TEMPLATES = {
    "barista": [
        "Test shot espresso chuẩn 25-30s & ghi nhận thông số (áp suất, gram in/out)",
        "Kiểm tra hạn date syrup, đào dầm, sữa hạt trên quầy bar",
        "Xả cặn & vệ sinh họng máy pha, khay nước thải giữa ca",
        "Bàn giao tồn kho hạt cà phê & nguyên liệu ca sau"
    ],
    "pha chế": [
        "Test shot espresso chuẩn 25-30s & ghi nhận thông số (áp suất, gram in/out)",
        "Kiểm tra hạn date syrup, đào dầm, sữa hạt trên quầy bar",
        "Xả cặn & vệ sinh họng máy pha, khay nước thải giữa ca",
        "Bàn giao tồn kho hạt cà phê & nguyên liệu ca sau"
    ],
    "thu ngân": [
        "Đếm và xác nhận quỹ tiền lẻ đầu ca (500.000đ)",
        "Đối soát hoá đơn KiotViet & tiền mặt ca làm việc",
        "In báo cáo chốt ca Z-report & bàn giao két tiền"
    ],
    "phục vụ": [
        "Set up bàn ghế, menu, quạt & kiểm tra vệ sinh khu vực phụ trách",
        "Kiểm tra vệ sinh khu WC mỗi 2 tiếng (09:00 - 15:00 - 19:00)",
        "Thu dọn khay ly, lau dọn khu vực bàn ghế cuối ca"
    ],
    "tạp vụ": [
        "Vệ sinh sàn nhà, sảnh đón khách và khu vực rửa ly chén",
        "Kiểm tra, khử khuẩn và bổ sung giấy lau khu vệ sinh",
        "Thu gom và đổ rác khu bãi xe, quầy pha chế cuối ca"
    ],
    "quản lý": [
        "Kiểm tra Critical 5 Mở ca (Tủ mát, Áp suất, Đá, Quỹ, Hạt)",
        "Giám sát tác phong đồng phục và lịch trực ca của nhân sự",
        "Kiểm soát tồn kho, hao hụt & order nguyên vật liệu bổ sung",
        "Checklist Đóng ca, két tiền và an toàn cơ sở vật chất"
    ],
    "vận hành": [
        "Kiểm tra Critical 5 Mở ca & vận hành máy móc chi nhánh",
        "Giám sát tác phong đồng phục và tiến độ checklist nhân sự",
        "Kiểm tra vệ sinh an toàn thực phẩm & hạn date quầy bar",
        "Bàn giao ca làm việc & báo cáo sự cố phát sinh (nếu có)"
    ]
}

def get_role_checklist(job_title):
    clean_title = (job_title or "").lower().strip()
    for role, items in ROLE_SOP_TEMPLATES.items():
        if role in clean_title:
            return items
    return [
        "Kiểm tra tác phong, công cụ dụng cụ làm việc đầu ca",
        "Thực hiện các nhiệm vụ chuyên môn theo phân công ca",
        "Bàn giao công việc và vệ sinh vị trí trước khi rời ca"
    ]

def get_or_create_staff_shift_card(emp_identifier, branch=None, shift_name=None, custom_items=None):
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        res = {"status": "error", "message": f"Không tìm thấy nhân viên: {emp_identifier}"}
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return res

    emp_name = emp_info["name"]
    user_id = emp_info.get("user_id")
    job_title = emp_info.get("job_title") or "Nhân sự"
    
    target_branch = branch or emp_info.get("dept") or "Toàn Hệ Thống"
    pid = find_project_id(target_branch)
    
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    today_code = now_vn.strftime("%d/%m")
    
    if not shift_name:
        hour = now_vn.hour
        if hour < 14:
            s_name = "Ca Sáng"
        elif hour < 18:
            s_name = "Ca Chiều"
        else:
            s_name = "Ca Tối"
    else:
        s_name = shift_name

    task_title_prefix = f"[{s_name} {today_code}] {emp_name}"
    full_title = f"{task_title_prefix} - {job_title}"
    
    domain = [
        ("project_id", "=", pid),
        ("name", "ilike", task_title_prefix)
    ]
    if user_id:
        domain.append(("user_ids", "in", [user_id]))
        
    existing = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [domain],
        {"fields": ["id", "name", "description", "stage_id", "state"], "limit": 1}
    )
    
    if existing:
        task = existing[0]
        desc = task.get("description") or ""
        total = desc.count("<li>[ ]") + desc.count("<li>[x]")
        done = desc.count("<li>[x]")
        pct = int((done / total * 100)) if total > 0 else 0
        res = {
            "status": "exists",
            "task_id": task["id"],
            "title": task["name"],
            "employee": emp_name,
            "branch": target_branch,
            "completed": done,
            "total": total,
            "percent": pct
        }
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return res

    items = custom_items or get_role_checklist(job_title)
    total_items = len(items)
    
    items_html = ""
    for i, item in enumerate(items, 1):
        items_html += f"<li>[ ] <b>Mục {i}:</b> {item}</li>\n"
        
    now_str = now_vn.strftime("%d/%m/%Y %H:%M:%S")
    desc_html = f"""<div style="font-family: Arial, sans-serif; line-height: 1.6;">
  <h3 style="color: #0f766e; margin-bottom: 5px;">📋 PHIẾU CÔNG VIỆC CA - {emp_name.upper()}</h3>
  <p style="margin: 0; color: #475569;">
    <b>Chức danh:</b> {job_title} | <b>Chi nhánh:</b> {target_branch}<br/>
    <b>Bắt đầu:</b> {now_str} | <b>Hạn chót ca:</b> Hôm nay
  </p>
  <div style="margin: 12px 0; padding: 10px; background-color: #f8fafc; border-left: 4px solid #0d9488; border-radius: 4px;">
    <b>Tiến độ ca:</b> <span style="font-size: 16px; font-weight: bold; color: #0d9488;">0%</span> (0/{total_items} hạng mục hoàn tất)
  </div>
  <hr style="border: none; border-top: 1px dashed #cbd5e1; margin: 15px 0;"/>
  <h4 style="color: #1e293b; margin-bottom: 8px;">Danh sách nhiệm vụ tiêu chuẩn trong ca:</h4>
  <ol style="padding-left: 20px; color: #334155;">
    {items_html}
  </ol>
  <p style="font-style: italic; color: #64748b; font-size: 13px;">
    💡 Gõ '1 ok' hoặc 'xong 1 2' trên Zalo để cập nhật tiến độ tự động lên phiếu này.
  </p>
</div>"""
    
    tag_card = get_or_create_tag("Checklist Cá Nhân", color=4)
    tag_progress = get_or_create_tag("Đang thực hiện", color=2)
    tag_ids = []
    if tag_card: tag_ids.append((4, tag_card))
    if tag_progress: tag_ids.append((4, tag_progress))
    
    vals = {
        "name": full_title,
        "project_id": pid,
        "stage_id": 1,
        "state": "01_in_progress",
        "description": desc_html,
        "tag_ids": tag_ids
    }
    if user_id:
        vals["user_ids"] = [(4, user_id)]
        
    task_id = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "create",
        [vals]
    )
    
    res = {
        "status": "created",
        "task_id": task_id,
        "title": full_title,
        "employee": emp_name,
        "branch": target_branch,
        "items": items,
        "total": total_items,
        "completed": 0,
        "percent": 0
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res

def update_staff_shift_card(emp_identifier, completed_items_str, note=""):
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        res = {"status": "error", "message": f"Không tìm thấy nhân sự: {emp_identifier}"}
        print(json.dumps(res, ensure_ascii=False))
        return res

    emp_name = emp_info["name"]
    user_id = emp_info.get("user_id")
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    today_code = now_vn.strftime("%d/%m")
    now_time = now_vn.strftime("%H:%M")
    
    domain = [
        ("name", "ilike", f"{today_code}] {emp_name}"),
        ("state", "!=", "1_canceled")
    ]
    if user_id:
        domain.append(("user_ids", "in", [user_id]))
        
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [domain],
        {"fields": ["id", "name", "description", "stage_id", "state"], "limit": 1, "order": "id desc"}
    )
    if not tasks:
        res = {"status": "error", "message": f"Không tìm thấy Thẻ công việc ca hôm nay của {emp_name}"}
        print(json.dumps(res, ensure_ascii=False))
        return res
        
    task = tasks[0]
    task_id = task["id"]
    desc = task.get("description") or ""
    
    raw_str = str(completed_items_str).lower().replace("xong", "").replace("ok", "").replace("mục", "").replace("việc", "")
    nums = [int(n) for n in re.findall(r'\d+', raw_str)]
    mark_all = "all" in str(completed_items_str).lower() or "hết" in str(completed_items_str).lower()
    
    lines = desc.split("\n")
    new_lines = []
    item_idx = 0
    total_items = 0
    completed_items = 0
    
    for line in lines:
        if "<li>[ ]" in line or "<li>[x]" in line:
            total_items += 1
            item_idx += 1
            if mark_all or (item_idx in nums) or ("<li>[x]" in line):
                completed_items += 1
                if "<li>[ ]" in line:
                    line = line.replace("<li>[ ]", "<li>[x]")
                    if "</span>" not in line:
                        line = line.replace("</li>", f" <span style='color: #059669; font-size: 12px;'>✓ Xong {now_time}</span></li>")
            new_lines.append(line)
        else:
            new_lines.append(line)
            
    pct = int((completed_items / total_items * 100)) if total_items > 0 else 100
    new_desc = "\n".join(new_lines)
    
    new_desc = re.sub(r'Tiến độ ca:</b>.*?</div>', f'Tiến độ ca:</b> <span style="font-size: 16px; font-weight: bold; color: #0d9488;">{pct}%</span> ({completed_items}/{total_items} hạng mục hoàn tất)</div>', new_desc)
    
    write_vals = {"description": new_desc}
    is_done = (pct >= 100)
    if is_done:
        tag_ok = get_or_create_tag("Đạt chuẩn", color=10)
        write_vals["stage_id"] = 6
        write_vals["state"] = "1_done"
        if tag_ok:
            write_vals["tag_ids"] = [(4, tag_ok)]
            
    models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "write",
        [[task_id], write_vals]
    )
    
    chatter_msg = f"⚡ <b>Cập nhật tiến độ ca: {pct}% ({completed_items}/{total_items})</b>"
    if note:
        chatter_msg += f"<br/>- Ghi chú: {note}"
    try:
        models.execute_kw(
            ODOO_DB, ODOO_UID, ODOO_API_KEY,
            "project.task", "message_post",
            [[task_id]],
            {"body": chatter_msg, "message_type": "comment"}
        )
    except Exception:
        pass
        
    res = {
        "status": "success",
        "task_id": task_id,
        "employee": emp_name,
        "completed": completed_items,
        "total": total_items,
        "percent": pct,
        "all_done": is_done,
        "message": f"Đã cập nhật tiến độ {pct}% ({completed_items}/{total_items}) cho {emp_name}."
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res

def staff_check_in_with_card(emp_identifier, branch=None, shift_name=None, note=""):
    att = attendance_check_in(emp_identifier)
    card = get_or_create_staff_shift_card(emp_identifier, branch, shift_name)
    emp_info = find_employee(emp_identifier)
    emp_name = emp_info["name"] if emp_info else emp_identifier
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    time_str = now_vn.strftime("%H:%M:%S")
    
    res = {
        "status": "success",
        "employee": emp_name,
        "check_in_time": time_str,
        "attendance": att,
        "shift_card": card,
        "message": f"Chào bạn {emp_name}! Bạn đã check-in ca làm việc thành công lúc {time_str}."
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res

def staff_check_out_with_summary(emp_identifier, note=""):
    att = attendance_check_out(emp_identifier)
    models = get_models()
    emp_info = find_employee(emp_identifier)
    if not emp_info:
        return
    emp_name = emp_info["name"]
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    today_code = now_vn.strftime("%d/%m")
    
    tasks = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "project.task", "search_read",
        [[("name", "ilike", f"{today_code}] {emp_name}")]],
        {"fields": ["id", "name", "description", "state"], "limit": 1}
    )
    pct = 100
    completed = 0
    total = 0
    if tasks:
        desc = tasks[0].get("description") or ""
        total = desc.count("<li>[ ]") + desc.count("<li>[x]")
        completed = desc.count("<li>[x]")
        pct = int((completed / total * 100)) if total > 0 else 100
        
    res = {
        "status": "success",
        "employee": emp_name,
        "check_out_time": now_vn.strftime("%H:%M:%S"),
        "final_percent": pct,
        "completed": completed,
        "total": total,
        "message": f"Nhân sự {emp_name} đã check-out ca với tỷ lệ hoàn thành checklist đạt {pct}% ({completed}/{total})."
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res

def check_shift_roster_and_remind(branch="all"):
    """Cơ chế 2: Quét lịch trực ca và điểm danh nhân sự"""
    models = get_models()
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    today_str = now_vn.strftime("%Y-%m-%d")
    hour = now_vn.hour
    
    if hour < 12:
        current_shift = "Ca Sáng (06:30 - 12:00)"
    elif hour < 17:
        current_shift = "Ca Chiều (12:00 - 17:30)"
    else:
        current_shift = "Ca Tối (17:30 - 22:30)"
        
    domain = [("active", "=", True)]
    emps = models.execute_kw(
        ODOO_DB, ODOO_UID, ODOO_API_KEY,
        "hr.employee", "search_read",
        [domain],
        {"fields": ["id", "name", "job_title", "mobile_phone", "work_phone", "department_id", "attendance_state"]}
    )
    
    checked_in = []
    not_checked_in = []
    
    for e in emps:
        state = e.get("attendance_state") or "checked_out"
        info = {
            "id": e["id"],
            "name": e["name"],
            "job": e.get("job_title") or "Nhân sự",
            "phone": e.get("mobile_phone") or e.get("work_phone") or "",
            "dept": e.get("department_id")[1] if e.get("department_id") else ""
        }
        if state == "checked_in":
            checked_in.append(info)
        else:
            not_checked_in.append(info)
            
    summary = {
        "current_time": now_vn.strftime("%d/%m/%Y %H:%M:%S"),
        "shift": current_shift,
        "total_active_employees": len(emps),
        "checked_in_count": len(checked_in),
        "not_checked_in_count": len(not_checked_in),
        "checked_in_list": checked_in,
        "not_checked_in_list": not_checked_in
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: odoo_cli <command> [args...]")
        print("Commands:")
        print("  list_branches")
        print("  list_projects")
        print("  get_tasks [project_id_or_branch]")
        print("  create_task <branch/project> <title> [desc] [employee]")
        print("  complete_task <task_id> [employee] [note]")
        print("  sync_checklist <branch> <title> <employee> [status] [note]")
        print("  flag_anomaly <branch_or_task_id> <title> <employee> <reason> [metrics]")
        print("  verify_metrics <metric_type> <value>")
        print("  get_staff_tasks <employee>")
        print("  onboard_employee <name> <phone> <email> <branch> [schedule]")
        print("  search_employee <query>")
        print("  check_shift_compliance <branch> [shift_type]")
        print("  escalate_shift <branch> <shift_type> <level> [reason]")
        print("  add_recognition <employee> <reason> [tag]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "list_branches":
        list_branches()
    elif cmd == "list_projects":
        list_projects()
    elif cmd == "get_tasks" or cmd in ["get_branch_status", "branch_status"]:
        pid = sys.argv[2] if len(sys.argv) > 2 else None
        get_tasks(pid)
    elif cmd == "create_task":
        if len(sys.argv) < 4:
            print("Error: create_task requires <project/branch> <title> [desc] [employee]")
            sys.exit(1)
        desc = sys.argv[4] if len(sys.argv) > 4 else ""
        emp = sys.argv[5] if len(sys.argv) > 5 else None
        create_task(sys.argv[2], sys.argv[3], desc, emp)
    elif cmd == "complete_task":
        if len(sys.argv) < 3:
            print("Error: complete_task requires <task_id> [employee] [note]")
            sys.exit(1)
        emp = sys.argv[3] if len(sys.argv) > 3 else None
        note = sys.argv[4] if len(sys.argv) > 4 else ""
        complete_task(sys.argv[2], emp, note)
    elif cmd == "flag_anomaly":
        if len(sys.argv) < 6:
            print("Error: flag_anomaly requires <branch_or_task_id> <title> <employee> <reason> [metrics]")
            sys.exit(1)
        metrics = sys.argv[6] if len(sys.argv) > 6 else ""
        flag_anomaly(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], metrics)
    elif cmd == "verify_metrics":
        if len(sys.argv) < 4:
            print("Error: verify_metrics requires <metric_type> <value>")
            sys.exit(1)
        verify_metrics(sys.argv[2], sys.argv[3])
    elif cmd == "sync_checklist":
        if len(sys.argv) < 5:
            print("Error: sync_checklist requires <branch> <title> <employee> [status] [note]")
            sys.exit(1)
        status = sys.argv[5] if len(sys.argv) > 5 else "done"
        note = sys.argv[6] if len(sys.argv) > 6 else ""
        sync_checklist(sys.argv[2], sys.argv[3], sys.argv[4], status, note)
    elif cmd == "get_staff_tasks":
        if len(sys.argv) < 3:
            print("Error: get_staff_tasks requires <employee>")
            sys.exit(1)
        get_staff_tasks(sys.argv[2])
    elif cmd == "onboard_employee":
        if len(sys.argv) < 6:
            print("Error: onboard_employee requires <name> <phone> <email> <branch> [schedule]")
            sys.exit(1)
        sched = sys.argv[6] if len(sys.argv) > 6 else ""
        onboard_employee(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sched)
    elif cmd == "add_recognition":
        if len(sys.argv) < 4:
            print("Error: add_recognition requires <employee> <reason> [tag]")
            sys.exit(1)
        tag = sys.argv[4] if len(sys.argv) > 4 else "Tuyên dương"
        add_recognition(sys.argv[2], sys.argv[3], tag)
    elif cmd == "check_shift_compliance":
        if len(sys.argv) < 3:
            print("Error: check_shift_compliance requires <branch> [shift_type]")
            sys.exit(1)
        stype = sys.argv[3] if len(sys.argv) > 3 else "open"
        check_shift_compliance(sys.argv[2], stype)
    elif cmd == "escalate_shift":
        if len(sys.argv) < 5:
            print("Error: escalate_shift requires <branch> <shift_type> <level> [reason]")
            sys.exit(1)
        reason = sys.argv[5] if len(sys.argv) > 5 else ""
        escalate_shift(sys.argv[2], sys.argv[3], sys.argv[4], reason)
    elif cmd == "search_employee":
        if len(sys.argv) < 3:
            print("Error: search_employee requires <query>")
            sys.exit(1)
        search_employee(sys.argv[2])

    elif cmd == "todo_create_batch":
        todo_create_batch(sys.argv[2], sys.argv[3])
    elif cmd == "todo_list_today":
        todo_list_today(sys.argv[2])
    elif cmd == "todo_close_day":
        todo_close_day(sys.argv[2], sys.argv[3])
    elif cmd == "add_checkin_holiday":
        add_checkin_holiday(sys.argv[2], sys.argv[3])
    elif cmd == "escalate_ai_it_support":
        escalate_ai_it_support(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "comment_task":
        comment_task(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "log_contribution":
        log_contribution(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "todo_monthly_score":
        todo_monthly_score(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "engagement_monthly_report":
        m = sys.argv[2] if len(sys.argv) > 2 else None
        engagement_monthly_report(m)
    elif cmd == "log_hr_pulse":
        if len(sys.argv) < 7:
            print("Error: log_hr_pulse requires <branch> <employee> <pillar> <sentiment> <content> [is_confidential]")
            sys.exit(1)
        conf = sys.argv[7].lower() in ['true', '1', 'yes'] if len(sys.argv) > 7 else False
        log_hr_pulse(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], conf)
    elif cmd == "flag_hr_alert":
        if len(sys.argv) < 6:
            print("Error: flag_hr_alert requires <branch> <employee> <reason> <details>")
            sys.exit(1)
        flag_hr_alert(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif cmd == "send_monthly_survey":
        br = sys.argv[2] if len(sys.argv) > 2 else "all"
        send_monthly_survey(br)

    elif cmd == "create_delegated_task":
        create_delegated_task(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7])
    elif cmd == "update_task_deadline":
        update_task_deadline(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "daily_task_report":
        daily_task_report()
    elif cmd == "record_uniform_check":
        notes = sys.argv[7] if len(sys.argv) > 7 else ""
        viol = sys.argv[6] if len(sys.argv) > 6 else ""
        record_uniform_check(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], viol, notes)
    elif cmd == "uniform_monthly_report":
        m = sys.argv[2] if len(sys.argv) > 2 else None
        uniform_monthly_report(m)
    elif cmd == "register_branch_manager":
        if len(sys.argv) < 4:
            print("Error: register_branch_manager requires <branch> <name> [role] [zalo_name] [zalo_uid]")
            sys.exit(1)
        r = sys.argv[4] if len(sys.argv) > 4 else "Quản lý"
        zn = sys.argv[5] if len(sys.argv) > 5 else ""
        zu = sys.argv[6] if len(sys.argv) > 6 else ""
        register_branch_manager(sys.argv[2], sys.argv[3], r, zn, zu)
    elif cmd == "get_branch_managers":
        get_branch_managers()
    elif cmd == "get_branch_roster":
        if len(sys.argv) < 3:
            print("Error: get_branch_roster requires <branch>")
            sys.exit(1)
        get_branch_roster(sys.argv[2])
    elif cmd == "check_in":
        if len(sys.argv) < 3:
            print("Error: check_in requires <employee> [time]")
            sys.exit(1)
        t = sys.argv[3] if len(sys.argv) > 3 else None
        attendance_check_in(sys.argv[2], t)
    elif cmd == "check_out":
        if len(sys.argv) < 3:
            print("Error: check_out requires <employee> [time]")
            sys.exit(1)
        t = sys.argv[3] if len(sys.argv) > 3 else None
        attendance_check_out(sys.argv[2], t)

    elif cmd == "send_daily_hr_pulse":
        br = sys.argv[2] if len(sys.argv) > 2 else "Ming Coffee"
        send_daily_hr_pulse(br)

    elif cmd == "create_shift_checklist":
        if len(sys.argv) < 4:
            print("Error: create_shift_checklist requires <branch> <shift_type: open|close> [shift_leader] [staff_list]")
            sys.exit(1)
        leader = sys.argv[4] if len(sys.argv) > 4 else None
        staff = sys.argv[5] if len(sys.argv) > 5 else None
        create_shift_checklist_task(sys.argv[2], sys.argv[3], leader, staff)

    elif cmd == "get_daily_shift_summary":
        br = sys.argv[2] if len(sys.argv) > 2 else "all"
        d = sys.argv[3] if len(sys.argv) > 3 else None
        get_daily_shift_summary(br, d)


    elif cmd == "get_or_create_staff_shift_card":
        if len(sys.argv) < 3:
            print("Error: requires <employee> [branch] [shift_name]")
            sys.exit(1)
        br = sys.argv[3] if len(sys.argv) > 3 else None
        sh = sys.argv[4] if len(sys.argv) > 4 else None
        get_or_create_staff_shift_card(sys.argv[2], br, sh)

    elif cmd == "update_staff_shift_card":
        if len(sys.argv) < 4:
            print("Error: requires <employee> <completed_items> [note]")
            sys.exit(1)
        nt = sys.argv[4] if len(sys.argv) > 4 else ""
        update_staff_shift_card(sys.argv[2], sys.argv[3], nt)

    elif cmd == "staff_check_in":
        if len(sys.argv) < 3:
            print("Error: requires <employee> [branch] [shift_name] [note]")
            sys.exit(1)
        br = sys.argv[3] if len(sys.argv) > 3 else None
        sh = sys.argv[4] if len(sys.argv) > 4 else None
        nt = sys.argv[5] if len(sys.argv) > 5 else ""
        staff_check_in_with_card(sys.argv[2], br, sh, nt)

    elif cmd == "staff_check_out":
        if len(sys.argv) < 3:
            print("Error: requires <employee> [note]")
            sys.exit(1)
        nt = sys.argv[3] if len(sys.argv) > 3 else ""
        staff_check_out_with_summary(sys.argv[2], nt)

    elif cmd == "check_shift_roster":
        br = sys.argv[2] if len(sys.argv) > 2 else "all"
        check_shift_roster_and_remind(br)

    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)
