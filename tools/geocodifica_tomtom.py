"""Geocodifica di indirizzi con TomTom (Search API, geocode), lanciata da GitHub Actions (.github/workflows/geocodifica.yml).

Legge data/geocodifica/<nome>_input.json: [{"id": "...", "q": "Via Roma 10, 63900 Fermo FM"}, ...]
oppure, per la geocodifica inversa (indirizzo di un punto): [{"id": "...", "lat": 37.07, "lon": 15.28}, ...]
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
    if 'q' in x:
        url = ('https://api.tomtom.com/search/2/geocode/' + urllib.parse.quote(x['q']) + '.json?'
               + urllib.parse.urlencode({'key': chiave, 'countrySet': 'IT', 'limit': 1, 'language': 'it-IT'}))
    else:  # inversa: TomTom risponde con "addresses" al posto di "results"
        url = (f"https://api.tomtom.com/search/2/reverseGeocode/{x['lat']},{x['lon']}.json?"
               + urllib.parse.urlencode({'key': chiave, 'language': 'it-IT', 'radius': 60}))
    r = None
    for tentativo in range(3):
        try:
            with urllib.request.urlopen(url, timeout=20) as f: r = json.load(f); break
        except Exception as e:
            print('errore', x['id'], type(e).__name__); time.sleep(2)
    res = (r or {}).get('results') or (r or {}).get('addresses') or []
    if res:
        a = res[0]; ad = a.get('address', {}); pos = a['position']
        if isinstance(pos, str): la, lo = map(float, pos.split(',')); pos = {'lat': la, 'lon': lo}
        out[x['id']] = dict(lat=pos['lat'], lon=pos['lon'], tipo=a.get('type') or a.get('matchType'), score=a.get('score'),
                            comune=ad.get('municipality'), via=ad.get('streetName'), civico=ad.get('streetNumber'))
    else:
        out[x['id']] = None
    time.sleep(0.25)  # sotto i 5 al secondo del piano gratuito
json.dump(out, open(f'data/geocodifica/{nome}_output.json', 'w'), ensure_ascii=False, indent=1)
print(len(out), 'indirizzi,', sum(1 for v in out.values() if v and v['tipo'] == 'Point Address'), 'al civico')
