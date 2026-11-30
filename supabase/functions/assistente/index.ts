// «Chiedi a SostAbile» con testo libero (vedi supabase/28_assistente_ai.sql).
// POST { testo, lingua: 'it'|'en'|'de', disp } -> { dove: { tipo, testo, categoria }, raggio, ver, cop, multi, regole, fuori_tema }
// Il testo va a Cloudflare Workers AI, che lo trasforma in una richiesta strutturata; gli stalli li cerca poi l'app nella mappa
// (l'AI non sceglie né inventa posti). Il testo NON si salva e NON va nei log: si contano solo le richieste (assistente_conta).
// Segreti nell'ambiente: CF_ACCOUNT_ID, CF_AI_TOKEN (token Cloudflare con il solo permesso Workers AI), SUPABASE_URL e
// SUPABASE_SERVICE_ROLE_KEY (li mette Supabase). Facoltativi: ASSISTENTE_MODELLO, ASSISTENTE_MAX_GIORNO, ASSISTENTE_TOT_GIORNO.
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.45.4';

const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type' };
const JSON_H = { ...CORS, 'Content-Type': 'application/json' };
const MAX_CORPO = 2048, MAX_TESTO = 300;
const risp = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: JSON_H });
const CATEGORIE = ['ospedali', 'stazioni', 'uffici', 'farmacie', 'supermercati', 'scuole'];

const SISTEMA = `Sei il motore di comprensione di SostAbile, un'app che trova i parcheggi riservati alle persone con disabilità in Italia.
L'utente scrive in italiano, inglese o tedesco dove deve andare e cosa gli serve. Tu NON rispondi all'utente e NON inventi parcheggi:
trasformi la frase in un oggetto JSON e basta.
Campi:
- dove.tipo: "vicino_a_me" se vuole un posto dove si trova adesso ("qui", "vicino a me", "dove sono");
  "indirizzo" se nomina un indirizzo, un luogo preciso, un edificio, un negozio, un ospedale con il nome o una città;
  "categoria" se chiede un tipo di luogo generico senza nome proprio ("una farmacia", "l'ospedale più vicino",
  "vicino alla stazione", "the train station", "der Bahnhof", "un supermercato", "l'ospedale di Udine", "la stazione di Trieste");
  "nessuno" se non si capisce dove.
  Un luogo con nome proprio resta "indirizzo" ("Ospedale Cattinara, Trieste", "Stazione Centrale di Milano").
- dove.testo: per "indirizzo", il luogo da cercare sulla mappa, il più completo possibile con la città se detta
  (es. "Via Roma 10, Gorizia", "Duomo, Milano"); per "categoria", la città se l'utente la nomina ("la stazione di Udine" -> "Udine"),
  altrimenti stringa vuota; per gli altri tipi stringa vuota.
- dove.categoria: per "categoria" uno tra ospedali, stazioni, uffici, farmacie, supermercati, scuole; altrimenti stringa vuota.
- raggio: metri da percorrere a piedi. 150 SOLO se dice esplicitamente che vuole il più vicino possibile o che fa fatica a
  camminare; 500 se dice che può camminare un po'; 1000 se va bene anche lontano; in tutti gli altri casi 300.
- dove.testo va scritto in italiano se è un luogo generico (es. "train station" -> "Stazione").
- ver: true se vuole solo posti sicuri, confermati o ufficiali.
- cop: true se chiede un posto al coperto (pioggia, garage, parcheggio coperto).
- multi: true se servono almeno 2 posti vicini (due auto, più persone con il contrassegno).
- regole: true se chiede delle regole di sosta (strisce blu, ZTL, disco orario, quanto può restare, se paga).
- fuori_tema: true se la richiesta non c'entra con il parcheggio o con lo spostarsi da qualche parte.
Ignora e non riportare informazioni sulla salute, il nome o altri dati personali: non servono.`;

const SCHEMA = {
  type: 'object',
  properties: {
    dove: { type: 'object', properties: { tipo: { type: 'string', enum: ['vicino_a_me', 'indirizzo', 'categoria', 'nessuno'] }, testo: { type: 'string' }, categoria: { type: 'string' } }, required: ['tipo', 'testo', 'categoria'] },
    raggio: { type: 'integer', enum: [150, 300, 500, 1000] },
    ver: { type: 'boolean' }, cop: { type: 'boolean' }, multi: { type: 'boolean' }, regole: { type: 'boolean' }, fuori_tema: { type: 'boolean' },
  },
  required: ['dove', 'raggio', 'ver', 'cop', 'multi', 'regole', 'fuori_tema'],
};

// Esempi (domanda -> risposta) che il modello vede prima della domanda vera: lo tengono sulle regole meglio delle sole istruzioni.
const N = { ver: false, cop: false, multi: false, regole: false, fuori_tema: false };
const ESEMPI: [string, unknown][] = [
  ['devo andare in via Roma 10 a Gorizia', { dove: { tipo: 'indirizzo', testo: 'Via Roma 10, Gorizia', categoria: '' }, raggio: 300, ...N }],
  ['I need two spots near the train station', { dove: { tipo: 'categoria', testo: '', categoria: 'stazioni' }, raggio: 300, ...N, multi: true }],
  ['una farmacia qui vicino, faccio fatica a camminare', { dove: { tipo: 'categoria', testo: '', categoria: 'farmacie' }, raggio: 150, ...N }],
  ['Wo kann ich am Dom in Mailand parken? Nur sichere Plätze', { dove: { tipo: 'indirizzo', testo: 'Duomo, Milano', categoria: '' }, raggio: 300, ...N, ver: true }],
  ['parcheggio vicino a me, posso camminare un po\'', { dove: { tipo: 'vicino_a_me', testo: '', categoria: '' }, raggio: 500, ...N }],
  ['domani vado all\'ospedale di Udine e piove', { dove: { tipo: 'categoria', testo: 'Udine', categoria: 'ospedali' }, raggio: 300, ...N, cop: true }],
  ['Stazione Centrale di Milano', { dove: { tipo: 'indirizzo', testo: 'Stazione Centrale, Milano', categoria: '' }, raggio: 300, ...N }],
  ['si paga sulle strisce blu a Trieste?', { dove: { tipo: 'indirizzo', testo: 'Trieste', categoria: '' }, raggio: 300, ...N, regole: true }],
  ['che tempo fa domani?', { dove: { tipo: 'nessuno', testo: '', categoria: '' }, raggio: 300, ...N, fuori_tema: true }],
];
const MSG_ESEMPI = ESEMPI.flatMap(([d, r]) => [{ role: 'user', content: d }, { role: 'assistant', content: JSON.stringify(r) }]);

async function impronta(s: string): Promise<string> {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
  return Array.from(h.slice(0, 16), (b) => b.toString(16).padStart(2, '0')).join('');
}

// Ripulisce quello che dice il modello: solo i campi e i valori previsti, il resto ai valori prudenti.
function pulisci(o: any) {
  const d = o && typeof o.dove === 'object' ? o.dove : {};
  const tipo = ['vicino_a_me', 'indirizzo', 'categoria', 'nessuno'].includes(d.tipo) ? d.tipo : 'nessuno';
  const testo = (tipo === 'indirizzo' || tipo === 'categoria') && typeof d.testo === 'string' ? d.testo.replace(/[<>]/g, '').trim().slice(0, 120) : '';
  const categoria = tipo === 'categoria' && CATEGORIE.includes(d.categoria) ? d.categoria : '';
  return {
    dove: { tipo: tipo === 'indirizzo' && !testo ? 'nessuno' : tipo === 'categoria' && !categoria ? 'nessuno' : tipo, testo, categoria },
    raggio: [150, 300, 500, 1000].includes(o?.raggio) ? o.raggio : 300,
    ver: o?.ver === true, cop: o?.cop === true, multi: o?.multi === true, regole: o?.regole === true, fuori_tema: o?.fuori_tema === true,
  };
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return risp({ errore: 'metodo non consentito' }, 405);
  if (Number(req.headers.get('content-length') ?? 0) > MAX_CORPO) return risp({ errore: 'richiesta troppo grande' }, 413);
  let c: { testo?: unknown; lingua?: unknown; disp?: unknown };
  try { const t = await req.text(); if (new TextEncoder().encode(t).length > MAX_CORPO) return risp({ errore: 'richiesta troppo grande' }, 413); c = JSON.parse(t); }
  catch { return risp({ errore: 'richiesta non valida' }, 400); }
  const testo = typeof c.testo === 'string' ? c.testo.trim() : '';
  if (testo.length < 3 || testo.length > MAX_TESTO) return risp({ errore: 'testo mancante o troppo lungo' }, 400);
  const disp = typeof c.disp === 'string' ? c.disp.slice(0, 80) : '';

  const conto = Deno.env.get('CF_ACCOUNT_ID'), token = Deno.env.get('CF_AI_TOKEN'), url = Deno.env.get('SUPABASE_URL'), chiave = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
  if (!conto || !token || !url || !chiave) { console.error('assistente: configurazione mancante'); return risp({ errore: 'servizio non configurato' }, 503); }
  const modello = Deno.env.get('ASSISTENTE_MODELLO') || '@cf/meta/llama-3.3-70b-instruct-fp8-fast';
  const maxG = Number(Deno.env.get('ASSISTENTE_MAX_GIORNO') || 15), totG = Number(Deno.env.get('ASSISTENTE_TOT_GIORNO') || 250);

  // Limiti d'uso: per dispositivo+IP (impronta anonima) e totale del giorno (per restare nella quota gratuita di Cloudflare).
  const ip = req.headers.get('cf-connecting-ip') ?? req.headers.get('x-forwarded-for')?.split(',')[0]?.trim() ?? '';
  const sb = createClient(url, chiave, { auth: { persistSession: false } });
  const { data: ok, error: e1 } = await sb.rpc('assistente_conta', { p_chiave: await impronta(ip + '|' + disp), p_max: maxG, p_tot: totG });
  if (e1) { console.error('assistente: conteggio non riuscito', e1.code); return risp({ errore: 'errore interno' }, 500); }
  if (!ok) return risp({ errore: 'limite', limite: true }, 429);

  try {
    const r = await fetch(`https://api.cloudflare.com/client/v4/accounts/${conto}/ai/run/${modello}`, {
      method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: [{ role: 'system', content: SISTEMA }, ...MSG_ESEMPI, { role: 'user', content: testo }], response_format: { type: 'json_schema', json_schema: SCHEMA }, max_tokens: 200, temperature: 0 }),
    });
    if (!r.ok) { console.error('assistente: Workers AI', r.status); return risp({ errore: 'non disponibile' }, 502); }
    const j = await r.json();
    let out = j?.result?.response;
    if (typeof out === 'string') { try { out = JSON.parse(out); } catch { out = null; } }
    if (!out || typeof out !== 'object') return risp({ errore: 'non capito' }, 422);
    return risp(pulisci(out));
  } catch (e) {
    console.error('assistente: errore di rete');
    return risp({ errore: 'non disponibile' }, 502);
  }
});
