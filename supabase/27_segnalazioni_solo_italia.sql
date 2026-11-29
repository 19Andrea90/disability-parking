-- 27 · Segnalazioni di posti nuovi solo in Italia (29 novembre 2026)
-- Da eseguire una volta nell'editor SQL di Supabase. Si può rieseguire senza danni.
-- Perché: chi prova l'app nel test chiuso di Google Play (tester da altri paesi) ha segnalato posti in Turchia e Pakistan.
-- La mappa copre solo l'Italia: il riquadro (con un po' di margine) include San Marino, Vaticano e le isole minori.
-- L'app fa già lo stesso controllo prima di inviare (app.js, IN_ITALIA); questa regola vale anche per chi chiama l'API a mano.
drop policy if exists stalli_propose on public.stalli;
create policy stalli_propose on public.stalli for insert
  with check (stato = 'proposto' and fonte = 'utente' and lat between 35.2 and 47.2 and lon between 6.5 and 18.7);
