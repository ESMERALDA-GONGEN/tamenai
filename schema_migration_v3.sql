-- Run in Supabase SQL Editor after schema.sql / v2.
-- 日付単位の記録 + 入金内訳JSON + income_event_id は任意（ON DELETE SET NULL）

alter table public.spending_logs
  add column if not exists payment_date date,
  add column if not exists source_breakdown jsonb not null default '[]'::jsonb;

-- 既存行: 単一 income_event から payment_date と内訳を復元
update public.spending_logs sl
set
  payment_date = ie.scheduled_date,
  source_breakdown = jsonb_build_array(
    jsonb_build_object(
      'income_event_id', ie.id::text,
      'asset_name', coalesce(a.name, ''),
      'planned_amount', ie.planned_amount
    )
  )
from public.income_events ie
left join public.assets a on a.id = ie.asset_id
where sl.income_event_id is not null
  and ie.id = sl.income_event_id
  and sl.payment_date is null;

-- 結合できなかった行は logged_at の日付へ
update public.spending_logs
set payment_date = (logged_at at time zone 'utc')::date
where payment_date is null;

alter table public.spending_logs
  alter column payment_date set not null;

alter table public.spending_logs
  drop constraint if exists spending_logs_income_event_id_fkey;

alter table public.spending_logs
  alter column income_event_id drop not null;

alter table public.spending_logs
  add constraint spending_logs_income_event_id_fkey
  foreign key (income_event_id) references public.income_events(id) on delete set null;

create index if not exists idx_spending_logs_user_payment_date
  on public.spending_logs(user_id, payment_date desc);
