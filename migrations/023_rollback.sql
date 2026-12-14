-- Откат 023. ПРОЕКТ, применять только по отдельному разрешению Антона.
-- Таблица НЕ удаляется: строки PRO (покупки, бессрочный PRO создателя) сохраняются в архивной таблице
-- pro_entitlements_archive_023. Без неё покупки были бы потеряны безвозвратно.
-- Восстановление после повторного применения 023: insert into pro_entitlements select * from pro_entitlements_archive_023 (после проверки).
drop function if exists public.is_pro();
do $$ begin
  if to_regclass('public.pro_entitlements') is not null and to_regclass('public.pro_entitlements_archive_023') is null then
    alter table public.pro_entitlements rename to pro_entitlements_archive_023;
    revoke all on public.pro_entitlements_archive_023 from anon, authenticated;
  end if;
end $$;
