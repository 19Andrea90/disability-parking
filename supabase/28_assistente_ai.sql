-- 28 · «Chiedi a SostAbile» con testo libero (30 novembre 2026)
-- Da eseguire una volta nell'editor SQL di Supabase. Si può rieseguire senza danni.
--
-- L'utente scrive cosa gli serve («domani vado all'ospedale di Udine, mi serve un posto coperto»); la funzione Edge «assistente»
-- lo trasforma, con Cloudflare Workers AI, in una richiesta strutturata (dove, raggio, solo sicuri, coperto, 2 posti…).
-- Gli stalli li cerca poi l'app nella mappa, come per l'assistente a pulsanti: l'AI non inventa mai posti.
-- Privacy: il testo NON viene salvato da nessuna parte; qui si contano solo le richieste per giorno (per i limiti d'uso).
--
-- 1) Contatore d'uso: per giorno e per chiave anonima (impronta di dispositivo + IP fatta dalla funzione), più il totale 'TOT'.
create table if not exists public.assistente_uso (
  giorno date not null,
  chiave text not null,
  n integer not null default 0,
  primary key (giorno, chiave)
);
alter table public.assistente_uso enable row level security;
revoke all on table public.assistente_uso from anon, authenticated;

-- assistente_conta: +1 per la chiave e per il totale del giorno (fuso di Roma). Falso se si supera un limite (e allora non conta).
create or replace function public.assistente_conta(p_chiave text, p_max integer, p_tot integer)
returns boolean
language plpgsql security definer set search_path = public, pg_temp as $$
declare v_g date := (now() at time zone 'Europe/Rome')::date; v_n integer; v_t integer;
begin
  if p_chiave is null or length(p_chiave) < 8 or length(p_chiave) > 80 then return false; end if;
  select n into v_n from public.assistente_uso where giorno = v_g and chiave = p_chiave;
  select n into v_t from public.assistente_uso where giorno = v_g and chiave = 'TOT';
  if coalesce(v_n, 0) >= p_max or coalesce(v_t, 0) >= p_tot then return false; end if;
  insert into public.assistente_uso as a (giorno, chiave, n) values (v_g, p_chiave, 1)
    on conflict (giorno, chiave) do update set n = a.n + 1;
  insert into public.assistente_uso as a (giorno, chiave, n) values (v_g, 'TOT', 1)
    on conflict (giorno, chiave) do update set n = a.n + 1;
  if coalesce(v_t, 0) = 0 then delete from public.assistente_uso where giorno < v_g - 60; end if;  -- pulizia: via i giorni vecchi
  return true;
end $$;
revoke all on function public.assistente_conta(text, integer, integer) from public, anon, authenticated;

-- 2) Interruttore: finché è spento l'app non mostra il campo di testo (resta l'assistente a pulsanti).
--    Accendere, DOPO aver messo i segreti della funzione:  insert into public.app_config_valori (chiave, valore) values ('assistente_ai', 'true') on conflict (chiave) do update set valore = excluded.valore;
--    Spegnere: update public.app_config_valori set valore = 'false' where chiave = 'assistente_ai';
create or replace function public.app_config()
returns jsonb
language sql stable security definer set search_path = public, pg_temp as $$
  select jsonb_build_object(
    'versione_minima_android', coalesce((select valore from public.app_config_valori where chiave = 'versione_minima_android'), '"0"'::jsonb),
    'messaggio', coalesce((select valore from public.app_config_valori where chiave = 'messaggio'), 'null'::jsonb),
    'chiave_esri', coalesce((select valore from public.app_config_valori where chiave = 'chiave_esri'), 'null'::jsonb),
    'anti_bot_modo', coalesce((select to_jsonb(valore ->> 'modo') from public.app_config_valori where chiave = 'anti_bot'), '"spento"'::jsonb),
    'assistente_ai', coalesce((select valore from public.app_config_valori where chiave = 'assistente_ai'), 'false'::jsonb))
$$;
revoke all on function public.app_config() from public;
grant execute on function public.app_config() to anon, authenticated;

-- Controlli (non cambiano nulla):
--   select public.app_config() - 'chiave_esri';      -- deve contenere "assistente_ai": false (o true se acceso)
--   select giorno, chiave, n from public.assistente_uso where chiave = 'TOT' order by giorno desc limit 14;   -- domande al giorno
