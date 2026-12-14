-- Откат 032: только sobranie-test. Данные согласий удаляются вместе с таблицей (сделайте копию, если нужны).
do $$ declare t text; begin
  foreach t in array array['prayers','posts','prayer_support','quizzes','meets','meet_reqs','messages'] loop
    execute format('drop trigger if exists consent_required on public.%I', t);
  end loop;
end $$;
drop function if exists sob_private.consent_required();
drop function if exists public.export_my_data();
drop function if exists public.withdraw_religious_consent(boolean);
drop function if exists public.record_consent(boolean, boolean, text);
drop table if exists sob_private.export_rate;
drop table if exists sob_private.consent_cutover;
drop table if exists public.user_consents;
