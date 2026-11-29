#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import json
import time
import datetime
import subprocess
import xmlrpc.client
import websocket

CEO_UID = "3322195382887364919"
STATE_FILE = "/opt/goclaw/ceo_daily_routine_state.json"
GATEWAY_WS = "ws://127.0.0.1:18790/ws"
GATEWAY_TOKEN = "eae9134b7b6014847a75303456605872"

ODOO_URL = "http://172.18.0.1:18070/xmlrpc/2/object"
ODOO_DB = "odoo_minghouse"
ODOO_UID = 2
ODOO_KEY = "1362a613017363da65d6cbb7b3c831fa68a7a71e"

def get_vn_time():
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_vn = now_utc + datetime.timedelta(hours=7)
    return now_vn

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_state(state):
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def send_zalo_message(to, text):
    """Gửi tin nhắn Zalo 1-1 cho Anh Minh"""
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

def get_today_ceo_tasks(today_str):
    try:
        models = xmlrpc.client.ServerProxy(ODOO_URL)
        tasks = models.execute_kw(ODOO_DB, ODOO_UID, ODOO_KEY, 'project.task', 'search_read', [
            ['&', ('user_ids', 'in', [10]), '|', ('create_date', '>=', f"{today_str} 00:00:00"), ('name', 'ilike', '[Daily CEO]')]
        ], {'fields': ['id', 'name', 'state', 'stage_id', 'date_deadline', 'create_date'], 'order': 'id asc'})
        return tasks
    except Exception as e:
        print(f"Lỗi truy vấn Odoo: {e}")
        return []

def run_routine():
    now_vn = get_vn_time()
    today_str = now_vn.strftime('%Y-%m-%d')
    current_hour = now_vn.hour
    current_minute = now_vn.minute
    time_str = now_vn.strftime('%H:%M:%S')

    state = load_state()
    today_state = state.get(today_str, {
        "morning_sent": False,
        "evening_sent": False,
        "created_tasks": []
    })

    # =========================================================================
    # 1. BUỔI SÁNG 08:00 - 08:30: NHẮC KIẾN TẠO MỤC TIÊU ĐẦU NGÀY
    # =========================================================================
    if current_hour == 8 and not today_state.get("morning_sent", False):
        msg_morning = (
            "🌅 Chào buổi sáng Anh Minh!\n\n"
            "Anh dành 15 phút đầu ngày để ghi lại các kết quả trọng tâm cần hoàn thành trong hôm nay và thời gian dự kiến cho từng việc nhé ạ. ☕✨\n\n"
            "Em sẽ tổng hợp ngay vào bảng checklist và tạo task theo dõi tiến độ trên hệ thống Odoo ERP cho anh!\n\n"
            "✨ Tự do, Gắn kết, Hiệu suất."
        )
        ok = send_zalo_message(CEO_UID, msg_morning)
        if ok:
            print(f"[{time_str}] Đã gửi tin nhắn nhắc nhở đầu ngày 08:00 cho Anh Minh thành công!")
            today_state["morning_sent"] = True
            today_state["morning_sent_at"] = time_str
            state[today_str] = today_state
            save_state(state)

    # =========================================================================
    # 2. BUỔI CHIỀU 17:00 - 17:30: TỔNG KẾT HIỆU SUẤT VÀ GỬI LINK CHECKLIST
    # =========================================================================
    if current_hour >= 17 and not today_state.get("evening_sent", False):
        ceo_tasks = get_today_ceo_tasks(today_str)
        
        task_lines = []
        if ceo_tasks:
            for t in ceo_tasks:
                task_lines.append(f"• Task #{t['id']}: {t['name']}")
        else:
            task_lines.append("• Chưa ghi nhận task trọng tâm nào trên hệ thống.")

        tasks_formatted = "\n".join(task_lines)

        msg_evening = (
            f"🌆 Em chào Anh Minh! Đã đến 17:00 cuối ngày rồi ạ.\n\n"
            f"Em xin phép gửi anh bảng tổng kết các mục tiêu anh đã kiến tạo trong ngày hôm nay:\n"
            f"{tasks_formatted}\n\n"
            f"👉 Đường dẫn kiểm tra chi tiết và cập nhật tiến độ công việc trên Odoo ERP:\n"
            f"🔗 https://erp.mingcoffeemore.com/odoo/project/1\n\n"
            f"Hôm nay anh đánh giá kết quả thực hiện các mục tiêu trên như thế nào ạ? Anh chia sẻ để em ghi nhận nhật ký vận hành và đúc kết hiệu suất ngày nhé! ✨\n\n"
            f"✨ Tự do, Gắn kết, Hiệu suất."
        )
        ok = send_zalo_message(CEO_UID, msg_evening)
        if ok:
            print(f"[{time_str}] Đã gửi báo cáo tổng kết 17:00 cho Anh Minh thành công!")
            today_state["evening_sent"] = True
            today_state["evening_sent_at"] = time_str
            state[today_str] = today_state
            save_state(state)

if __name__ == '__main__':
    run_routine()
