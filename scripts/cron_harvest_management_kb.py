#!/usr/bin/env python3
"""
Daily 23:00 VN: Harvest meaningful management/strategy messages from Ming Quản Lý (3848125694699364170)
into /var/lib/docker/volumes/goclaw_goclaw-workspace/_data/company_kb/management_insights.md
without sending any Zalo message.
"""
import datetime
import json
import os
import subprocess

GROUP_ID = "3848125694699364170"
KB_FILE = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/company_kb/management_insights.md"

KEYWORDS = [
    "chiến lược", "đề xuất", "cải thiện", "tối ưu", "giải pháp", "phương án",
    "doanh thu", "menu", "quy trình", "khách hàng", "nhân sự", "kiotviet",
    "odoo", "marketing", "bán mang đi", "online", "shopee", "tiktok", "kpi"
]

def main():
    now_vn = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    today_vn = now_vn.strftime("%Y-%m-%d")

    sql = f"""
    SELECT m->>'role' AS role, m->>'content' AS content, s.updated_at
    FROM sessions s, jsonb_array_elements(s.messages) m
    WHERE s.session_key LIKE '%{GROUP_ID}%'
      AND s.updated_at >= NOW() - INTERVAL '24 hours'
      AND m->>'role' = 'user'
    ORDER BY s.updated_at ASC;
    """
    out = subprocess.check_output(
        ["docker", "exec", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw", "-t", "-A", "-F", "|||", "-c", sql],
        text=True
    )

    existing = ""
    if os.path.exists(KB_FILE):
        with open(KB_FILE, "r", encoding="utf-8") as f:
            existing = f.read()

    added = 0
    lines_to_add = []
    for row in out.splitlines():
        parts = row.split("|||")
        if len(parts) < 2:
            continue
        content = parts[1].strip()
        if len(content) < 25:
            continue
        low = content.lower()
        if any(kw in low for kw in KEYWORDS):
            snippet = content[:300].replace("\n", " ")
            if snippet[:80] not in existing:
                lines_to_add.append(f"- **[{today_vn}]** {snippet}")
                existing += snippet
                added += 1

    if lines_to_add:
        with open(KB_FILE, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(lines_to_add) + "\n")

    print(f"[{now_vn.strftime('%Y-%m-%d %H:%M:%S')}] Harvested {added} strategic insights from Ming Quản Lý.")

if __name__ == "__main__":
    main()
