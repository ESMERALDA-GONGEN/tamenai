-- 記録の「種類」(action_type) を廃止し、「再投資」はカテゴリ (used_category) に統合する。

alter table public.spending_logs
  drop constraint if exists spending_logs_used_category_check;

-- 旧データ: 「再投資した」はカテゴリを「再投資」に寄せる
update public.spending_logs
set used_category = '再投資'
where action_type = '再投資した';

alter table public.spending_logs
  add constraint spending_logs_used_category_check
  check (used_category in ('食事', '旅行', '体験', 'その他', '再投資'));

alter table public.spending_logs
  drop constraint if exists spending_logs_action_type_check;

alter table public.spending_logs
  drop column if exists action_type;
