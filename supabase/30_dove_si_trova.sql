-- 30) "Dove si trova": una riga per chi cerca il posto (es. "Parcheggio del Municipio, accesso da Via Donatori di Sangue").
--     Viene mostrata nella scheda del posto al posto delle note tecniche d'importazione. Scritta dall'admin o dagli import.
--     Il tipo di ritorno di stalli_zona e stallo cambia (colonna in più): vanno eliminate e ricreate, poi i permessi di nuovo.
alter table public.stalli add column if not exists dove text;

drop function if exists public.stalli_zona(double precision, double precision, double precision, double precision);
drop function if exists public.stallo(uuid);

create or replace function public.stalli_zona(p_s double precision, p_w double precision, p_n double precision, p_e double precision)
returns table (id uuid, lat double precision, lon double precision, tipo text, posti integer, nome text, indirizzo text,
               comune text, note text, coperto boolean, stato text, fonte text,
               conferme_esiste bigint, conferme_non_esiste bigint, ultima_conferma timestamptz, dove text)
language plpgsql volatile security definer set search_path = public, pg_temp as $$
#variable_conflict use_column
begin
  if p_s is null or p_w is null or p_n is null or p_e is null
     or not (p_s between -90 and 90 and p_n between -90 and 90 and p_w between -180 and 180 and p_e between -180 and 180)
     or p_n < p_s or p_e < p_w or (p_n - p_s) > 0.05 or (p_e - p_w) > 0.075 then
    raise sqlstate 'PT400' using message = 'zona troppo ampia', detail = 'massimo 0,05 gradi di altezza e 0,075 di larghezza', hint = 'avvicina la mappa';
  end if;
  if not public._limite_dati() then return; end if;
  return query
    select s.id, s.lat, s.lon, s.tipo, s.posti, s.nome, s.indirizzo, s.comune, s.note, s.coperto, s.stato, s.fonte,
      (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'esiste'),
      (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'non_esiste'),
      (select max(c.created_at) from public.conferme c where c.stallo_id = s.id),
      s.dove
    from public.stalli s
    where s.stato in ('proposto', 'verificato', 'ufficiale') and s.tipo <> 'personalizzato'
      and s.lat >= p_s and s.lat <= p_n and s.lon >= p_w and s.lon <= p_e
    order by (s.lat - (p_s + p_n) / 2) ^ 2 + ((s.lon - (p_w + p_e) / 2) * 0.7) ^ 2
    limit 2500;
end $$;

create or replace function public.stallo(p_id uuid)
returns table (id uuid, lat double precision, lon double precision, tipo text, posti integer, nome text, indirizzo text,
               comune text, note text, coperto boolean, stato text, fonte text,
               conferme_esiste bigint, conferme_non_esiste bigint, ultima_conferma timestamptz, dove text)
language plpgsql volatile security definer set search_path = public, pg_temp as $$
#variable_conflict use_column
begin
  if p_id is null then raise sqlstate 'PT400' using message = 'id mancante'; end if;
  if not public._limite_dati() then return; end if;
  return query
    select s.id, s.lat, s.lon, s.tipo, s.posti, s.nome, s.indirizzo, s.comune, s.note, s.coperto, s.stato, s.fonte,
      (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'esiste'),
      (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'non_esiste'),
      (select max(c.created_at) from public.conferme c where c.stallo_id = s.id),
      s.dove
    from public.stalli s
    where s.id = p_id and s.stato in ('proposto', 'verificato', 'ufficiale') and s.tipo <> 'personalizzato';
end $$;

revoke all on function public.stalli_zona(double precision, double precision, double precision, double precision) from public;
revoke all on function public.stallo(uuid) from public;
grant execute on function public.stalli_zona(double precision, double precision, double precision, double precision) to anon, authenticated;
grant execute on function public.stallo(uuid) to anon, authenticated;

-- La vista dell'admin espande s.* solo quando viene creata: va ricreata perché mostri anche "dove".
drop view if exists public.stalli_con_conferme;
create view public.stalli_con_conferme with (security_invoker = true) as
select s.*,
  (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'esiste') as conferme_esiste,
  (select count(*) from public.conferme c where c.stallo_id = s.id and c.esito = 'non_esiste') as conferme_non_esiste,
  (select max(c.created_at) from public.conferme c where c.stallo_id = s.id) as ultima_conferma
from public.stalli s;
revoke all on public.stalli_con_conferme from anon;
grant select on public.stalli_con_conferme to authenticated;
