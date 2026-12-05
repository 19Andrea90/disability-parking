#!/usr/bin/env python3
"""Analisi degli accessi ai dati degli stalli (tabella accessi_dati, ultimi 30 giorni): cerca segni di scraping.

Sola lettura. Gli indirizzi IP non vengono mai stampati per intero: si mostrano i primi due numeri e un codice
(lo stesso IP ha sempre lo stesso codice, così si riconosce da un giorno all'altro).
Uso: SUPABASE_SERVICE_KEY=... python3 tools/accessi.py   (in GitHub Actions: workflow «Analisi accessi»)
"""
import hashlib, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sbleggero as L  # noqa: E402

key = os.environ['SUPABASE_SERVICE_KEY']
rows = L.get('/rest/v1/accessi_dati?select=ip,giorno,n_giorno,n_finestra,bloccati,con_passo,senza_passo', key, ordine='giorno.desc,n_giorno.desc')
cod = lambda s: hashlib.sha256(('dp:' + s).encode()).hexdigest()[:6]
def masc(ip):
    if ':' in ip: return 'v6 ' + ':'.join(ip.split(':')[:2]) + ':… #' + cod(ip)
    p = ip.split('.'); return (p[0] + '.' + p[1] + '.x.x' if len(p) == 4 else '?') + ' #' + cod(ip)
def rete(ip):
    if ':' in ip: return 'v6 ' + ':'.join(ip.split(':')[:3])
    p = ip.split('.'); return '.'.join(p[:3]) if len(p) == 4 else ip

print(f'Righe: {len(rows)} (una per indirizzo e giorno). Limiti (file 32): con verifica 300 in 10 minuti e 800 al giorno, senza verifica 200 e 500.\n')
g = defaultdict(list)
for r in rows: g[r['giorno']].append(r)
print('GIORNO      indirizzi  richieste  mediana  massimo  >500  >1500  bloccati(ind.)  blocchi  con_passo  senza_passo')
for d in sorted(g, reverse=True):
    v = g[d]; n = sorted(x['n_giorno'] for x in v)
    print(f"{d}  {len(v):9d}  {sum(n):9d}  {n[len(n)//2]:7d}  {n[-1]:7d}  {sum(1 for x in n if x > 500):4d}  {sum(1 for x in n if x > 1500):5d}  {sum(1 for x in v if x['bloccati']):14d}  {sum(x['bloccati'] for x in v):7d}  {sum(x.get('con_passo') or 0 for x in v):9d}  {sum(x.get('senza_passo') or 0 for x in v):11d}")

print('\nI 25 indirizzi-giorno con più richieste:')
for r in sorted(rows, key=lambda x: -x['n_giorno'])[:25]:
    print(f"  {r['giorno']}  {masc(r['ip']):24s} richieste {r['n_giorno']:5d}  blocchi {r['bloccati']:4d}  con passo {r.get('con_passo') or 0:5d}  senza {r.get('senza_passo') or 0:5d}")

tot = defaultdict(lambda: [0, 0, 0, 0])
for r in rows: t = tot[r['ip']]; t[0] += r['n_giorno']; t[1] += 1; t[2] += r['bloccati']; t[3] = max(t[3], r['n_giorno'])
print('\nI 20 indirizzi con più richieste in 30 giorni:')
for ip, t in sorted(tot.items(), key=lambda x: -x[1][0])[:20]:
    print(f"  {masc(ip):24s} totale {t[0]:6d}  giorni attivi {t[1]:2d}  massimo in un giorno {t[3]:5d}  blocchi {t[2]:4d}")

reti = defaultdict(lambda: [set(), 0, 0])
for r in rows: t = reti[rete(r['ip'])]; t[0].add(r['ip']); t[1] += r['n_giorno']; t[2] += r['bloccati']
print('\nReti (stessi primi 3 numeri) con almeno 4 indirizzi diversi o più di 3000 richieste:')
k = 0
for rt, t in sorted(reti.items(), key=lambda x: -x[1][1]):
    if len(t[0]) >= 4 or t[1] > 3000:
        p = rt.split('.'); nome = (p[0] + '.' + p[1] + '.x #' + cod(rt)) if len(p) == 3 else rt.rsplit(':', 1)[0] + ':… #' + cod(rt)
        print(f"  {nome:24s} indirizzi {len(t[0]):3d}  richieste {t[1]:6d}  blocchi {t[2]:4d}"); k += 1
        if k >= 20: break
if not k: print('  nessuna')
ips = len(tot); print(f"\nIn 30 giorni: {ips} indirizzi diversi, {sum(t[0] for t in tot.values())} richieste, {sum(1 for t in tot.values() if t[2])} indirizzi bloccati almeno una volta, {sum(1 for t in tot.values() if t[3] > 1500)} sopra 1500 in un giorno.")
