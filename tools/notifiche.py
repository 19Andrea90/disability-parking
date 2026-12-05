#!/usr/bin/env python3
"""Email all'admin quando arrivano suggerimenti, segnalazioni di posti o errori dell'app.

Le email immediate le manda la funzione Supabase "notifica" (supabase/29_notifiche_immediate.sql); questo script è la riserva:
gira su GitHub Actions (.github/workflows/notifiche.yml, ogni 15 minuti in teoria, in pratica quando GitHub lo fa partire),
salta quello che risulta già inviato (tabella notifiche_inviate) e manda il resto più il riepilogo degli errori dell'app. Ricorda fin dove ha già guardato in
Supabase Storage (modelli/scan/notifiche.json), così non manda mai due volte la stessa cosa.

Variabili: SUPABASE_SERVICE_KEY, RESEND_KEY, NOTIFICHE_A (destinatario), NOTIFICHE_DA (mittente, facoltativo).
Con --prova manda comunque un'email di prova.
"""
import hashlib, datetime as dt, html, json, os, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sbleggero as L  # contatore dei byte + gzip (gira ogni 15 minuti: le letture sono solo righe nuove, con colonne scelte)

SB = 'https://wwereqrojlwktgwlrsib.supabase.co'
# Da cambiare in https://sostabile.it/admin/ quando il dominio è attivo (vedi docs/passaggio-dominio.md)
ADMIN = 'https://sostabile.it/admin/'
STATO = '/storage/v1/object/modelli/scan/notifiche.json'
KEY = os.environ['SUPABASE_SERVICE_KEY']
H = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY}


def sb(path, method='GET', body=None, headers=None):
    h = dict(headers or {}); ct = h.pop('Content-Type', 'application/json')
    d = L.richiedi(method, path, KEY, body, ct, h)[0]
    return json.loads(d) if d else None


def leggi_stato():
    try: return sb(STATO.replace('/object/', '/object/authenticated/'))
    except Exception: return {}


PROB = {'non_esiste': "Il posto non c'è più", 'spostato': 'È in un altro punto', 'targa': 'Riservato a una sola targa',
        'dati_errati': 'Indirizzo o posti sbagliati', 'altro': 'Altro'}


def inviate(*liste):
    """Coppie (tabella, id) già notificate dalla funzione Supabase. Se la tabella non c'è ancora: nessuna."""
    ids = sorted({str(x['id']) for l in liste for x in l})
    if not ids: return set()
    try:
        r = sb('/rest/v1/notifiche_inviate?select=tabella,riga&riga=in.(' + ','.join(urllib.parse.quote(i, safe='') for i in ids) + ')')
        return {(x['tabella'], x['riga']) for x in r}
    except Exception: return set()


def segna(coppie):
    if not coppie: return
    try: sb('/rest/v1/notifiche_inviate', 'POST', [{'tabella': t, 'riga': str(i)} for t, i in coppie], {'Prefer': 'resolution=ignore-duplicates,return=minimal'})
    except Exception as x: print('notifiche_inviate non aggiornata:', x)


def accessi_anomali():
    """Indirizzi che oggi o ieri hanno fatto molte richieste di dati, sono stati bloccati o hanno insistito dal web senza verifica.
    L'indirizzo non si scrive mai per intero: primi due numeri e un codice (lo stesso di tools/accessi.py). Un avviso per livello e per giorno."""
    try:
        ieri = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).date().isoformat()
        try: righe = sb(f'/rest/v1/accessi_dati?select=ip,giorno,n_giorno,bloccati,web_negati&giorno=gte.{ieri}&or=(n_giorno.gt.400,bloccati.gt.0,web_negati.gt.50)')
        except Exception: righe = [dict(x, web_negati=0) for x in sb(f'/rest/v1/accessi_dati?select=ip,giorno,n_giorno,bloccati&giorno=gte.{ieri}&or=(n_giorno.gt.400,bloccati.gt.0)')]  # prima del file 32
        out = []
        for x in righe:
            ip = x['ip']; cod = hashlib.sha256(('dp:' + ip).encode()).hexdigest()[:6]; p = ip.split('.')
            x['chi'] = ('IPv6' if ':' in ip else (p[0] + '.' + p[1] + '.x.x' if len(p) == 4 else '?')) + ' #' + cod
            x['riga'] = f"{cod}:{x['giorno']}:{'blocco' if x['bloccati'] or (x.get('web_negati') or 0) > 50 else 'soglia'}"
            x['web_negati'] = x.get('web_negati') or 0; out.append(x)
        if not out: return []
        gia = sb('/rest/v1/notifiche_inviate?select=riga&tabella=eq.accessi_dati&riga=in.(' + ','.join(urllib.parse.quote('"' + x['riga'] + '"', safe='') for x in out) + ')')
        gia = {g['riga'] for g in gia}
        return [x for x in out if x['riga'] not in gia]
    except Exception as x:
        print('controllo accessi non riuscito:', type(x).__name__); return []


def main():
    prova = '--prova' in sys.argv
    adesso = dt.datetime.now(dt.timezone.utc)
    st = leggi_stato(); da = st.get('ultimo') or (adesso - dt.timedelta(hours=1)).isoformat()
    fino = (adesso - dt.timedelta(minutes=5)).isoformat()  # le righe degli ultimi 5 minuti le lascia alla funzione Supabase
    q = urllib.parse.quote(da) + '&creato=lt.' + urllib.parse.quote(fino)
    sugg = sb(f'/rest/v1/suggerimenti?select=id,creato,categoria,testo,email,piattaforma&creato=gt.{q}&order=creato')
    segn = sb(f'/rest/v1/stalli?select=id,created_at,comune,indirizzo,tipo,foto_url&fonte=eq.utente&created_at=gt.{urllib.parse.quote(da)}&created_at=lt.{urllib.parse.quote(fino)}&order=created_at')
    try: prob = sb(f'/rest/v1/problemi_posti?select=id,creato,tipo,note,stalli(indirizzo,comune)&creato=gt.{q}&order=creato')
    except Exception: prob = []
    tempi = [x['creato'] for x in sugg] + [x['created_at'] for x in segn] + [x['creato'] for x in prob]
    gia = inviate(sugg, segn, prob)
    sugg = [x for x in sugg if ('suggerimenti', str(x['id'])) not in gia]
    segn = [x for x in segn if ('stalli', str(x['id'])) not in gia]
    prob = [x for x in prob if ('problemi_posti', str(x['id'])) not in gia]
    err = sb(f'/rest/v1/eventi?select=creato,dettaglio,piattaforma,versione&tipo=eq.errore&creato=gt.{q}&order=creato')
    tempi += [x['creato'] for x in err]
    acc = accessi_anomali()
    print(f'Dal {da}, ancora da inviare: {len(sugg)} suggerimenti, {len(segn)} segnalazioni, {len(prob)} problemi, {len(err)} errori, {len(acc)} accessi anomali')
    if not (sugg or segn or prob or err or acc or prova):
        sb(STATO, 'POST', {'ultimo': fino}, {'Content-Type': 'application/json', 'x-upsert': 'true'}); return

    e = html.escape; CAT = {'manca': 'Manca una funzione', 'errore': 'Qualcosa non va', 'idea': 'Idea', 'altro': 'Altro'}
    parti, oggetto = [], []
    if sugg:
        oggetto.append(f'{len(sugg)} suggeriment{"o" if len(sugg) == 1 else "i"}')
        parti.append('<h3>Suggerimenti</h3>' + ''.join(f'<p><b>{e(CAT.get(x["categoria"], x["categoria"]))}</b> · {e(x.get("piattaforma") or "")}'
                     f'{" · " + e(x["email"]) if x.get("email") else ""}<br>{e(x["testo"]).replace(chr(10), "<br>")}</p>' for x in sugg))
    if segn:
        oggetto.append(f'{len(segn)} segnalazion{"e" if len(segn) == 1 else "i"}')
        parti.append('<h3>Posti segnalati dagli utenti</h3><ul>' + ''.join(f'<li>{e(x.get("indirizzo") or "posto")} · {e(x.get("comune") or "")} · {e(x.get("tipo") or "")}'
                     f'{" · con foto" if x.get("foto_url") else ""}</li>' for x in segn) + '</ul>')
    if prob:
        oggetto.append(f'{len(prob)} problem{"a" if len(prob) == 1 else "i"} sui posti')
        parti.append('<h3>Problemi segnalati sui posti</h3><ul>' + ''.join(f'<li><b>{e(PROB.get(x["tipo"], x["tipo"]))}</b> · {e((x.get("stalli") or {}).get("indirizzo") or "posto")} · {e((x.get("stalli") or {}).get("comune") or "")}'
                     f'{"<br>" + e(x["note"]) if x.get("note") else ""}</li>' for x in prob) + '</ul>')
    if err:
        gruppi = {}
        for x in err: gruppi.setdefault(x.get('dettaglio') or '?', []).append(x)
        oggetto.append(f'{len(err)} error{"e" if len(err) == 1 else "i"} dell\'app')
        parti.append('<h3>Errori dell\'app</h3><ul>' + ''.join(f'<li><code>{e(m)}</code> · {len(v)} volt{"a" if len(v) == 1 else "e"} · {e(", ".join(sorted({(y.get("piattaforma") or "?") + " " + (y.get("versione") or "") for y in v})))}</li>'
                     for m, v in sorted(gruppi.items(), key=lambda kv: -len(kv[1]))[:15]) + '</ul>')
    if acc:
        oggetto.insert(0, f'{len(acc)} access{"o anomalo" if len(acc) == 1 else "i anomali"} ai dati')
        parti.insert(0, '<h3>Accessi anomali ai dati degli stalli</h3><ul>' + ''.join(f'<li><b>{e(x["chi"])}</b> · {e(x["giorno"])} · {x["n_giorno"]} richieste'
                     f' · {x["bloccati"]} bloccate per troppe richieste · {x["web_negati"]} rifiutate dal web senza verifica</li>' for x in acc)
                     + '</ul><p>Per il dettaglio: workflow «Analisi accessi» su GitHub.</p>')
    if prova and not parti: parti.append('<p>Email di prova: le notifiche funzionano.</p>'); oggetto.append('prova notifiche')
    corpo = '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.45">' + ''.join(parti) + f'<p><a href="{ADMIN}">Apri il pannello admin</a></p></div>'
    msg = {'from': os.environ.get('NOTIFICHE_DA') or 'SostAbile <onboarding@resend.dev>', 'to': [os.environ['NOTIFICHE_A']],
           'subject': 'SostAbile: ' + ', '.join(oggetto), 'html': corpo}
    req = urllib.request.Request('https://api.resend.com/emails', method='POST', data=json.dumps(msg).encode(),
                                 headers={'Authorization': 'Bearer ' + os.environ['RESEND_KEY'], 'Content-Type': 'application/json', 'User-Agent': 'disability-parking-notifiche'})
    with urllib.request.urlopen(req, timeout=60) as r: print('Email inviata:', r.status, r.read()[:200])
    segna([('accessi_dati', x['riga']) for x in acc])
    segna([('suggerimenti', x['id']) for x in sugg] + [('stalli', x['id']) for x in segn] + [('problemi_posti', x['id']) for x in prob])
    sb(STATO, 'POST', {'ultimo': fino}, {'Content-Type': 'application/json', 'x-upsert': 'true'})


if __name__ == '__main__':
    main()
