"""Riposiziona sul numero civico gli stalli caricati con «posizione approssimata» (sulla via), usando la geocodifica TomTom.
Gira in GitHub Actions (.github/workflows/riposiziona.yml) con i segreti SUPABASE_SERVICE_KEY e TOMTOM_KEY (mai nei file).

  python3 tools/riposiziona_tomtom.py prova    -> scrive solo il resoconto data/geocodifica/riposizionamento.json
  python3 tools/riposiziona_tomtom.py applica  -> aggiorna anche gli stalli su Supabase

Si aggiorna uno stallo solo se: l'indirizzo ha un numero civico; TomTom trova quel civico ("Point Address" o
"Address Range") con lo stesso numero; il punto è nello stesso comune (o a meno di 1,5 km); il punto nuovo è a meno di 3 km dal vecchio.
"""
import json, math, os, re, sys, time, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import sbleggero as sb

modo = sys.argv[1] if len(sys.argv) > 1 else 'prova'
KEY = os.environ['SUPABASE_SERVICE_KEY']; TT = os.environ['TOMTOM_KEY']

def norm(s): return re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()).strip()
STOP = {'via', 'viale', 'piazza', 'piazzale', 'largo', 'corso', 'strada', 'vicolo', 'vico', 'contrada', 'localita', 'della', 'delle', 'dello', 'degli', 'del', 'dei', 'di', 'da', 'san', 'santa', 'santo', 'sant'}
def parole(s): return {w for w in norm(s).split() if len(w) >= 3 and w not in STOP}
def dist(a, b): return math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * math.cos(math.radians(a[0])))

righe = sb.get('stalli?note=ilike.*posizione%20approssimata*&stato=in.(proposto,verificato,ufficiale)', KEY,
               cols='id,lat,lon,indirizzo,comune,note,stato,osm_id', ordine='id')
print(len(righe), 'stalli con posizione approssimata')
res = []
for r in righe:
    ind = re.sub(r'\([^)]*\)', ' ', r['indirizzo'] or '')
    m = re.search(r'(?<![\w/])(\d{1,4})(?:\s*[/]?\s*[A-Za-z])?(?![\w])', ind)
    if not m or not r.get('comune') or re.search(r'\d+\s*,\s*\d', ind):  # più civici nello stesso punto: si lascia com'è
        continue
    civ = m.group(1)
    via = re.sub(r'\b(fronte|pressi|nei pressi del|di fronte al)\b', ' ', ind[:m.start()], flags=re.I).strip(' ,')
    if not via:
        continue
    q = f"{via} {civ}, {r['comune']}, Italia"
    url = ('https://api.tomtom.com/search/2/geocode/' + urllib.parse.quote(q) + '.json?'
           + urllib.parse.urlencode({'key': TT, 'countrySet': 'IT', 'limit': 1, 'language': 'it-IT'}))
    a = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=20) as f: a = (json.load(f).get('results') or [None])[0]; break
        except Exception as e:
            print('errore TomTom', r['id'], type(e).__name__); time.sleep(2)
    time.sleep(0.25)
    voce = dict(id=r['id'], comune=r['comune'], indirizzo=r['indirizzo'], q=q, esito='scartato')
    if a:
        ad = a.get('address', {}); p = (a['position']['lat'], a['position']['lon']); d = dist(p, (r['lat'], r['lon']))
        stesso = norm(ad.get('municipality')) == norm(r['comune'])
        voce.update(tipo=a.get('type'), via_tt=ad.get('streetName'), civ_tt=ad.get('streetNumber'), comune_tt=ad.get('municipality'), dist=round(d))
        n_tt = re.match(r'\d+', ad.get('streetNumber') or '')
        if a.get('type') in ('Point Address', 'Address Range') and n_tt and n_tt.group() == civ:
            if (stesso or d < 1500) and d < 3000 and parole(via) & parole(ad.get('streetName')):
                voce.update(esito='aggiornato', lat=p[0], lon=p[1])
                prec = 'posizione dal numero civico (±20 m)' if a['type'] == 'Point Address' else 'posizione interpolata sul numero civico (±50 m)'
                nota = re.sub(r'posizione approssimata[^·;]*', prec, r['note'])
                stato = 'ufficiale' if r['stato'] == 'proposto' and ('Dato ufficiale' in r['note']) else r['stato']
                voce.update(nota=nota, stato=stato)
                if modo == 'applica':
                    sb.richiedi('PATCH', f"stalli?id=eq.{r['id']}", KEY, body={'lat': p[0], 'lon': p[1], 'note': nota, 'stato': stato},
                                extra={'Prefer': 'return=minimal'})
    res.append(voce)
os.makedirs('data/geocodifica', exist_ok=True)
json.dump(res, open('data/geocodifica/riposizionamento.json', 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print('modo', modo, '· provati', len(res), '·', dict(Counter(v['esito'] for v in res)))
print('per comune:', dict(Counter(v['comune'] for v in res if v['esito'] == 'aggiornato')))
sb.resoconto()
