// Rilascia il «passo» anti-bot (vedi docs/anti-bot.md e supabase/24_passo_anti_bot.sql).
// POST { origine: 'web', prova: '<token Turnstile>' } -> verifica il token con Cloudflare e, se valido, risponde con
// { passo, scade } (passo casuale di 32 byte, valido 30 minuti, salvato nella tabella passi).
// POST { origine: 'android', prova: '<token Play Integrity>', hash: '<requestHash usato dall'app>' } -> fa decifrare il token a Google
// (decodeIntegrityToken, con l'account di servizio del segreto PLAY_INTEGRITY_SA) e rilascia il passo solo se l'app è quella
// installata da Google Play (PLAY_RECOGNIZED), il pacchetto è il nostro, il telefono ha un verdetto e la richiesta è recente.
// Segreti nell'ambiente: TURNSTILE_SECRET, PLAY_INTEGRITY_SA (JSON dell'account di servizio), SUPABASE_URL,
// SUPABASE_SERVICE_ROLE_KEY (gli ultimi due li mette Supabase). Mai nei log: né token né segreti.
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.45.4';

const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type' };
const JSON_H = { ...CORS, 'Content-Type': 'application/json' };
const MAX_CORPO = 16384;           // byte: un token Turnstile è lungo poche centinaia di caratteri, uno di Play Integrity qualche migliaio
const MAX_INTEGRITA = 12000;
const PACCHETTO = 'it.disabilityparking.app';
const MAX_PROVA = 2048;            // limite di Cloudflare per il token
const DURATA_MS = 30 * 60 * 1000;  // validità del passo
const risp = (o: unknown, status = 200) => new Response(JSON.stringify(o), { status, headers: JSON_H });

function nuovoPasso(): string {    // 32 byte casuali in base64url, senza riempimento
  const b = crypto.getRandomValues(new Uint8Array(32));
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

const b64u = (b: Uint8Array | string) => btoa(typeof b === 'string' ? b : String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
let gTok: { t: string; scade: number } | null = null;   // token di accesso Google, riusato finché vale
async function tokenGoogle(saJson: string): Promise<string> {
  if (gTok && gTok.scade - Date.now() > 60000) return gTok.t;
  const sa = JSON.parse(saJson), ora = Math.floor(Date.now() / 1000);
  const testa = b64u(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const corpo = b64u(JSON.stringify({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/playintegrity', aud: 'https://oauth2.googleapis.com/token', iat: ora, exp: ora + 3600 }));
  const pem = String(sa.private_key).replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const der = Uint8Array.from(atob(pem), (ch) => ch.charCodeAt(0));
  const k = await crypto.subtle.importKey('pkcs8', der, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const firma = new Uint8Array(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', k, new TextEncoder().encode(`${testa}.${corpo}`)));
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: `${testa}.${corpo}.${b64u(firma)}` }) });
  if (!r.ok) throw new Error('google-token');
  const j = await r.json(); gTok = { t: j.access_token, scade: Date.now() + (Number(j.expires_in) || 3000) * 1000 }; return gTok.t;
}
// true se il token Play Integrity dice: app nostra installata da Play, telefono con un verdetto, richiesta di adesso con il nostro hash
async function integritaValida(saJson: string, prova: string, hash: string): Promise<'ok' | 'no' | 'errore'> {
  const at = await tokenGoogle(saJson);
  const r = await fetch(`https://playintegrity.googleapis.com/v1/${PACCHETTO}:decodeIntegrityToken`, { method: 'POST', headers: { Authorization: `Bearer ${at}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ integrity_token: prova }) });
  if (r.status === 400) return 'no';
  if (!r.ok) { console.error('passo: decodifica integrità', r.status); return 'errore'; }
  const p = (await r.json()).tokenPayloadExternal ?? {};
  const rd = p.requestDetails ?? {}, eta = Date.now() - Number(rd.timestampMillis ?? 0);
  if (rd.requestPackageName !== PACCHETTO || rd.requestHash !== hash || !(eta > -60000 && eta < 300000)) return 'no';
  if (p.appIntegrity?.appRecognitionVerdict !== 'PLAY_RECOGNIZED' || p.appIntegrity?.packageName !== PACCHETTO) return 'no';
  const dv = p.deviceIntegrity?.deviceRecognitionVerdict;
  if (!Array.isArray(dv) || !dv.length) return 'no';
  return 'ok';
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  if (req.method !== 'POST') return risp({ errore: 'metodo non consentito' }, 405);
  const dichiarata = Number(req.headers.get('content-length') ?? 0);
  if (dichiarata > MAX_CORPO) return risp({ errore: 'richiesta troppo grande' }, 413);
  let testo: string;
  try { testo = await req.text(); } catch { return risp({ errore: 'richiesta non valida' }, 400); }
  if (new TextEncoder().encode(testo).length > MAX_CORPO) return risp({ errore: 'richiesta troppo grande' }, 413);
  let c: { origine?: unknown; prova?: unknown; hash?: unknown };
  try { c = JSON.parse(testo); } catch { return risp({ errore: 'JSON non valido' }, 400); }
  const android = c.origine === 'android';
  if (!android && c.origine !== 'web') return risp({ errore: 'origine non valida' }, 400);
  if (typeof c.prova !== 'string' || c.prova.length < 1 || c.prova.length > (android ? MAX_INTEGRITA : MAX_PROVA)) return risp({ errore: 'prova mancante o non valida' }, 400);
  if (android && (typeof c.hash !== 'string' || !/^[A-Za-z0-9_-]{32,64}$/.test(c.hash))) return risp({ errore: 'hash mancante o non valido' }, 400);

  const segreto = Deno.env.get(android ? 'PLAY_INTEGRITY_SA' : 'TURNSTILE_SECRET'), url = Deno.env.get('SUPABASE_URL'), chiave = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
  if (!segreto || !url || !chiave) { console.error('passo: configurazione mancante'); return risp({ errore: 'servizio non configurato' }, 503); }
  const ip = req.headers.get('cf-connecting-ip') ?? req.headers.get('x-forwarded-for')?.split(',')[0]?.trim() ?? null;

  try {
    if (android) {
      const e = await integritaValida(segreto, c.prova, c.hash as string);
      if (e === 'errore') return risp({ errore: 'verifica non riuscita' }, 502);
      if (e !== 'ok') return risp({ errore: 'prova non valida' }, 403);
    } else {
      const f = new URLSearchParams({ secret: segreto, response: c.prova });
      if (ip) f.set('remoteip', ip);
      const v = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', { method: 'POST', body: f });
      if (!v.ok) return risp({ errore: 'verifica non riuscita' }, 502);
      const esito = await v.json();
      if (!esito.success) return risp({ errore: 'prova non valida' }, 403);
    }

    const passo = nuovoPasso(), scade = new Date(Date.now() + DURATA_MS).toISOString();
    const sb = createClient(url, chiave, { auth: { persistSession: false } });
    const { error } = await sb.from('passi').insert({ token: passo, scade, origine: android ? 'android' : 'web', ip: ip ? ip.slice(0, 64) : null });
    if (error) { console.error('passo: salvataggio non riuscito', error.code); return risp({ errore: 'errore interno' }, 500); }
    if (Math.random() < 0.02) await sb.from('passi').delete().lt('scade', new Date(Date.now() - 86400000).toISOString()); // pulizia: via i passi scaduti da più di un giorno
    return risp({ passo, scade });
  } catch (e) {
    console.error('passo: errore', (e as Error).name);
    return risp({ errore: 'errore interno' }, 502);
  }
});
