# Depot Kinder

## Ziel

Georg verwaltet fünf Flatex-Depots für Florin, Marian, Anton, Carlo und
Lennard. Ziel ist eine möglichst gerechte Kaufkraft am jeweiligen
18. Geburtstag. Vorläufiges Ziel: 5.000 EUR in heutiger Kaufkraft je Kind.
Gemeinsame Überweisungen werden nicht als individuelle Kinderraten verbucht.

## Wiki-Seiten

- [Kinder und Depotdaten](kinder-und-depotdaten.md): Geburtstage,
  Depotstände und offene Daten.
- [Sparziel und Szenarien](sparziel-und-szenarien.md): Zielwert,
  Inflationsannahme und Berechnungsformel.
- [Anlagestrategie und Eigentum](anlagestrategie.md): Produkte, Risiken und
  rechtliche Hinweise.
- [Auswertungen und PDF-Entwurf](auswertungen.md): Renditequellen,
  Monatsraten und Anleitung zur Erzeugung.
- [Freigaben und Entscheidungen](freigaben.md): bestätigte Arbeitsstände und
  offene Punkte.

Maschinenlesbare Daten:
[Depot-Snapshot](../daten/depots_2026-12-29.json) und
[ISIN-Fünfjahresdaten](../daten/produktentwicklung_5_jahre_2026-12-29.json).
Der Bericht wird mit [dem Python-Generator](../skripte/erzeuge_praesentation.py)
erstellt.

## Aktuelle Arbeitsfassung

[Variante 5 der PDF-Präsentation](../auswertungen/Depotentwicklung_Entwurf_2026-12-29_v5.pdf)
enthält eine Einzahlungsübersicht und eine Folie pro Kind. Sie verwendet die
annualisierte historische Fünfjahresentwicklung des jeweiligen Produkts für
die Bestand-halten-Projektion und berechnet daraus individuelle Zielraten.
Die Berechnung ergibt derzeit insgesamt 99,51 EUR pro Monat; das ist eine
Modellrechnung, keine verbindliche Empfehlung.

Für Marian wird nun der offizielle ÖKOWORLD-NAV multipliziert mit den
gemeldeten Anteilen verwendet.

## Grenzen

Die monatlichen historischen Einzahlungen sind nur als gleichmäßiger
Durchschnitt darstellbar, weil genaue Buchungsdaten und Unterbrechungen
fehlen. Fünfjährige Produktentwicklung ist eine rückblickende
Szenarioannahme und keine Renditeprognose. Siehe
[Auswertungen](auswertungen.md) und
[Anlagestrategie](anlagestrategie.md).
