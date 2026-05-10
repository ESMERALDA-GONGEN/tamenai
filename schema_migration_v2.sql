-- Run in Supabase SQL Editor after initial schema.sql (additive migration).

alter table public.assets
  add column if not exists stock_shares numeric(18,6),
  add column if not exists stock_dividend_per_share_annual numeric(18,4),
  add column if not exists bond_face_value numeric(18,2),
  add column if not exists bond_coupon_rate_pct numeric(10,4),
  add column if not exists bond_purchase_date date,
  add column if not exists bond_maturity_date date,
  add column if not exists payment_month_1 int,
  add column if not exists payment_day_1 int,
  add column if not exists payment_month_2 int,
  add column if not exists payment_day_2 int;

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

create index if not exists idx_usage_plans_user on public.usage_plans(user_id);
create index if not exists idx_usage_plans_event on public.usage_plans(income_event_id);
