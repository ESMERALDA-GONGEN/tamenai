-- 種類から「貯めた」を廃止し、使った／再投資したの2択に統一

update public.spending_logs
set action_type = '使った'
where action_type = '貯めた';

alter table public.spending_logs
  drop constraint if exists spending_logs_action_type_check;

alter table public.spending_logs
  add constraint spending_logs_action_type_check
  check (action_type in ('使った', '再投資した'));
