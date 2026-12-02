#!/usr/bin/env python3
"""
Every 15 minutes: Scan recent user messages across all Zalo groups & DMs for
contributions, feedback, suggestions, or personal sharing (even without @mention),
save to company_kb/dong_gop_nhan_su.md, and award +1 interaction point on Odoo.
"""
import datetime
import json
import os
import re
import subprocess

KB_FILE = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/company_kb/dong_gop_nhan_su.md"
STATE_FILE = "/opt/goclaw/scripts/cache/harvested_contrib_hashes.json"
KEYWORDS = [
    "đóng góp", "góp ý", "đề xuất", "tâm sự", "khó khăn", "thử thách",
    "mong muốn", "kiến nghị", "cải thiện", "nên sửa", "góp ý kiến"
]

def main():
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    seen = set()
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                seen = set(json.load(f))
        except Exception:
            seen = set()

    sql = """
    SELECT s.session_key, m->>'content' AS content
    FROM sessions s, jsonb_array_elements(s.messages) m
    WHERE s.updated_at >= NOW() - INTERVAL '30 minutes'
      AND m->>'role' = 'user';
    """
    out = subprocess.check_output(
        ["docker", "exec", "goclaw-postgres-1", "psql", "-U", "goclaw", "-d", "goclaw", "-t", "-A", "-F", "|||", "-c", sql],
        text=True
    )

    added = 0
    for row in out.splitlines():
        parts = row.split("|||", 1)
        if len(parts) < 2:
            continue
        skey, content = parts[0], parts[1].strip()
        if len(content) < 20:
            continue
        low = content.lower()
        if not any(kw in low for kw in KEYWORDS):
            continue
        h = str(hash(skey + "|" + content[:120]))
        if h in seen:
            continue
        seen.add(h)

        m_sender = re.search(r'Người gửi:\s*([^\]\|]+)', content)
        sender = m_sender.group(1).strip() if m_sender else "Nhân sự Ming"
        clean_text = re.sub(r'\[.*?\]', '', content).strip()[:300].replace("\n", " ")
        subprocess.run(
            ["docker", "exec", "goclaw-goclaw-1", "python3", "/app/workspace/odoo_cli.py", "log_contribution", sender, skey.split(":")[-1], clean_text],
            check=False
        )
        added += 1

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen)[-2000:], f)
    print(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Harvested {added} contributions.")

if __name__ == "__main__":
    main()
