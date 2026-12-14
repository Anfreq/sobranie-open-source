-- Только чтение: инвентаризация функций public и sob_private. Ничего не меняет.
-- Результат — один JSON-массив. Для каждой функции: аргументы, SECURITY DEFINER,
-- proconfig (search_path), EXECUTE для PUBLIC, anon, authenticated, service_role.
set transaction read only;
select coalesce(json_agg(t order by t.схема, t.функция, t.аргументы), '[]'::json)
from (
  select n.nspname as схема,
         p.proname as функция,
         pg_get_function_identity_arguments(p.oid) as аргументы,
         p.prosecdef as security_definer,
         coalesce(array_to_string(p.proconfig, ';'), '') as proconfig,
         has_function_privilege('public', p.oid, 'EXECUTE') as exec_public,
         has_function_privilege('anon', p.oid, 'EXECUTE') as exec_anon,
         has_function_privilege('authenticated', p.oid, 'EXECUTE') as exec_authenticated,
         has_function_privilege('service_role', p.oid, 'EXECUTE') as exec_service_role
  from pg_proc p
  join pg_namespace n on n.oid = p.pronamespace
  where n.nspname in ('public', 'sob_private') and p.prokind = 'f'
) t;
