#!/usr/bin/env python3
"""
Every 15 minutes: Silently read quan_ly_raw_log.jsonl from MING|Quản lý (3848125694699364170),
extract operational issues/incidents (even without @mention), and append to ceo_private_issues.md.
Zero messages sent.
"""
import datetime
import json
import os

RAW_LOG = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/.media/quan_ly_raw_log.jsonl"
ISSUES_FILE = "/var/lib/docker/volumes/goclaw_goclaw-workspace/_data/company_kb/ceo_private_issues.md"
OFFSET_FILE = "/opt/goclaw/scripts/cache/quan_ly_log_offset.txt"

ISSUE_KEYWORDS = [
    "sự cố", "khó khăn", "không kịp", "thiếu", "lỗi", "hỏng", "chậm", "phàn nàn",
    "sức khỏe", "tinh thần", "quá tải", "ca sáng", "ca chiều", "ca tối", "giao hàng",
    "chưa liên hệ", "cần hỗ trợ", "vấn đề", "doanh thu", "nguyên liệu", "máy pha"
]

def main():
    if not os.path.exists(RAW_LOG):
        return
    offset = 0
    if os.path.exists(OFFSET_FILE):
        try:
            offset = int(open(OFFSET_FILE).read().strip() or "0")
        except Exception:
            offset = 0

    with open(RAW_LOG, "r", encoding="utf-8") as f:
        f.seek(offset)
        new_lines = f.readlines()
        new_offset = f.tell()

    os.makedirs(os.path.dirname(OFFSET_FILE), exist_ok=True)
    with open(OFFSET_FILE, "w") as f:
        f.write(str(new_offset))

    entries = []
    for line in new_lines:
        try:
            obj = json.loads(line.strip())
        except Exception:
            continue
        content = (obj.get("content") or "").strip()
        sender = obj.get("sender") or "Quản lý"
        if len(content) < 15:
            continue
        low = content.lower()
        if any(kw in low for kw in ISSUE_KEYWORDS):
            now_vn = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M")
            entries.append(f"- **[{now_vn}] [{sender}]:** {content.replace(chr(10), ' ')}")

    if entries:
        with open(ISSUES_FILE, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(entries) + "\n")
    print(f"Harvested {len(entries)} private CEO issues.")

if __name__ == "__main__":
    main()
