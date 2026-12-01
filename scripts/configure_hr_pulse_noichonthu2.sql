-- Restrict Daily HR Pulse (14:30) exclusively to Zalo group "MING-Nơi chốn thứ 2" (6214157677241296400) with attached image
BEGIN;

UPDATE cron_jobs
SET enabled = false,
    updated_at = NOW()
WHERE name IN (
  'ming_hr_daily_pulse_a2',
  'ming_hr_daily_pulse_a3',
  'ming_hr_daily_pulse_ld',
  'ming_hr_daily_pulse_pr',
  'ming_hr_daily_pulse_pt'
);

INSERT INTO cron_jobs (
  id, agent_id, name, enabled, schedule_kind, cron_expression,
  timezone, payload, delete_after_run, next_run_at,
  created_at, updated_at, tenant_id, stateless,
  deliver, deliver_channel, deliver_to, wake_heartbeat
) VALUES (
  '01a1edab-47c8-7589-a2c5-621415767724',
  '01a1e29b-fcc0-74c1-acee-6321513a68ed',
  'ming_hr_daily_pulse_noichonthu2',
  true,
  'cron',
  '30 14 * * *',
  'Asia/Ho_Chi_Minh',
  '{"kind": "agent_turn", "message": "Bây giờ là 14h30 chiều. Hãy gọi lệnh `odoo_cli send_daily_hr_pulse ''Ming Coffee''` để lấy nội dung câu hỏi mở nhân sự theo đúng thứ hôm nay.\n\nQUY TẮC BẮT BUỘC:\n1. Gửi nội dung chính `message` kèm ảnh `/app/workspace/.media/hr_pulse_ming.jpg` vào nhóm Zalo.\n2. CHỈ xuất ra DUY NHẤT phần nội dung chính của trường `message` từ kết quả lệnh trên, đính kèm media `/app/workspace/.media/hr_pulse_ming.jpg`.\n3. TUYỆT ĐỐI KHÔNG chào anh Minh, KHÔNG nói ''Dạ em chào anh Minh...'', KHÔNG giải thích hay thêm bất kỳ câu dẫn nào."}'::jsonb,
  false,
  '2026-12-02 07:30:00+00',
  NOW(),
  NOW(),
  '0193a5b0-7000-7000-8000-000000000001',
  false,
  true,
  'zalo-ming-ai',
  '6214157677241296400',
  false
)
ON CONFLICT (id) DO UPDATE SET
  enabled = EXCLUDED.enabled,
  cron_expression = EXCLUDED.cron_expression,
  payload = EXCLUDED.payload,
  deliver_to = EXCLUDED.deliver_to,
  next_run_at = EXCLUDED.next_run_at,
  updated_at = NOW();

COMMIT;
