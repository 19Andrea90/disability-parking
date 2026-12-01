// Email immediata all'admin quando arriva un suggerimento, un posto segnalato da un utente o un problema su un posto.
// La chiamano i trigger del database (supabase/29_notifiche_immediate.sql) con { tabella, id } appena la riga è salvata.
// La funzione rilegge la riga con la chiave di servizio (non si fida del contenuto della chiamata), manda l'email solo se la
// riga è recente e solo una volta (tabella notifiche_inviate). Lo script tools/notifiche.py su GitHub resta di riserva:
// salta quello che risulta già inviato e manda il resto, più il riepilogo degli errori dell'app.
// Segreti: RESEND_KEY (lo inserisce Andrea in Supabase), SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY (li mette Supabase).
// Facoltativi: NOTIFICHE_A (destinatario), NOTIFICHE_DA (mittente).
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.45.4';

const ADMIN = 'https://sostabile.it/admin/';
const MAX_ETA_MS = 30 * 60 * 1000; // righe più vecchie di 30 minuti: se ne occupa la riserva su GitHub
const CAT: Record<string, string> = { manca: 'Manca una funzione', errore: 'Qualcosa non va', idea: 'Idea', altro: 'Altro' };
const PROB: Record<string, string> = { non_esiste: 'Il posto non c\'è più', spostato: 'È in un altro punto', targa: 'Riservato a una sola targa', dati_errati: 'Indirizzo o posti sbagliati', altro: 'Altro' };
const e = (s: unknown) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
const risp = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method !== 'POST') return risp({ errore: 'metodo non consentito' }, 405);
  let c: { tabella?: unknown; id?: unknown };
  try { c = await req.json(); } catch { return risp({ errore: 'richiesta non valida' }, 400); }
  const tabella = String(c.tabella ?? ''), id = String(c.id ?? '').slice(0, 64);
  if (!['suggerimenti', 'stalli', 'problemi_posti'].includes(tabella) || !id) return risp({ errore: 'richiesta non valida' }, 400);

  const url = Deno.env.get('SUPABASE_URL'), chiave = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY'), resend = Deno.env.get('RESEND_KEY');
  if (!url || !chiave || !resend) { console.error('notifica: configurazione mancante'); return risp({ errore: 'servizio non configurato' }, 503); }
  const sb = createClient(url, chiave, { auth: { persistSession: false } });

  let oggetto = '', corpo = '', quando = '';
  if (tabella === 'suggerimenti') {
    const { data: x } = await sb.from('suggerimenti').select('creato,categoria,testo,email,piattaforma').eq('id', id).maybeSingle();
    if (!x) return risp({ ok: false, motivo: 'non trovato' });
    quando = x.creato; oggetto = 'nuovo suggerimento';
    corpo = `<h3>Suggerimento</h3><p><b>${e(CAT[x.categoria] ?? x.categoria)}</b> · ${e(x.piattaforma)}${x.email ? ' · ' + e(x.email) : ''}<br>${e(x.testo).replace(/\n/g, '<br>')}</p>`;
  } else if (tabella === 'stalli') {
    const { data: x } = await sb.from('stalli').select('created_at,comune,indirizzo,tipo,foto_url,fonte').eq('id', id).maybeSingle();
    if (!x || x.fonte !== 'utente') return risp({ ok: false, motivo: 'non pertinente' });
    quando = x.created_at; oggetto = 'nuovo posto segnalato';
    corpo = `<h3>Posto segnalato da un utente</h3><p>${e(x.indirizzo || 'posto')} · ${e(x.comune)} · ${e(x.tipo)}${x.foto_url ? ' · con foto' : ''}</p>`;
  } else {
    const { data: x } = await sb.from('problemi_posti').select('creato,tipo,note,stallo_id').eq('id', id).maybeSingle();
    if (!x) return risp({ ok: false, motivo: 'non trovato' });
    const { data: s } = await sb.from('stalli').select('indirizzo,comune').eq('id', x.stallo_id).maybeSingle();
    quando = x.creato; oggetto = 'problema segnalato su un posto';
    corpo = `<h3>Problema segnalato su un posto</h3><p><b>${e(PROB[x.tipo] ?? x.tipo)}</b> · ${e(s?.indirizzo || 'posto')} · ${e(s?.comune)}${x.note ? '<br>' + e(x.note).replace(/\n/g, '<br>') : ''}</p>`;
  }
  if (!quando || Date.now() - new Date(quando).getTime() > MAX_ETA_MS) return risp({ ok: false, motivo: 'troppo vecchia' });

  // Una sola email per riga: se la riga è già registrata, non si rimanda.
  const { error: dup } = await sb.from('notifiche_inviate').insert({ tabella, riga: id });
  if (dup) return risp({ ok: false, motivo: 'già inviata' });

  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST', headers: { Authorization: `Bearer ${resend}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      from: Deno.env.get('NOTIFICHE_DA') || 'SostAbile <notifiche@sostabile.it>',
      to: [Deno.env.get('NOTIFICHE_A') || 'info.disabilityparking@gmail.com'],
      subject: 'SostAbile: ' + oggetto,
      html: `<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.45">${corpo}<p><a href="${ADMIN}">Apri il pannello admin</a></p></div>`,
    }),
  });
  if (!r.ok) {
    console.error('notifica: Resend', r.status);
    await sb.from('notifiche_inviate').delete().eq('tabella', tabella).eq('riga', id); // così la riserva su GitHub ci riprova
    return risp({ errore: 'invio non riuscito' }, 502);
  }
  return risp({ ok: true });
});
