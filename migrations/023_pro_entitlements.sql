-- 023: серверное право PRO отдельно от административных полномочий.
-- ПРОЕКТ. НЕ ПРИМЕНЯТЬ без отдельного разрешения Антона. Перед применением: резервная копия (tools/backup_and_verify.sh) и откат 023_rollback.sql.
--
-- Правила:
--  • PRO хранится только здесь, и только сервер (service_role / SQL-редактор владельца) пишет строки.
--  • Клиент может прочитать только свою строку (RLS). Записи у anon и authenticated нет.
--  • Роль создателя (app_admins / is_creator) PRO НЕ даёт. Создатель получает бессрочный PRO отдельной строкой
--    source = 'creator_permanent', expires_at = null. Отзыв админских прав строку не трогает.
--  • Модератор (app_moderators) PRO не даёт.
--  • Покупка PRO (source = 'purchase') административных прав не даёт: is_creator не меняется.
--  • Строку создателя в этой миграции НЕ вставляем: данные в базу без отдельного разрешения не пишем.

create table if not exists public.pro_entitlements(
  uid uuid primary key references auth.users(id) on delete cascade,
  source text not null check (source in ('creator_permanent','purchase','grant')),
  active boolean not null default true,
  expires_at timestamptz,
  updated_at timestamptz not null default now());

alter table public.pro_entitlements enable row level security;
revoke all on public.pro_entitlements from anon, authenticated;
grant select on public.pro_entitlements to authenticated;

drop policy if exists pe_read_own on public.pro_entitlements;
create policy pe_read_own on public.pro_entitlements for select to authenticated using (uid = auth.uid());

-- Проверка PRO. Не читает app_admins и app_moderators; только собственная активная и не истёкшая строка.
create or replace function public.is_pro() returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from public.pro_entitlements
                 where uid = auth.uid() and active and (expires_at is null or expires_at > now())) $$;
grant execute on function public.is_pro() to anon, authenticated;
