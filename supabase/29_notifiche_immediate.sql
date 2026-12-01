-- 29 · Email immediate all'admin (1 dicembre 2026)
-- Da eseguire una volta nell'editor SQL di Supabase. Si può rieseguire senza danni. NON cancella né modifica dati esistenti.
--
-- Perché: le email partivano solo dal controllo programmato su GitHub, che sul piano gratuito parte 2-3 volte al giorno
-- invece che ogni 15 minuti. Ora il database chiama subito la funzione "notifica" quando arriva:
--   - un suggerimento (suggerimenti);
--   - un posto segnalato da un utente (stalli con fonte 'utente'; gli import di dati non la chiamano);
--   - un problema segnalato su un posto (problemi_posti).
-- La chiamata parte dopo il salvataggio (pg_net, in background): se qualcosa va storto la segnalazione si salva lo stesso.
-- La chiave nell'intestazione è quella pubblica (anon) già presente nell'app: serve solo a passare il controllo
-- di Supabase; la funzione poi rilegge la riga con la propria chiave di servizio e manda al massimo un'email per riga.
begin;

create extension if not exists pg_net with schema extensions;

-- Righe per cui l'email è già partita (la usano la funzione e lo script di riserva su GitHub). Nessun accesso dal pubblico.
create table if not exists public.notifiche_inviate (
  tabella text not null,
  riga    text not null,
  inviata timestamptz not null default now(),
  primary key (tabella, riga)
);
alter table public.notifiche_inviate enable row level security;
revoke all on public.notifiche_inviate from anon, authenticated;

create or replace function public.notifica_admin() returns trigger
language plpgsql security definer set search_path = public, extensions, pg_temp as $$
begin
  begin
    perform net.http_post(
      url     := 'https://wwereqrojlwktgwlrsib.supabase.co/functions/v1/notifica',
      body    := jsonb_build_object('tabella', tg_table_name, 'id', new.id::text),
      headers := jsonb_build_object('Content-Type', 'application/json',
                                    'Authorization', 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Ind3ZXJlcXJvamx3a3Rnd2xyc2liIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTI4MjMzMjYsImV4cCI6MjEwODM5OTMyNn0.vOaCaVc8kaqsRT_o_TP01CbyX9SN-Af1fKjSZ3NxQys'),
      timeout_milliseconds := 10000);
  exception when others then
    null;  -- mai bloccare il salvataggio per colpa dell'email
  end;
  return new;
end $$;
revoke all on function public.notifica_admin() from public, anon, authenticated;

drop trigger if exists suggerimenti_notifica on public.suggerimenti;
create trigger suggerimenti_notifica after insert on public.suggerimenti
  for each row execute function public.notifica_admin();

drop trigger if exists stalli_notifica on public.stalli;
create trigger stalli_notifica after insert on public.stalli
  for each row when (new.fonte = 'utente') execute function public.notifica_admin();

drop trigger if exists problemi_posti_notifica on public.problemi_posti;
create trigger problemi_posti_notifica after insert on public.problemi_posti
  for each row execute function public.notifica_admin();

commit;
