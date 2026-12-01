"""Geocodifica di indirizzi con TomTom (Search API, geocode), lanciata da GitHub Actions (.github/workflows/geocodifica.yml).

Legge data/geocodifica/<nome>_input.json: [{"id": "...", "q": "Via Roma 10, 63900 Fermo FM"}, ...]
Scrive data/geocodifica/<nome>_output.json: {id: {lat, lon, tipo, comune, via, civico, score} | null}
tipo = "Point Address" (civico preciso), "Address Range" (interpolato), "Street", ... come lo dà TomTom.
La chiave arriva solo dall'ambiente (TOMTOM_KEY, segreto GitHub): non va mai scritta nei file.
"""
import json, os, sys, time, urllib.parse, urllib.request

nome = sys.argv[1]
chiave = os.environ['TOMTOM_KEY']
inp = json.load(open(f'data/geocodifica/{nome}_input.json'))
out = {}
for i, x in enumerate(inp):
    url = ('https://api.tomtom.com/search/2/geocode/' + urllib.parse.quote(x['q']) + '.json?'
           + urllib.parse.urlencode({'key': chiave, 'countrySet': 'IT', 'limit': 1, 'language': 'it-IT'}))
    r = None
    for tentativo in range(3):
        try:
            with urllib.request.urlopen(url, timeout=20) as f: r = json.load(f); break
        except Exception as e:
            print('errore', x['id'], type(e).__name__); time.sleep(2)
    res = (r or {}).get('results') or []
    if res:
        a = res[0]; ad = a.get('address', {})
        out[x['id']] = dict(lat=a['position']['lat'], lon=a['position']['lon'], tipo=a.get('type'), score=a.get('score'),
                            comune=ad.get('municipality'), via=ad.get('streetName'), civico=ad.get('streetNumber'))
    else:
        out[x['id']] = None
    time.sleep(0.25)  # sotto i 5 al secondo del piano gratuito
json.dump(out, open(f'data/geocodifica/{nome}_output.json', 'w'), ensure_ascii=False, indent=1)
print(len(out), 'indirizzi,', sum(1 for v in out.values() if v and v['tipo'] == 'Point Address'), 'al civico')
