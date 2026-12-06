-- 33 · Play Integrity per l'app Android (6 dicembre 2026)
-- Da eseguire a mano nell'editor SQL di Supabase, DOPO 32_blinda_web.sql. Si può rieseguire senza danni. Non tocca i dati.
-- Cambia solo app_config(): in più comunica all'app Android
--   anti_bot_android     'spento' | 'osserva' | 'obbliga'  (cosa deve fare l'app con Play Integrity)
--   integrita_progetto   numero del progetto Google Cloud collegato nella Play Console (non è un segreto)
-- Tutto si regola dalla riga 'anti_bot' di app_config_valori, per esempio:
--   update public.app_config_valori set valore = '{"modo":"web","android":"osserva","progetto":"123456789012"}'::jsonb where chiave = 'anti_bot';
-- modo "web"     + android "osserva": l'app chiede il passo in sottofondo e lo manda se c'è (limiti più alti), ma funziona anche senza.
-- modo "obbliga": passo obbligatorio per tutti, web e Android (il database rifiuta già con 401 chi non l'ha: file 32). Da accendere solo
--   quando tutti hanno una versione dell'app con Play Integrity (alzare versione_minima_android) e la funzione Edge «passo» è aggiornata.
begin;

create or replace function public.app_config()
returns jsonb
language sql stable security definer set search_path = public, pg_temp as $$
  select jsonb_build_object(
    'versione_minima_android', coalesce((select valore from public.app_config_valori where chiave = 'versione_minima_android'), '"0"'::jsonb),
    'messaggio', coalesce((select valore from public.app_config_valori where chiave = 'messaggio'), 'null'::jsonb),
    'chiave_esri', coalesce((select valore from public.app_config_valori where chiave = 'chiave_esri'), 'null'::jsonb),
    'anti_bot_modo', coalesce((select to_jsonb(case when valore ->> 'modo' = 'web' then 'obbliga' else valore ->> 'modo' end)
                               from public.app_config_valori where chiave = 'anti_bot'), '"spento"'::jsonb),
    'anti_bot_android', coalesce((select to_jsonb(case when valore ->> 'modo' = 'obbliga' then 'obbliga'
                                                       when valore ->> 'modo' in ('web', 'osserva') and valore ->> 'android' in ('osserva', 'obbliga') then valore ->> 'android'
                                                       else 'spento' end)
                                  from public.app_config_valori where chiave = 'anti_bot'), '"spento"'::jsonb),
    'integrita_progetto', coalesce((select valore -> 'progetto' from public.app_config_valori where chiave = 'anti_bot'), 'null'::jsonb),
    'assistente_ai', coalesce((select valore from public.app_config_valori where chiave = 'assistente_ai'), 'false'::jsonb))
$$;
revoke all on function public.app_config() from public;
grant execute on function public.app_config() to anon, authenticated;

commit;
