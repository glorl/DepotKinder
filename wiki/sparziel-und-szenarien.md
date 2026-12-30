# Sparziel und Szenarien

## Arbeitsannahmen

- Gleiche Ziel-Kaufkraft: 5.000 EUR in heutigen Euro je Kind zum 18. Geburtstag.
- Bewertungsstichtag: 29.12.2026.
- Inflation: 2 % jährlich.
- Künftige Einzahlungen erfolgen modellhaft am Monatsende.
- Vorhandenes Cash wird bis zum 18. Geburtstag ohne Zins fortgeschrieben.
- Gemeinsame Überweisungen werden nicht auf individuelle Kinderraten verteilt.

Der nominale Betrag, den das Depot zum 18. Geburtstag erreichen müsste, lautet:

```text
Ziel nominal = 5.000 EUR × (1 + 0,02)^(Jahre vom Stichtag bis zum 18. Geburtstag)
```

Jede Folie zeigt diesen Rechenweg mit der für das Kind verbleibenden Laufzeit.
Die Zielrate ist die Monatszahlung, die beim verwendeten Renditeszenario zum
Nominalziel führt. Zahlungen werden bis zum letzten Monatsende vor dem
18. Geburtstag angesetzt.

## Renditeszenarien der aktuellen PDF

Für Kinder mit Wertpapierposition wird die Bestand-halten-Projektion auf dem
annualisierten Fünfjahres-CAGR der konkreten ISIN aufgebaut. Dabei werden die
historische ISIN-Kurve, die Datenquelle, die Fünfjahres-Gesamtentwicklung und
der CAGR ausgewiesen. Für den UBS-ETF berücksichtigt adjusted close die
Ausschüttungen mit der Annahme der Wiederanlage. Die ÖKOWORLD-Klasse C ist
thesaurierend.

Für Lennard ist kein Wertpapierbestand und keine ISIN gemeldet. Seine
Zielrate verwendet vorläufig 5 % p.a. als Rechenannahme; die
Bestand-halten-Projektion bleibt bei null, solange kein Bestand vorliegt.

Die Monatsrate wird aus dem erwarteten Endwert des heutigen Bestands und den
Zahlungs-Wachstumsfaktoren bestimmt:

```text
Rate = (Nominalziel - Endwert des heutigen Wertpapierbestands - heutiges Cash)
       / Summe der Wachstumsfaktoren der künftigen Monatszahlungen
```

Der aktuelle Wertpapierbestand wächst im Modell mit dem jeweiligen
Fünfjahres-CAGR. Cash wächst nicht. Jede künftige Rate wird angenommen, in
dieselbe Produktentwicklung investiert zu werden. Die Monatsraten und
Endwerte sind rückblickende Modell-Szenarien und keine garantierten
Renditen. Produktquellen, Renditedaten und die aktuellen Zahlen stehen unter
[Auswertungen](auswertungen.md).

## Historische Einzahlungen

Der kumulierte bisher investierte Betrag ist bekannt, aber die einzelnen
Buchungstermine und Unterbrechungen nicht. Für die graue Einzahlungskurve
wird der Gesamtbetrag daher gleichmäßig auf die Monatsenden nach Geburt bis
zum Bewertungsstichtag verteilt. Dieser Durchschnitt ist keine tatsächliche
Monatsbuchungshistorie.

## Empfindlichkeit und Grenzen

Der Fünfjahreszeitraum kann ungewöhnlich gute oder schlechte Marktphasen
enthalten. Für eine belastbarere Planung sollten zusätzlich einheitliche
vorsichtigere und optimistische Renditeannahmen verglichen und die
Monatsraten regelmäßig mit neuen Bestandswerten aktualisiert werden. Der
Fünfjahres-CAGR dient als transparente historische Vergleichsbasis, nicht
als Vorhersage.
