-- 31 · Nota di chi segnala un posto nuovo (5 dicembre 2026)
-- Da eseguire una volta nell'editor SQL di Supabase. Si può rieseguire senza danni.
-- Chi segnala può scrivere dove si trova il posto. Il testo resta privato (nota_utente, la vede solo l'admin):
-- l'admin lo legge e, se va bene, lo copia in "dove", il campo che compare a tutti nella scheda.
alter table public.stalli add column if not exists nota_utente text;
alter table public.stalli drop constraint if exists stalli_nota_utente_lunghezza;
alter table public.stalli add constraint stalli_nota_utente_lunghezza check (char_length(nota_utente) <= 300);

-- Chi segnala non può scrivere direttamente il campo pubblico "dove" (vale anche per chi chiama l'API a mano).
drop policy if exists stalli_propose on public.stalli;
create policy stalli_propose on public.stalli for insert
  with check (stato = 'proposto' and fonte = 'utente' and dove is null
              and lat between 35.2 and 47.2 and lon between 6.5 and 18.7);

-- La vista dell'admin espande s.* solo quando viene creata: va ricreata perché mostri anche la nuova colonna.
drop view if exists public.stalli_con_conferme;
create view public.stalli_con_conferme with (security_invoker = true) as
select s.*,
  (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'esiste') as conferme_esiste,
  (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'non_esiste') as conferme_non_esiste,
  (select max(c.created_at) from public.conferme c where c.stallo_id = s.id) as ultima_conferma
from public.stalli s;
revoke all on public.stalli_con_conferme from anon;
grant select on public.stalli_con_conferme to authenticated;
