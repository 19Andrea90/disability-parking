-- 26 · «I tuoi contributi»: punti e traguardi di chi aiuta la mappa (29 novembre 2026)
-- Da eseguire una volta nell'editor SQL di Supabase. Si può rieseguire senza danni. NON modifica dati.
--
-- public.miei_contributi(p_device text[]) -> jsonb con i conteggi dei contributi fatti da uno o più telefoni (gli stessi codici di
-- mie_segnalazioni: il codice è casuale e lo conosce solo l'app che lo ha creato). Solo numeri, nessuna posizione, nessun dato di altri.
--   aggiunti      posti segnalati ancora in mappa (proposto, verificato, ufficiale)
--   approvati     di questi, quelli verificati o ufficiali
--   ufficiali     di questi, quelli diventati ufficiali (dati del Comune)
--   foto          posti segnalati con foto e poi approvati
--   conferme      risposte «c'è / non c'è più» date sul posto
--   conf_punti    conferme che danno punti: al massimo 10 al giorno (giorno di Roma), contro chi prova a forzare
--   max_comune    il massimo di conferme date in uno stesso comune
--   comuni        comuni diversi in cui si è contribuito (posti segnalati o confermati)
--   problemi_ok   problemi segnalati («C'è un problema?») che l'admin ha risolto
--   grazie        conferme «c'è» date da ALTRI telefoni ai posti segnalati da te
-- I punti li calcola l'app (vedi PUNTI in app.js): niente classifiche, nessun confronto con altri.
create or replace function public.miei_contributi(p_device text[])
returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare v jsonb;
begin
  if coalesce(array_length(p_device, 1), 0) not between 1 and 20 then return '{}'::jsonb; end if;
  with miei as (
    select s.id, s.stato, s.foto_url, s.comune from public.stalli s
    where s.fonte = 'utente' and s.device_id = any(p_device) and s.stato in ('proposto','verificato','ufficiale')
  ),
  conf as (
    select c.stallo_id, c.created_at, st.comune from public.conferme c join public.stalli st on st.id = c.stallo_id
    where c.device_id = any(p_device) and c.esito in ('esiste','non_esiste')
  ),
  per_giorno as (select (created_at at time zone 'Europe/Rome')::date g, count(*) n from conf group by 1),
  per_comune as (select comune, count(*) n from conf where comune is not null group by 1)
  select jsonb_build_object(
    'aggiunti',    (select count(*) from miei),
    'approvati',   (select count(*) from miei where stato in ('verificato','ufficiale')),
    'ufficiali',   (select count(*) from miei where stato = 'ufficiale'),
    'foto',        (select count(*) from miei where foto_url is not null and stato in ('verificato','ufficiale')),
    'conferme',    (select count(*) from conf),
    'conf_punti',  (select coalesce(sum(least(n, 10)), 0) from per_giorno),
    'max_comune',  (select coalesce(max(n), 0) from per_comune),
    'comuni',      (select count(distinct c) from (select comune c from miei union select comune from conf) x where c is not null),
    'problemi_ok', (select count(*) from public.problemi_posti p where p.device_id = any(p_device) and p.stato = 'risolto'),
    'grazie',      (select count(*) from public.conferme c where c.stallo_id in (select id from miei) and c.esito = 'esiste'
                      and (c.device_id is null or not (c.device_id = any(p_device))))
  ) into v;
  return v;
end $$;
revoke all on function public.miei_contributi(text[]) from public;
grant execute on function public.miei_contributi(text[]) to anon, authenticated;
