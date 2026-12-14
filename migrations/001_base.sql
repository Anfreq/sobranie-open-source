-- «Собрание»: схема базы данных
create table if not exists public.profiles(
  uid uuid primary key default auth.uid() references auth.users on delete cascade,
  name text, photo text, banner text, city text, church text, about text,
  mins jsonb default '[]', verse text, vref text, langs text, soc jsonb default '{}',
  updated_at timestamptz default now());

create table if not exists public.prayers(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  who text not null, anon boolean default false, city text, country text,
  t text not null check (char_length(t) between 2 and 500),
  answered jsonb, created_at timestamptz default now());

create table if not exists public.prayer_hits(
  prayer_id bigint references public.prayers on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  created_at timestamptz default now(), primary key(prayer_id,uid));

create table if not exists public.prayer_support(
  id bigint generated always as identity primary key,
  prayer_id bigint not null references public.prayers on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  who text not null, t text not null check (char_length(t) between 1 and 200),
  created_at timestamptz default now());

create table if not exists public.quizzes(
  id text primary key, uid uuid not null default auth.uid() references auth.users on delete cascade,
  title text not null, author text, data jsonb not null, created_at timestamptz default now());

create table if not exists public.quiz_results(
  id bigint generated always as identity primary key,
  quiz_id text not null references public.quizzes on delete cascade,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  name text, score int, total int, wrong jsonb default '[]', created_at timestamptz default now());

create table if not exists public.reports(
  id bigint generated always as identity primary key,
  uid uuid not null default auth.uid() references auth.users on delete cascade,
  kind text, ref text, who text, what text, created_at timestamptz default now());

create or replace function public.is_creator() returns boolean language sql stable as
$$ select coalesce(auth.jwt()->>'email','') = 'nobody@invalid.example' $$;

alter table public.profiles enable row level security;
alter table public.prayers enable row level security;
alter table public.prayer_hits enable row level security;
alter table public.prayer_support enable row level security;
alter table public.quizzes enable row level security;
alter table public.quiz_results enable row level security;
alter table public.reports enable row level security;

-- читать могут все, у кого есть сессия (включая гостей); менять — только своё
create policy "p_read" on public.profiles for select using (true);
create policy "p_ins" on public.profiles for insert with check (uid = auth.uid());
create policy "p_upd" on public.profiles for update using (uid = auth.uid());

create policy "pr_read" on public.prayers for select using (true);
create policy "pr_ins" on public.prayers for insert with check (uid = auth.uid());
create policy "pr_upd" on public.prayers for update using (uid = auth.uid());
create policy "pr_del" on public.prayers for delete using (uid = auth.uid() or public.is_creator());

create policy "h_read" on public.prayer_hits for select using (true);
create policy "h_ins" on public.prayer_hits for insert with check (uid = auth.uid());
create policy "h_del" on public.prayer_hits for delete using (uid = auth.uid());

create policy "s_read" on public.prayer_support for select using (true);
create policy "s_ins" on public.prayer_support for insert with check (uid = auth.uid());
create policy "s_del" on public.prayer_support for delete using (uid = auth.uid() or public.is_creator());

create policy "q_read" on public.quizzes for select using (true);
create policy "q_ins" on public.quizzes for insert with check (uid = auth.uid());
create policy "q_del" on public.quizzes for delete using (uid = auth.uid() or public.is_creator());

-- результаты видят только тот, кто проходил, и автор викторины
create policy "r_read" on public.quiz_results for select using (
  uid = auth.uid() or exists(select 1 from public.quizzes q where q.id = quiz_id and q.uid = auth.uid()));
create policy "r_ins" on public.quiz_results for insert with check (uid = auth.uid());

-- жалобы видит и удаляет только создатель приложения
create policy "rep_ins" on public.reports for insert with check (uid = auth.uid());
create policy "rep_read" on public.reports for select using (public.is_creator());
create policy "rep_del" on public.reports for delete using (public.is_creator());

-- доступ через API (в проекте выключена автоматическая выдача прав)
grant usage on schema public to anon, authenticated;
grant select on public.profiles, public.prayers, public.prayer_hits, public.prayer_support, public.quizzes to anon;
grant select, insert, update, delete on public.profiles, public.prayers, public.prayer_hits, public.prayer_support,
  public.quizzes, public.quiz_results, public.reports to authenticated;
grant execute on function public.is_creator() to anon, authenticated;

-- уникальный ник
alter table public.profiles add column if not exists nick text;
create unique index if not exists profiles_nick_key on public.profiles (lower(nick));
alter table public.profiles add constraint nick_format check (nick is null or nick ~ '^[a-z0-9._]{3,24}$');
alter table public.prayers add column if not exists nick text;
alter table public.prayer_support add column if not exists nick text;
alter table public.quiz_results add column if not exists nick text;
