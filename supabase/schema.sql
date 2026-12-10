-- Chạy 1 lần trong Supabase SQL Editor (project xuong-phim-ai).
create table if not exists studio_items (id text primary key, day date, code text, "group" text, status text,
  script jsonb, video_ref text, qa jsonb, render_info jsonb, from_backup text, updated_at timestamptz);
create table if not exists studio_posts (id text primary key, item_id text, day date, channel text, mode text,
  due_at timestamptz, status text, attempts int default 0, caption text, remote_id text, error text,
  published_at timestamptz, confirmed_at timestamptz);
create index if not exists studio_posts_status_due on studio_posts(status, due_at);
create table if not exists studio_published (id bigserial primary key, day date, item_id text, keyword text, topic text,
  template text, "group" text, product_ids jsonb default '[]');
create index if not exists studio_published_day on studio_published(day);
create table if not exists studio_backups (id text primary key, "group" text, script jsonb, video_ref text, created_at timestamptz);
create table if not exists studio_events (id bigserial primary key, ts timestamptz, level text, stage text, message text, data jsonb);
create table if not exists studio_metrics (id bigserial primary key, ts timestamptz, post_id text, channel text, "values" jsonb);
create table if not exists studio_kv (key text primary key, value jsonb);

-- Chỉ service role truy cập (bật RLS, không tạo policy cho anon)
alter table studio_items enable row level security; alter table studio_posts enable row level security;
alter table studio_published enable row level security; alter table studio_backups enable row level security;
alter table studio_events enable row level security; alter table studio_metrics enable row level security;
alter table studio_kv enable row level security;

-- Vault: lưu refresh token TikTok xoay vòng (mã hóa). Chỉ service_role gọi được.
create or replace function studio_secret_get(p_name text) returns text
language sql security definer set search_path = public, vault as $$
  select decrypted_secret from vault.decrypted_secrets where name = p_name limit 1;
$$;
create or replace function studio_secret_set(p_name text, p_value text) returns void
language plpgsql security definer set search_path = public, vault as $$
declare sid uuid;
begin
  select id into sid from vault.secrets where name = p_name;
  if sid is null then perform vault.create_secret(p_value, p_name);
  else perform vault.update_secret(sid, p_value); end if;
end; $$;
revoke all on function studio_secret_get(text) from public, anon, authenticated;
revoke all on function studio_secret_set(text, text) from public, anon, authenticated;
grant execute on function studio_secret_get(text) to service_role;
grant execute on function studio_secret_set(text, text) to service_role;

-- Dọn dẹp: giữ 90 ngày nhật ký/số liệu (gói miễn phí 500MB)
-- select cron.schedule('studio-cleanup', '0 20 * * *', $$delete from studio_events where ts < now() - interval '90 days';
--   delete from studio_metrics where ts < now() - interval '180 days';$$);
