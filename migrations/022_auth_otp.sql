-- 022: серверные коды подтверждения (вариант A). ЧЕРНОВИК: в базу НЕ применять без письменного «да» Антона.
-- Только sobranie-test (abcdefghijklmnopqrst). Рабочая база и main не трогаются.
-- Таблица нужна функции netlify/functions/auth-otp.mjs. Клиенты (anon, authenticated) не читают и не пишут её.
-- В таблице только HMAC-хеши: email_key и code_hash. Ни почты, ни кода в открытом виде.

create table if not exists public.auth_otp (
  email_key     text primary key,                       -- HMAC(почта) с серверной солью
  purpose       text not null check (purpose in ('signup', 'recovery')),
  user_id       uuid not null,                          -- id пользователя в auth.users
  code_hash     text not null,                          -- HMAC(назначение, почта, код)
  expires_at    timestamptz not null,                   -- срок кода: 15 минут
  fails         int not null default 0 check (fails >= 0),
  last_sent_at  timestamptz not null,                   -- для кулдауна 60 с
  day_start     timestamptz not null,                   -- начало суточного окна
  issued_count  int not null default 0 check (issued_count >= 0),
  version       int not null default 1,                 -- защита от гонки при обновлении
  created_at    timestamptz not null default now()
);

alter table public.auth_otp enable row level security;
-- политик нет намеренно: anon и authenticated ничего не видят; service_role обходит RLS
revoke all on public.auth_otp from anon, authenticated;
grant select, insert, update, delete on public.auth_otp to service_role;   -- явно: серверная функция

-- поиск аккаунта по почте для серверной функции. Возвращает только id и признак подтверждения
create or replace function public.auth_otp_lookup(p_email text)
returns table (id uuid, confirmed boolean)
language sql
security definer
set search_path = ''
as $$
  select u.id, (u.email_confirmed_at is not null)
  from auth.users u
  where lower(u.email) = lower(p_email)
  limit 1
$$;

revoke all on function public.auth_otp_lookup(text) from public, anon, authenticated;
grant execute on function public.auth_otp_lookup(text) to service_role;
