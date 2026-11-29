/* SostAbile · lingue (italiano, inglese, tedesco). Si carica prima di app.js.
   Come funziona: l'app resta scritta in italiano. In inglese o tedesco questo file traduce i testi della pagina mentre compaiono
   (un MutationObserver sulla pagina: testi, aria-label, placeholder, title), con un dizionario frase per frase scritto a mano
   (non una traduzione automatica). Le frasi con parti variabili usano i segnaposto {a}, {b}…: la parte variabile si traduce a sua volta.
   Un testo con « · » si traduce pezzo per pezzo. Ciò che non è nel dizionario resta in italiano (nomi di vie, comuni, note dei posti).
   Lingua: quella scelta in «I tuoi posti» (dp.lingua), altrimenti quella del telefono (it → italiano, de → tedesco, altre → inglese).
   window.DP_I18N = { lingua, locale, T(testo) } — T serve per i testi fuori dalla pagina (notifiche, condivisione). */
(function () {
  'use strict';
  const LINGUE = ['it', 'en', 'de'];
  let scelta = null; try { scelta = JSON.parse(localStorage.getItem('dp.lingua')); } catch (e) { /* nessuna scelta */ }
  const daLink = (/[?&]lang=(it|en|de)\b/.exec(location.search) || [])[1]; // dalle pagine inglese e tedesca del sito: ?lang=en / ?lang=de
  if (daLink) { scelta = daLink; try { localStorage.setItem('dp.lingua', JSON.stringify(daLink)); } catch (e) { /* solo per questa visita */ } }
  const tel = String((navigator.languages && navigator.languages[0]) || navigator.language || 'it').slice(0, 2).toLowerCase();
  const lingua = LINGUE.includes(scelta) ? scelta : tel === 'it' ? 'it' : tel === 'de' ? 'de' : 'en';
  const locale = { it: 'it-IT', en: 'en-GB', de: 'de-DE' }[lingua];
  document.documentElement.lang = lingua;
  const API = { lingua, locale, scelta: LINGUE.includes(scelta) ? scelta : null, T: (s) => s };
  window.DP_I18N = API;
  if (lingua === 'it') return;

  const col = lingua === 'en' ? 1 : 2;
  const norma = (s) => String(s).replace(/\s+/g, ' ').trim();
  const esatte = new Map(), modelli = [];
  function aggiungi(righe) {
    for (const r of righe) {
      const it = norma(r[0]), tr = r[col]; if (tr == null) continue;
      if (/\{\w+\}/.test(it)) {
        const nomi = [], re = new RegExp('^' + it.split(/(\{\w+\})/).map((p) => { const m = /^\{(\w+)\}$/.exec(p); if (m) { nomi.push(m[1]); return '(.+?)'; } return p.replace(/[.*+?^$()|[\]\\]/g, '\\$&'); }).join('') + '$');
        modelli.push({ re, nomi, tr });
      } else esatte.set(it, tr);
    }
  }
  function traduci(s, prof) {
    if (!s || prof > 4) return null;
    if (esatte.has(s)) return esatte.get(s);
    for (const m of modelli) { const x = m.re.exec(s); if (x) { let o = m.tr; m.nomi.forEach((k, i) => { const v = x[i + 1]; o = o.split('{' + k + '}').join(traduci(v, prof + 1) || v); }); return o; } }
    if (s.includes(' · ')) { const p = s.split(' · '), t = p.map((x) => traduci(x, prof + 1) || x); if (t.some((x, i) => x !== p[i])) return t.join(' · '); }
    return null;
  }
  API.T = (s) => { const n = norma(s); const t = traduci(n, 0); return t == null ? s : t; };

  const SALTA = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'svg', 'SVG']);
  const ATTR = ['aria-label', 'placeholder', 'title', 'alt'];
  function testo(n) {
    const d = n.data; if (!d || !/[A-Za-zÀ-ú]/.test(d)) return;
    const m = /^(\s*)([\s\S]*?)(\s*)$/.exec(d), t = traduci(norma(m[2]), 0);
    if (t != null && t !== m[2]) n.data = m[1] + t + m[3];
  }
  function attributi(el) {
    for (const a of ATTR) { const v = el.getAttribute && el.getAttribute(a); if (v && /[A-Za-zÀ-ú]/.test(v)) { const t = traduci(norma(v), 0); if (t != null && t !== v) el.setAttribute(a, t); } }
  }
  function giro(r) {
    if (!r) return;
    if (r.nodeType === 3) { if (!r.parentNode || !SALTA.has(r.parentNode.nodeName)) testo(r); return; }
    if (r.nodeType !== 1 || SALTA.has(r.nodeName) || (r.closest && r.closest('[translate="no"]:not(html),.maplibregl-canvas-container'))) return;
    attributi(r);
    const w = document.createTreeWalker(r, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, { acceptNode: (n) => n.nodeType === 1 ? (SALTA.has(n.nodeName) || n.getAttribute('translate') === 'no' ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) : NodeFilter.FILTER_ACCEPT });
    let n; while ((n = w.nextNode())) { if (n.nodeType === 3) testo(n); else attributi(n); }
  }

  aggiungi(window.DP_DIZIONARIO || []);
  giro(document.body);
  new MutationObserver((mm) => {
    for (const m of mm) {
      if (m.type === 'childList') m.addedNodes.forEach(giro);
      else if (m.type === 'characterData') { if (!m.target.parentNode || !SALTA.has(m.target.parentNode.nodeName)) testo(m.target); }
      else if (m.type === 'attributes') attributi(m.target);
    }
  }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTR });
})();
