-- v7: USD建て資産とUSD/JPY換算対応

alter table public.assets
  add column if not exists currency text not null default 'JPY';

alter table public.assets
  drop constraint if exists assets_currency_check;

alter table public.assets
  add constraint assets_currency_check check (currency in ('JPY', 'USD'));

alter table public.income_events
  add column if not exists currency text not null default 'JPY',
  add column if not exists planned_amount_local numeric(18, 4),
  add column if not exists fx_rate_jpy numeric(18, 6);

alter table public.income_events
  drop constraint if exists income_events_currency_check;

alter table public.income_events
  add constraint income_events_currency_check check (currency in ('JPY', 'USD'));

update public.income_events
set
  currency = coalesce(currency, 'JPY'),
  planned_amount_local = coalesce(planned_amount_local, planned_amount),
  fx_rate_jpy = coalesce(fx_rate_jpy, 1)
where planned_amount_local is null or fx_rate_jpy is null;

create table if not exists public.fx_rates (
  id uuid primary key default gen_random_uuid(),
  base_currency text not null,
  quote_currency text not null,
  rate numeric(18, 6) not null check (rate > 0),
  as_of date,
  fetched_at timestamptz not null default now()
);

create index if not exists idx_fx_rates_pair_fetched
  on public.fx_rates(base_currency, quote_currency, fetched_at desc);
