-- 32 · Dati blindati sul web, limiti più bassi (5 dicembre 2026)
-- Da eseguire a mano nell'editor SQL di Supabase, DOPO 24_passo_anti_bot.sql. Si può rieseguire senza danni. Non tocca i dati degli stalli.
-- Appena eseguito cambiano SOLO i limiti (punto B). Il blocco del web senza verifica (punto A) si accende a parte, con:
--   update public.app_config_valori set valore = '{"modo":"web"}'::jsonb where chiave = 'anti_bot';
-- e si spegne tornando a '{"modo":"osserva"}'.
--
-- A) Nuovo modo "web" (oltre a spento / osserva / obbliga):
--    una richiesta che arriva da una pagina web (intestazione Origin di un sito, che il browser scrive da solo e la pagina non
--    può cambiare) riceve dati solo con un passo valido, cioè dopo la verifica Turnstile: altrimenti 401 e nessun dato.
--    L'app Android (Origin https://localhost) continua a funzionare senza passo, con i limiti del punto B.
--    All'app web il modo "web" viene comunicato come "obbliga": sa già cosa fare, non serve una versione nuova.
--    LIMITE NOTO: uno script può non mandare Origin e presentarsi come l'app Android. Per questo chi è senza passo ha limiti
--    più bassi; la chiusura vera arriverà con Play Integrity (docs/anti-bot.md).
-- B) Limiti per indirizzo IP (prima 300 in 10 minuti e 2000 al giorno per tutti):
--    con passo valido  300 in 10 minuti,  800 al giorno;
--    senza passo       200 in 10 minuti,  500 al giorno.
-- C) Nuovo contatore accessi_dati.web_negati: richieste dal web rifiutate perché senza passo (serve agli avvisi email).
begin;

alter table public.accessi_dati add column if not exists web_negati integer not null default 0;

create or replace function public._limite_dati(p_peso integer default 1)
returns boolean
language plpgsql volatile security definer set search_path = public, pg_temp as $$
declare
  v_h json;
  v_ip text;
  v_giorno date := (now() at time zone 'Europe/Rome')::date;
  v_fin timestamptz := date_bin(interval '10 minutes', now(), timestamptz '2000-01-01 00:00:00+00');
  v_nf integer;
  v_ng integer;
  v_attesa integer;
  v_modo text;
  v_passo boolean := false;
  v_cp integer := 0;
  v_sp integer := 0;
  v_or text;
  v_web boolean := false;
  v_maxf integer := 200;
  v_maxg integer := 500;
begin
  if public.is_admin() then return true; end if;     -- gli admin non hanno limite
  p_peso := greatest(1, least(coalesce(p_peso, 1), 50));
  begin v_h := nullif(current_setting('request.headers', true), '')::json; exception when others then v_h := null; end;
  v_ip := coalesce(nullif(btrim(v_h ->> 'cf-connecting-ip'), ''),
                   nullif(btrim(split_part(coalesce(v_h ->> 'x-forwarded-for', ''), ',', 1)), ''), 'sconosciuto');
  begin
    if position(':' in v_ip) > 0 then v_ip := network(set_masklen(v_ip::inet, 64))::text; end if;
  exception when others then v_ip := left(v_ip, 64);
  end;
  v_ip := left(v_ip, 64);

  begin select valore ->> 'modo' into v_modo from public.app_config_valori where chiave = 'anti_bot'; exception when others then v_modo := null; end;
  if v_modo is null or v_modo not in ('osserva', 'obbliga', 'web') then v_modo := 'spento'; end if;
  if v_modo <> 'spento' then
    v_passo := public._passo_valido();
    v_cp := case when v_passo then 1 else 0 end;
    v_sp := 1 - v_cp;
    -- pagina web = Origin presente e diversa da quella dell'app Android (https://localhost, capacitor://localhost) o di una prova in locale
    v_or := lower(btrim(coalesce(v_h ->> 'origin', '')));
    v_web := v_or <> '' and v_or !~ '^[a-z]+://(localhost|127\.0\.0\.1|\[::1\])(:[0-9]+)?$';
    if not v_passo and (v_modo = 'obbliga' or (v_modo = 'web' and v_web)) then
      -- niente dati: si conta solo il tentativo senza passo (non consuma il limite dell'IP)
      insert into public.accessi_dati as a (ip, giorno, finestra, n_finestra, n_giorno, senza_passo, web_negati)
      values (v_ip, v_giorno, v_fin, 0, 0, 1, case when v_web then 1 else 0 end)
      on conflict (ip, giorno) do update set senza_passo = a.senza_passo + 1,
        web_negati = a.web_negati + case when v_web then 1 else 0 end;
      perform set_config('response.status', '401', true);
      return false;
    end if;
  end if;
  if v_passo then v_maxf := 300; v_maxg := 800; end if;

  insert into public.accessi_dati as a (ip, giorno, finestra, n_finestra, n_giorno, con_passo, senza_passo)
  values (v_ip, v_giorno, v_fin, p_peso, p_peso, v_cp, v_sp)
  on conflict (ip, giorno) do update set
    n_finestra = case when a.finestra = v_fin then a.n_finestra + p_peso else p_peso end,
    finestra = v_fin,
    n_giorno = a.n_giorno + p_peso,
    con_passo = a.con_passo + v_cp,
    senza_passo = a.senza_passo + v_sp
  returning a.n_finestra, a.n_giorno into v_nf, v_ng;

  if v_nf > v_maxf or v_ng > v_maxg then
    update public.accessi_dati set bloccati = bloccati + 1 where ip = v_ip and giorno = v_giorno;
    v_attesa := case when v_ng > v_maxg then 3600 else greatest(1, extract(epoch from (v_fin + interval '10 minutes' - now()))::integer) end;
    perform set_config('response.status', '429', true);
    perform set_config('response.headers', json_build_array(json_build_object('Retry-After', v_attesa::text))::text, true);
    return false;
  end if;

  if v_ng = p_peso then      -- primo accesso del giorno per questo IP: ne approfitto per togliere le righe vecchie e i passi scaduti
    delete from public.accessi_dati where giorno < v_giorno - 30;
    delete from public.passi where scade < now();
  end if;
  return true;
end $$;
revoke all on function public._limite_dati(integer) from public, anon, authenticated;

-- app_config(): come nel file 28 (con assistente_ai), ma il modo "web" viene comunicato come "obbliga" (l'app web chiede il passo prima dei dati;
-- l'app Android ignora questo valore).
create or replace function public.app_config()
returns jsonb
language sql stable security definer set search_path = public, pg_temp as $$
  select jsonb_build_object(
    'versione_minima_android', coalesce((select valore from public.app_config_valori where chiave = 'versione_minima_android'), '"0"'::jsonb),
    'messaggio', coalesce((select valore from public.app_config_valori where chiave = 'messaggio'), 'null'::jsonb),
    'chiave_esri', coalesce((select valore from public.app_config_valori where chiave = 'chiave_esri'), 'null'::jsonb),
    'anti_bot_modo', coalesce((select to_jsonb(case when valore ->> 'modo' = 'web' then 'obbliga' else valore ->> 'modo' end)
                               from public.app_config_valori where chiave = 'anti_bot'), '"spento"'::jsonb),
    'assistente_ai', coalesce((select valore from public.app_config_valori where chiave = 'assistente_ai'), 'false'::jsonb))
$$;
revoke all on function public.app_config() from public;
grant execute on function public.app_config() to anon, authenticated;

commit;

-- Controlli dopo l'esecuzione (non cambiano nulla):
--   select public.app_config() ->> 'anti_bot_modo';      -- "osserva" finché non si accende il modo web, poi "obbliga"
--   select giorno, sum(con_passo) con, sum(senza_passo) senza, sum(web_negati) web_negati, sum(bloccati) blocchi
--     from public.accessi_dati group by 1 order by 1 desc limit 7;
