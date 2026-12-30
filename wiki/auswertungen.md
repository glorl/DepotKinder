# Auswertungen und PDF-Entwurf

## Aktuelle Variante 5

Die sechsseitige [PDF-Präsentation](../auswertungen/Depotentwicklung_Entwurf_2026-12-29_v5.pdf)
enthält eine Zusammenfassungsfolie und eine Folie pro Kind. Sie zeigt die
individuellen Monatsraten, den Nominalwert des Sparziels, die Entwicklung der
jeweiligen ISIN über fünf Jahre und zwei Depotwert-Szenarien:

- **Bestand halten:** heutige Wertpapierposition ohne Zukäufe; zukünftige
  Wertentwicklung wird anhand des annualisierten Fünfjahres-CAGR modelliert.
- **Zielrate:** heutiger Bestand plus monatliche persönliche Einzahlung bis
  zum 18. Geburtstag, so dass das Kaufkraftziel im Modell erreicht wird.

Depotwertkurven zeigen den Gesamtwert (bestehender Bestand plus
Wertentwicklung und gegebenenfalls künftige Einzahlungen), nicht nur
Wertzuwachs. Bargeld wird in den Projektionen ohne Zins fortgeschrieben. Für
den ausschüttenden UBS-ETF wird die Datenreihe mit reinvestierten Dividenden
als Total-Return-Näherung genutzt.

## Sparziel und Monatsraten

Das Arbeitsziel beträgt 5.000 EUR Kaufkraft von heute je Kind am 18.
Geburtstag. Bei 2 % Inflation wird der nominale Zielbetrag so berechnet:

```text
Nominalziel am 18. Geburtstag =
5.000 EUR × (1 + 2 %)^(Jahre vom Bewertungsstichtag bis zum 18. Geburtstag)
```

Die Monatsrate ergibt sich aus dem nominalen Ziel abzüglich des modellierten
Endwerts des heutigen Wertpapierbestands und des nicht verzinsten Cashs,
geteilt durch die Wachstumsfaktoren der Monatszahlungen bis zum 18.
Geburtstag. Einzahlungen werden jeweils am Monatsende angenommen.

| Kind | ISIN | 5J-CAGR p.a. | Kaufkraft mit 18, Bestand halten | Zielrate/Monat | Nominalziel mit 18 |
| --- | --- | ---: | ---: | ---: | ---: |
| Florin | `LU0629459743` | 7,92 % | 3.969 EUR | 6,16 EUR | 6.229 EUR |
| Marian | `LU0061928585` | -1,24 % | 707 EUR | 39,07 EUR | 6.439 EUR |
| Anton | `LU0629459743` | 7,92 % | 2.289 EUR | 13,05 EUR | 6.484 EUR |
| Carlo | `LU0629459743` | 7,92 % | 962 EUR | 17,73 EUR | 6.607 EUR |
| Lennard | keine Position | 5,00 %* | 0 EUR | 23,50 EUR | 6.878 EUR |
| **Gesamt** |  |  |  | **99,51 EUR** |  |

`*` Für Lennard liegt noch keine ISIN-Historie vor; 5 % p.a. ist eine
vorläufige Rechenannahme für die Zielrate. Seine Bestand-halten-Projektion
bleibt bei 0 EUR, solange kein Bestand gemeldet ist.

Die Monatsraten sind Modellwerte, keine verbindliche Empfehlung oder
Renditezusage. Besonders Marians negative Fünfjahresentwicklung führt bei
unverändertem Produkt im Modell zu einer höheren benötigten Rate. Der
Fünfjahreszeitraum ist eine rückblickende Vergleichsbasis, kein verlässlicher
Ausblick.

## Fünfjahresentwicklung und Quellen

Die separat gespeicherte Monatsreihe in
[`../daten/produktentwicklung_5_jahre_2026-12-29.json`](../daten/produktentwicklung_5_jahre_2026-12-29.json)
ist auf 100 am 29.12.2021 normiert und endet am 29.12.2026:

| ISIN | Produkt / Anteilsklasse | 5J-Gesamtentwicklung | Annualisierter CAGR |
| --- | --- | ---: | ---: |
| `LU0629459743` | UBS MSCI World Socially Responsible UCITS ETF USD dis | +46,42 % | +7,92 % p.a. |
| `LU0061928585` | ÖKOWORLD ÖKOVISION CLASSIC C | -6,05 % | -1,24 % p.a. |

CAGR ist der geometrisch annualisierte Ertrag:
`(Endwert / Anfangswert)^(1/5) - 1`. Er ist nicht der arithmetische
Durchschnitt einzelner Jahresrenditen.

- UBS-ETF: [Yahoo Finance, UIMM.AS – historische Kurse](https://finance.yahoo.com/quote/UIMM.AS/history/).
  Verwendet wird der EUR-adjusted-close; diese Reihe berücksichtigt
  Ausschüttungen so, als seien sie reinvestiert.
- ÖKOWORLD: [offizielle Produktseite und NAV-Chart](https://www.oekoworld.com/vertriebspartner/investmentfonds/oekovision-classic),
  Anteilsklasse C. Die Klasse ist thesaurierend; daher bildet die NAV-Reihe
  den Wertverlauf der Anteilsklasse ab.

Für Marian wird auf Georgs Auswahl der offizielle ÖKOWORLD-NAV von 255,79 EUR
zum 29.12.2026 verwendet: 4,173326 Stück entsprechen gerundet 1.067,50 EUR.
Der Depot-Snapshot wurde entsprechend angepasst.

Vergangene Wertentwicklung garantiert keine künftige Rendite. Der UBS-ETF
ist ausschüttend, die Auswertung verwendet aber den dividendenbereinigten
Total-Return-Verlauf. Steuern, Gebühren und künftige Kursschwankungen sind
nicht prognostiziert. Dies ist ein Entwurf zur Familienplanung, keine
Anlageberatung.

## Erzeugung

- Depot-Snapshot: `daten/depots_2026-12-29.json`
- Fünfjahresdaten: `daten/produktentwicklung_5_jahre_2026-12-29.json`
- Generator: `skripte/erzeuge_praesentation.py`
- Aktuelle Fassung: [Variante 5](../auswertungen/Depotentwicklung_Entwurf_2026-12-29_v5.pdf)
- Vorherige Fassung: [Variante 4](../auswertungen/Depotentwicklung_Entwurf_2026-12-29_v4.pdf)

Mit Python 3 und ReportLab lässt sich die PDF-Datei neu erzeugen:

```bash
python3 -m pip install -r skripte/requirements.txt
python3 skripte/erzeuge_praesentation.py
```

Jede Kindfolie enthält ISIN und Produkt, bisherigen Einzahlungsbetrag, den
historischen Monatsdurchschnitt (gleichmäßige Verteilung mangels Buchungsdaten),
die 5-Jahres-Rendite, die Projektion ohne Zukäufe, die Zielrate und die
Kaufkraftwerte in heutigen Euro. Die separate ISIN-Grafik zeigt monatliche
Stützpunkte des letzten Fünfjahreszeitraums; die Depotgrafik hat eine
EUR-Achse ab null mit 1.000-EUR-Schritten.

## Künftige Aktualisierungen

Bei jedem neuen Snapshot je Kind Depotwert, Cash, ISIN, Stückzahl und
Bewertungsdatum festhalten. Zusätzlich jede Einzahlung, Entnahme,
Ausschüttung, Gebühr oder Steuer mit Datum, Betrag und Kind erfassen. Bei
neuen Produktdaten die Fünfjahresreihe und Quellen-/Stichtagsangaben
aktualisieren.
