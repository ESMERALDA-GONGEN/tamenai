-- Run this in Supabase SQL Editor

create table if not exists public.assets (
  id uuid primary key default gen_random_uuid(),
  user_id text not null,
  name text not null,
  asset_type text not null check (asset_type in ('株式','債券','投信','その他')),
  currency text not null default 'JPY' check (currency in ('JPY', 'USD')),
  memo text default '',
  stock_shares numeric(18,6),
  stock_dividend_per_share_annual numeric(18,4),
  bond_face_value numeric(18,2),
  bond_coupon_rate_pct numeric(10,4),
  bond_purchase_date date,
  bond_maturity_date date,
  payment_month_1 int,
  payment_day_1 int,
  payment_month_2 int,
  payment_day_2 int,
  stock_investment_yen numeric(18, 2),
  created_at timestamptz not null default now()
);

create table if not exists public.income_events (
  id uuid primary key default gen_random_uuid(),
  user_id text not null,
  asset_id uuid not null references public.assets(id) on delete cascade,
  scheduled_date date not null,
  planned_amount numeric(12,2) not null check (planned_amount >= 0),
  currency text not null default 'JPY' check (currency in ('JPY', 'USD')),
  planned_amount_local numeric(18,4),
  fx_rate_jpy numeric(18,6),
  memo text default '',
  created_at timestamptz not null default now()
);

create table if not exists public.spending_logs (
  id uuid primary key default gen_random_uuid(),
  user_id text not null,
  income_event_id uuid references public.income_events(id) on delete set null,
  payment_date date not null,
  source_breakdown jsonb not null default '[]'::jsonb,
  used_category text not null check (used_category in ('食事','旅行','体験','その他','再投資')),
  used_title text default '',
  used_amount numeric(12,2) not null check (used_amount >= 0),
  note text default '',
  logged_at timestamptz not null default now()
);

create table if not exists public.suggestion_master (
  id uuid primary key default gen_random_uuid(),
  category text not null check (category in ('食事','旅行','体験')),
  price_min numeric(12,2) not null check (price_min >= 0),
  price_max numeric(12,2) not null check (price_max >= price_min),
  title text not null,
  description text default '',
  icon_key text not null,
  created_at timestamptz not null default now()
);

create table if not exists public.usage_plans (
  id uuid primary key default gen_random_uuid(),
  user_id text not null,
  income_event_id uuid not null references public.income_events(id) on delete cascade,
  suggestion_master_id uuid references public.suggestion_master(id) on delete set null,
  title text not null default '',
  note text default '',
  icon_key text not null default '',
  image_path text,
  created_at timestamptz not null default now()
);

create table if not exists public.fx_rates (
  id uuid primary key default gen_random_uuid(),
  base_currency text not null,
  quote_currency text not null,
  rate numeric(18, 6) not null check (rate > 0),
  as_of date,
  fetched_at timestamptz not null default now()
);

create index if not exists idx_assets_user_id on public.assets(user_id);
create index if not exists idx_events_user_date on public.income_events(user_id, scheduled_date);
create index if not exists idx_logs_user_logged_at on public.spending_logs(user_id, logged_at);
create index if not exists idx_spending_logs_user_payment_date on public.spending_logs(user_id, payment_date desc);
create index if not exists idx_usage_plans_user on public.usage_plans(user_id);
create index if not exists idx_usage_plans_event on public.usage_plans(income_event_id);
create index if not exists idx_fx_rates_pair_fetched on public.fx_rates(base_currency, quote_currency, fetched_at desc);

insert into public.suggestion_master (category, price_min, price_max, title, description, icon_key)
values
  ('食事', 1000, 3000, 'ちょっと良いランチ', '近所の人気店でランチを楽しむ', 'food'),
  ('食事', 3001, 7000, 'コースディナー', '記念日に使える少し贅沢な食事', 'food'),
  ('食事', 7001, 15000, '家族で外食', '家族みんなで満足できる外食', 'food'),
  ('旅行', 3000, 10000, '日帰り温泉', '近場でのんびりリフレッシュ', 'travel'),
  ('旅行', 10001, 30000, '近郊1泊旅行', '週末を使った小旅行', 'travel'),
  ('旅行', 30001, 80000, '国内2-3日旅行', '交通費込みでしっかり旅行', 'travel'),
  ('体験', 1000, 5000, '映画・美術館', '気軽に感性を満たす体験', 'experience'),
  ('体験', 5001, 15000, 'ワークショップ参加', '新しい趣味を試す体験', 'experience'),
  ('体験', 15001, 50000, '1dayアクティビティ', '思い出に残る非日常体験', 'experience')
on conflict do nothing;
