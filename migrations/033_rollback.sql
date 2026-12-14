-- Откат 033: только sobranie-test. Подписки на уведомления удаляются вместе с таблицей (люди включат заново).
drop trigger if exists push_enqueue on public.notifications;
drop function if exists sob_private.push_enqueue();
drop function if exists public.push_claim(int);
drop function if exists public.push_report(bigint[], bigint[], bigint[], bigint[]);
drop function if exists public.push_stats();
drop function if exists public.push_set_cats(text, text);
drop function if exists public.push_unsubscribe_all();
drop function if exists public.push_unsubscribe(text);
drop function if exists public.push_subscribe(text, text, text, text, text);
drop table if exists sob_private.push_outbox;
drop function if exists sob_private.push_cat(text);
drop function if exists sob_private.push_endpoint_ok(text);
drop table if exists public.push_subscriptions;
