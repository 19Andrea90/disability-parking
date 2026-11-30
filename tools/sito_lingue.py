#!/usr/bin/env python3
"""Genera sito/en/index.html e sito/de/index.html dalla pagina italiana sito/index.html (vetrina di sostabile.it).

Le traduzioni sono scritte a mano qui sotto, frase per frase: [italiano, inglese, tedesco]. Ogni frase italiana deve comparire
nella pagina; se manca (la pagina italiana è cambiata) lo script si ferma e dice quale: va aggiornata la riga qui.
Le pagine tradotte stanno una cartella più in giù: i percorsi relativi diventano ../, la versione web si apre con ?lang=.
Le pagine legali (condizioni, privacy, fonti) restano in italiano: è la versione che vale.
Uso: python3 tools/sito_lingue.py
"""
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(R, 'sito', 'index.html')

T = [
 ('<html lang="it">', '<html lang="en">', '<html lang="de">'),
 ("<title>SostAbile · Tutti i posti per disabili d'Italia, in una mappa</title>", "<title>SostAbile · All of Italy's disabled parking spaces, on one map</title>", "<title>SostAbile · Alle Behindertenparkplätze Italiens auf einer Karte</title>"),
 ("L'app gratuita che mostra i parcheggi riservati alle persone con disabilità in tutta Italia: trova il più vicino a te o alla tua destinazione e fatti portare lì.", "The free app that shows disabled parking spaces all over Italy: find the one nearest you or your destination and get directions there.", "Die kostenlose App mit den Behindertenparkplätzen in ganz Italien: Finden Sie den nächstgelegenen bei Ihnen oder an Ihrem Ziel und lassen Sie sich hinführen."),
 ('<meta property="og:description" content="Tutti i posti per disabili d\'Italia, in una mappa.">', '<meta property="og:description" content="All of Italy\'s disabled parking spaces, on one map.">', '<meta property="og:description" content="Alle Behindertenparkplätze Italiens auf einer Karte.">'),
 ('<nav aria-label="Sezioni">', '<nav aria-label="Sections">', '<nav aria-label="Abschnitte">'),
 ('<a href="#come">Come funziona</a><a href="#funzioni">Cosa fa</a><a href="#numeri">Copertura</a><a href="#dati">I dati</a><a href="#sostieni">Sostieni</a>', '<a href="#come">How it works</a><a href="#funzioni">Features</a><a href="#numeri">Coverage</a><a href="#dati">The data</a><a href="#sostieni">Support</a>', '<a href="#come">So funktioniert es</a><a href="#funzioni">Funktionen</a><a href="#numeri">Abdeckung</a><a href="#dati">Die Daten</a><a href="#sostieni">Unterstützen</a>'),
 ('aria-label="Apri il menu" data-apri="Apri il menu" data-chiudi="Chiudi il menu"', 'aria-label="Open the menu" data-apri="Open the menu" data-chiudi="Close the menu"', 'aria-label="Menü öffnen" data-apri="Menü öffnen" data-chiudi="Menü schließen"'),
 ('<p class="mt-t">In questa pagina</p>', '<p class="mt-t">On this page</p>', '<p class="mt-t">Auf dieser Seite</p>'),
 ('<p class="mt-t">Altre pagine</p>', '<p class="mt-t">Other pages</p>', '<p class="mt-t">Weitere Seiten</p>'),
 ('<a class="mt-web" href="https://sostabile.it/app/">Apri la versione web</a>', '<a class="mt-web" href="https://sostabile.it/app/?lang=en">Open the web version</a>', '<a class="mt-web" href="https://sostabile.it/app/?lang=de">Web-Version öffnen</a>'),
 ('<div class="mt-lingue"><a href="./" aria-current="page" lang="it">Italiano</a><a href="en/" lang="en">English</a><a href="de/" lang="de">Deutsch</a></div>', '<div class="mt-lingue"><a href="../" lang="it">Italiano</a><a href="./" aria-current="page" lang="en">English</a><a href="../de/" lang="de">Deutsch</a></div>', '<div class="mt-lingue"><a href="../" lang="it">Italiano</a><a href="../en/" lang="en">English</a><a href="./" aria-current="page" lang="de">Deutsch</a></div>'),
 ('href="#scarica">Scarica</a>', 'href="#scarica">Download</a>', 'href="#scarica">Herunterladen</a>'),
 ("<h1>Tutti i posti per disabili d'Italia, <em>in una mappa.</em></h1>", "<h1>All of Italy's disabled parking spaces, <em>on one map.</em></h1>", "<h1>Alle Behindertenparkplätze Italiens, <em>auf einer Karte.</em></h1>"),
 ("<p>Trova il parcheggio per persone con disabilità più vicino a te o alla tua destinazione, e fatti portare lì. Gratis.</p>", "<p>Find the disabled parking space nearest you or your destination, and get directions there. Free.</p>", "<p>Finden Sie den Behindertenparkplatz, der Ihnen oder Ihrem Ziel am nächsten ist, und lassen Sie sich hinführen. Kostenlos.</p>"),
 ('Scarica per Android</a>', 'Download for Android</a>', 'Für Android herunterladen</a>'),
 ('<a class="btn chiaro" href="../">Apri la versione web', '<a class="btn chiaro" href="https://sostabile.it/app/?lang=en">Open the web version', '<a class="btn chiaro" href="https://sostabile.it/app/?lang=de">Web-Version öffnen'),
 ('<div class="nota">Versione di prova, in sviluppo. A breve su Google Play.</div>', '<div class="nota">Test version, in development. Coming soon to Google Play. The app is available in English, German and Italian.</div>', '<div class="nota">Testversion in Entwicklung. Bald bei Google Play. Die App gibt es auf Deutsch, Englisch und Italienisch.</div>'),
 ('<span>posti riservati in mappa</span>', '<span>reserved spaces on the map</span>', '<span>Behindertenparkplätze auf der Karte</span>'),
 ('<span>comuni coperti</span>', '<span>municipalities covered</span>', '<span>abgedeckte Gemeinden</span>'),
 ('<span>regioni</span>', '<span>regions</span>', '<span>Regionen</span>'),
 ('aria-label="La schermata dell\'app: una mappa con i posti riservati e il più vicino in evidenza"', 'aria-label="The app screen: a map of reserved spaces with the nearest one highlighted"', 'aria-label="Der App-Bildschirm: eine Karte mit Behindertenparkplätzen, der nächstgelegene hervorgehoben"'),
 ('>Dove vuoi andare?</text>', '>Where are you going?</text>', '>Wohin möchten Sie?</text>'),
 ('>IL PIÙ VICINO A TE</text>', '>NEAREST TO YOU</text>', '>AM NÄCHSTEN BEI IHNEN</text>'),
 ('>2 min in auto · 2 posti</text>', '>2 min by car · 2 spaces</text>', '>2 Min. mit dem Auto · 2 Plätze</text>'),
 ('>Verificato</text>', '>Verified</text>', '>Verifiziert</text>'),
 ('>Portami lì</text>', '>Take me there</text>', '>Hinführen</text>'),
 ('<div class="eyebrow">Come funziona</div>', '<div class="eyebrow">How it works</div>', '<div class="eyebrow">So funktioniert es</div>'),
 ('<h2>Tre tocchi, e sei parcheggiato.</h2>', '<h2>Three taps, and you\'re parked.</h2>', '<h2>Drei Tipps, und Sie haben geparkt.</h2>'),
 ('<h3>Apri la mappa</h3><p>Vedi subito i posti riservati attorno a te, senza registrarti e senza impostare nulla.</p>', '<h3>Open the map</h3><p>See the reserved spaces around you straight away, with no sign-up and nothing to set up.</p>', '<h3>Karte öffnen</h3><p>Sie sehen sofort die Behindertenparkplätze um sich herum, ohne Registrierung und ohne Einstellungen.</p>'),
 ('<h3>Scegli il posto</h3><p>Il più vicino è già in evidenza, con distanza e minuti in auto. Oppure cerca un indirizzo e guarda i posti lì attorno.</p>', '<h3>Choose the space</h3><p>The nearest one is already highlighted, with distance and driving time. Or search for an address and see the spaces around it.</p>', '<h3>Parkplatz wählen</h3><p>Der nächstgelegene ist schon hervorgehoben, mit Entfernung und Fahrzeit. Oder suchen Sie eine Adresse und sehen Sie die Parkplätze in der Umgebung.</p>'),
 ('<h3>Fatti portare lì</h3><p>Un tocco su «Portami lì» e parte il navigatore che usi di solito.</p>', '<h3>Get there</h3><p>One tap on “Take me there” starts the navigation app you normally use.</p>', '<h3>Hinfahren</h3><p>Ein Tipp auf „Dorthin navigieren“ startet die Navigations-App, die Sie sonst auch nutzen.</p>'),
 ('<div class="eyebrow">Cosa fa</div>', '<div class="eyebrow">Features</div>', '<div class="eyebrow">Funktionen</div>'),
 ('<h2>Pensata per chi la usa davvero.</h2>', '<h2>Designed for the people who really use it.</h2>', '<h2>Gemacht für die Menschen, die sie wirklich nutzen.</h2>'),
 ('<p class="lead">Caratteri grandi e leggibili, pulsanti ampi, poche schermate. Fa quello che serve, in fretta.</p>', '<p class="lead">Large, readable text, big buttons, few screens. It does what you need, fast.</p>', '<p class="lead">Große, gut lesbare Schrift, große Schaltflächen, wenige Bildschirme. Sie tut, was nötig ist, und zwar schnell.</p>'),
 ("<h3>Cerca dove stai andando</h3><p>Scrivi la destinazione e vedi i posti nel raggio che scegli tu. Se non ce ne sono, ti propone il più vicino.</p>", "<h3>Search where you're going</h3><p>Type your destination and see the spaces within the radius you choose. If there are none, it suggests the nearest.</p>", "<h3>Nach dem Ziel suchen</h3><p>Geben Sie Ihr Ziel ein und sehen Sie die Parkplätze im gewählten Umkreis. Gibt es keine, schlägt die App den nächstgelegenen vor.</p>"),
 ("<h3>Casa, lavoro e posti salvati</h3><p>I luoghi di tutti i giorni a portata di tocco, e i parcheggi che usi più spesso sempre in elenco.</p>", "<h3>Home, work and saved places</h3><p>Your everyday places one tap away, and the spaces you use most always in your list.</p>", "<h3>Zuhause, Arbeit und gespeicherte Orte</h3><p>Ihre Alltagsorte mit einem Tipp erreichbar, und die Parkplätze, die Sie am häufigsten nutzen, immer in der Liste.</p>"),
 ("<h3>Vedi il posto prima di partire</h3><p>Apri la vista dalla strada per controllare com'è lo stallo e come ci si arriva.</p>", "<h3>See the space before you leave</h3><p>Open street view to check what the space looks like and how to get there.</p>", "<h3>Den Parkplatz vorher ansehen</h3><p>Öffnen Sie die Straßenansicht, um zu prüfen, wie der Parkplatz aussieht und wie man hinkommt.</p>"),
 ("<h3>Promemoria del contrassegno</h3><p>Inserisci la scadenza e ti avvisiamo per tempo. La foto del contrassegno resta solo sul tuo telefono.</p>", "<h3>Badge reminder</h3><p>Enter the expiry date and we'll remind you in good time. The photo of your badge stays on your phone only.</p>", "<h3>Erinnerung an den Ausweis</h3><p>Geben Sie das Ablaufdatum ein, und wir erinnern Sie rechtzeitig. Das Foto des Ausweises bleibt nur auf Ihrem Telefon.</p>"),
 ("<h3>Segnala un posto che manca</h3><p>Aggiungi uno stallo in pochi secondi o conferma che c'è ancora: la mappa migliora per tutti.</p>", "<h3>Report a missing space</h3><p>Add a space in a few seconds, or confirm it's still there: the map gets better for everyone.</p>", "<h3>Fehlenden Parkplatz melden</h3><p>Fügen Sie in Sekunden einen Parkplatz hinzu oder bestätigen Sie, dass es ihn noch gibt: Die Karte wird für alle besser.</p>"),
 ("<h3>Gratis, senza pubblicità</h3><p>Nessun tracciamento. L'account è facoltativo e serve solo a ritrovare i tuoi posti su un altro telefono.</p>", "<h3>Free, no ads</h3><p>No tracking. An account is optional and only lets you find your places on another phone.</p>", "<h3>Kostenlos, ohne Werbung</h3><p>Kein Tracking. Ein Konto ist freiwillig und dient nur dazu, Ihre Orte auf einem anderen Telefon wiederzufinden.</p>"),
 ('<div class="eyebrow">Copertura</div>', '<div class="eyebrow">Coverage</div>', '<div class="eyebrow">Abdeckung</div>'),
 ('>posti riservati già in mappa</h2>', '>reserved spaces already on the map</h2>', '>Behindertenparkplätze schon auf der Karte</h2>'),
 ("La mappa cresce ogni settimana: nuovi comuni, nuovi elenchi ufficiali, nuove segnalazioni. L'obiettivo è coprire tutti i comuni d'Italia.", "The map grows every week: new municipalities, new official lists, new reports. The goal is to cover every municipality in Italy.", "Die Karte wächst jede Woche: neue Gemeinden, neue offizielle Listen, neue Meldungen. Ziel ist es, alle Gemeinden Italiens abzudecken."),
 ('aria-label="Posti in mappa per regione"', 'aria-label="Spaces on the map by region"', 'aria-label="Parkplätze auf der Karte nach Region"'),
 ('<div class="eyebrow">I dati</div>', '<div class="eyebrow">The data</div>', '<div class="eyebrow">Die Daten</div>'),
 ('<h2>Da dove arrivano i posti.</h2>', '<h2>Where the spaces come from.</h2>', '<h2>Woher die Parkplätze stammen.</h2>'),
 ('<b>Elenchi dei Comuni</b><span>I dati aperti pubblicati dalle amministrazioni che li rendono disponibili.</span>', '<b>Municipal lists</b><span>Open data published by the administrations that make it available.</span>', '<b>Listen der Gemeinden</b><span>Offene Daten, die Verwaltungen veröffentlichen.</span>'),
 ('<span>La mappa libera costruita da migliaia di volontari in tutta Italia.</span>', '<span>The free map built by thousands of volunteers across Italy.</span>', '<span>Die freie Karte, gebaut von Tausenden Freiwilligen in ganz Italien.</span>'),
 ("<b>Foto aeree</b><span>Un sistema di riconoscimento automatico individua gli stalli nelle immagini dall'alto.</span>", "<b>Aerial photos</b><span>An automatic detection system finds parking spaces in images taken from above.</span>", "<b>Luftbilder</b><span>Eine automatische Erkennung findet Parkplätze auf Bildern von oben.</span>"),
 ("<b>Chi usa l'app</b><span>Segnalazioni e conferme di chi parcheggia lì ogni giorno.</span>", "<b>App users</b><span>Reports and confirmations from people who park there every day.</span>", "<b>App-Nutzer</b><span>Meldungen und Bestätigungen von Menschen, die dort täglich parken.</span>"),
 ("<b>Da sapere.</b> I dati non sono garantiti al 100%: un posto può essere stato spostato o rimosso, o non essere ancora in mappa. Ogni posto indica se è verificato o da verificare. Sul posto vale sempre la segnaletica.", "<b>Good to know.</b> The data isn't 100% guaranteed: a space may have been moved or removed, or may not be on the map yet. Each space shows whether it's verified or unverified. On site, the signs always take precedence.", "<b>Gut zu wissen.</b> Die Daten sind nicht zu 100 % garantiert: Ein Parkplatz kann verlegt oder entfernt worden sein oder noch fehlen. Bei jedem Parkplatz steht, ob er verifiziert oder ungeprüft ist. Vor Ort gilt immer die Beschilderung."),
 ('<h2>Sostieni il progetto</h2>', '<h2>Support the project</h2>', '<h2>Projekt unterstützen</h2>'),
 ("<p>SostAbile è gratuita e senza pubblicità, ed è sviluppata da un privato. Mappe, server e pubblicazione hanno un costo: con una donazione ci aiuti a coprire questi costi e a portare sulla mappa nuovi Comuni.</p>", "<p>SostAbile is free and ad-free, and it's developed by a private individual. Maps, servers and publishing cost money: a donation helps cover these costs and bring new municipalities onto the map.</p>", "<p>SostAbile ist kostenlos und werbefrei und wird von einer Privatperson entwickelt. Karten, Server und Veröffentlichung kosten Geld: Mit einer Spende helfen Sie, diese Kosten zu decken und neue Gemeinden auf die Karte zu bringen.</p>"),
 ('Fai una donazione<svg>', 'Make a donation<svg>', 'Spenden<svg>'),
 ('<h2>Comuni e associazioni</h2>', '<h2>Municipalities and associations</h2>', '<h2>Gemeinden und Verbände</h2>'),
 ("<p>Hai l'elenco degli stalli del tuo Comune, o rappresenti un'associazione che vuole far conoscere l'app? Con i dati ufficiali la mappa diventa più precisa per tutti.</p>", "<p>Do you have your municipality's list of parking spaces, or represent an association that wants to spread the word? With official data the map becomes more accurate for everyone.</p>", "<p>Haben Sie die Parkplatzliste Ihrer Gemeinde oder vertreten Sie einen Verband, der die App bekannt machen möchte? Mit offiziellen Daten wird die Karte für alle genauer.</p>"),
 ('Scrivici<svg>', 'Write to us<svg>', 'Schreiben Sie uns<svg>'),
 ('>Sostieni SostAbile</a>', '>Support SostAbile</a>', '>SostAbile unterstützen</a>'),
 ('<a href="faq.html">Domande frequenti</a>', '<a href="../faq.html">FAQ (Italian)</a>', '<a href="../faq.html">Häufige Fragen (italienisch)</a>'),
 ('<a href="novita.html">Novità</a>', '<a href="../novita.html">What\'s new (Italian)</a>', '<a href="../novita.html">Neuigkeiten (italienisch)</a>'),
 ('<a href="fonti.html">Fonti dei dati</a>', '<a href="../fonti.html">Data sources (Italian)</a>', '<a href="../fonti.html">Datenquellen (italienisch)</a>'),
 ('<a href="privacy.html">Privacy</a>', '<a href="../privacy.html">Privacy (Italian)</a>', '<a href="../privacy.html">Datenschutz (italienisch)</a>'),
 ("<a href=\"condizioni.html\">Condizioni d'uso</a>", '<a href="../condizioni.html">Terms of use (Italian)</a>', '<a href="../condizioni.html">Nutzungsbedingungen (italienisch)</a>'),
 ('<a href="../">Versione web</a>', '<a href="https://sostabile.it/app/?lang=en">Web version</a>', '<a href="https://sostabile.it/app/?lang=de">Web-Version</a>'),
 ('Dati cartografici © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> e contributori, licenza ODbL. Dati comunali dai rispettivi portali open data. I dati non sono garantiti: sul posto vale sempre la segnaletica.', 'Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, ODbL licence. Municipal data from the respective open-data portals. The data isn\'t guaranteed: on site, the signs always take precedence.', 'Kartendaten © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-Mitwirkende, Lizenz ODbL. Gemeindedaten aus den jeweiligen Open-Data-Portalen. Die Daten sind nicht garantiert: Vor Ort gilt immer die Beschilderung.'),
 ("replace(/\\B(?=(\\d{3})+$)/g, '.')", "replace(/\\B(?=(\\d{3})+$)/g, ',')", "replace(/\\B(?=(\\d{3})+$)/g, '.')"),
 ("'Posti in mappa per regione · aggiornato il ' + g.toLocaleDateString('it-IT'", "'Spaces on the map by region · updated ' + g.toLocaleDateString('en-GB'", "'Parkplätze auf der Karte nach Region · aktualisiert am ' + g.toLocaleDateString('de-DE'"),
]
# percorsi relativi: la pagina tradotta sta in sito/<lingua>/
PERCORSI = [('https://19andrea90.github.io/disability-parking/sito/icona.png', 'https://sostabile.it/icona.png'),  # pubblica.py non accetta indirizzi github.io nelle pagine del dominio
            ('href="icona.png"', 'href="../icona.png"'), ('src="icona.png"', 'src="../icona.png"'), ('url(atkinson-', 'url(../atkinson-')]

src = open(SRC, encoding='utf-8').read()
manca = [r[0] for r in T if r[0] not in src]
if manca: print('Frasi italiane non trovate in sito/index.html (aggiornare tools/sito_lingue.py):', *manca, sep='\n  - '); sys.exit(1)
for col, lg in ((1, 'en'), (2, 'de')):
    s = src
    for r in T: s = s.replace(r[0], r[col])
    for a, b in PERCORSI: s = s.replace(a, b)
    # alternative di lingua per i motori di ricerca
    s = s.replace('<a href="en/" lang="en">English</a>\n    <a href="de/" lang="de">Deutsch</a>', '<a href="../" lang="it">Italiano</a>\n    ' + ('<a href="../de/" lang="de">Deutsch</a>' if lg == 'en' else '<a href="../en/" lang="en">English</a>'))
    resti = [x for x in re.findall(r'>([^<>{}]*[a-zàèéìòù]{3,}[^<>{}]*)<', s) if re.search(r"\b(il|della|posti|sono|anche|più|perché|questo)\b", x)]
    if resti: print(lg, 'possibili testi rimasti in italiano:', resti[:10])
    os.makedirs(os.path.join(R, 'sito', lg), exist_ok=True)
    open(os.path.join(R, 'sito', lg, 'index.html'), 'w', encoding='utf-8').write(s.replace('<!doctype html>', '<!doctype html>\n<!-- GENERATO da tools/sito_lingue.py a partire da sito/index.html: non modificare a mano -->', 1))
    print('scritto sito/%s/index.html' % lg)
