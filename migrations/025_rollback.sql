-- Откат 025: убирает только функцию grant_creator_pro. Строки pro_entitlements НЕ удаляются
-- (уже выданный PRO остаётся; его отзыв — отдельным решением владельца).
begin;
drop function if exists public.grant_creator_pro(uuid);
commit;
