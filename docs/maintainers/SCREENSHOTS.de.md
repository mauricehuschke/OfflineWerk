# Anwendungs-Screenshots aktualisieren

[English](SCREENSHOTS.md) | Deutsch

Die [Haupt-README](../../README.de.md) stellt OfflineWerk anhand seiner tatsächlichen Anwendungsansichten vor. Die englische und deutsche Fassung verwenden eigene Aufnahmen der jeweiligen Oberflächensprache. Die Bilder gehören zum Repository und bleiben in der Offline-Dokumentation verfügbar.

## Was die Aufnahme ausführt

[scripts/capture-readme.cjs](../../scripts/capture-readme.cjs) startet die echte Python-Anwendung über [scripts/readme-demo.py](../../scripts/readme-demo.py), öffnet sie in Chromium und speichert 14 Ansichten je Sprache unter docs/images/apps.

Der temporäre Arbeitsbereich enthält erzeugte Text- und CSV-Dateien, PNG-Bilder, synthetisierte Audiodaten, ein sechssekündiges Video-Testmuster, ein bereitgestelltes Takeout-Beispielarchiv, deaktivierte Cloud-Beispielverbindungen und teilweise ausgefüllte Übungseinträge. Verwendet werden die tatsächlichen mitgelieferten Lektionen, SQLite-Datenbanken, Indizierung, Fotoimport, HTTP-API und Oberfläche.

USB-Identität, gemeldete Kapazität und der die Speicherregeln erfüllende Host sind ausdrückliche Testvorgaben. Es wird keine physische Platte formatiert, kein Konto autorisiert, kein Karten- oder Wissensarchiv heruntergeladen und kein natives Kiwix-, CoMaps- oder VLC-Fenster aufgenommen. Fehlende medizinische Inhalte und fehlendes Herausgebervertrauen behalten ihren tatsächlichen sichtbaren Zustand.

Browser- und Python-Verbindungen außerhalb von Loopback werden gesperrt. Der Ablauf scheitert bei einer externen Anfrage, einem unbehandelten Oberflächenfehler oder einer Änderung am Produktquell-Fingerabdruck. Er ersetzt keine API-Antworten, verändert keine angezeigten Texte oder Stile und retuschiert keine Screenshots.

## Aufnahmeumgebung vorbereiten

Verwende eine wegwerfbare Linux-Entwicklungsumgebung mit Git, Node.js/npm, Python 3, Pillow, cryptography und FFmpeg. Der Helfer nutzt die vorhandenen Test-Fixtures des Repositorys; OfflineWerk muss dafür nicht auf dem Host installiert werden. Für die Beschriftung der erzeugten Bilder wird ein passendes neueres Pillow benötigt.

Installiere die Browserwerkzeuge beispielsweise außerhalb des Checkouts:

```bash
npm install --prefix /tmp/offlinewerk-capture playwright@1.62.1
/tmp/offlinewerk-capture/node_modules/.bin/playwright install chromium
```

Die dokumentierte Aufnahme verwendete Playwright 1.62.1 mit einem ausdrücklich gewählten Chromium 158.0.8127.0. Die eigene Browserinstallation von Playwright kann eine andere Chromium-Revision auswählen. Der Herkunftsnachweis erfasst den tatsächlich gestarteten Browser; prüfe neue Aufnahmen nach einem Versionswechsel visuell.

## Beide Sprachen aufnehmen

Im Wurzelverzeichnis des Repositorys:

```bash
OFFLINEWERK_PLAYWRIGHT_MODULES=/tmp/offlinewerk-capture/node_modules \
  node scripts/capture-readme.cjs
```

So wählst du ein vorhandenes kompatibles Chromium-Programm ausdrücklich aus:

```bash
OFFLINEWERK_PLAYWRIGHT_MODULES=/tmp/offlinewerk-capture/node_modules \
  CHROMIUM_PATH=/absoluter/pfad/zu/chromium \
  node scripts/capture-readme.cjs
```

Mit PYTHON kannst du das Python-Programm wählen, wenn die Abhängigkeiten in einer virtuellen Umgebung liegen. Die Aufnahme verwendet ein Ansichtsfenster von 1366 × 900 und SwiftShader-Software-WebGL. Sie ersetzt die bisherigen Bilddateien und ihren Herkunftsnachweis. Verwende keine persönlichen Daten und ersetze die Testvorgaben nicht durch echte Zugangsdaten.

## Prüfen und einchecken

Prüfe beide Sprachen gemeinsam. Die gewählte App, ihre Schaltflächen, die Lektion oder der Player müssen sichtbar sein; Bildbeschriftung und Aufnahme müssen zusammenpassen. Eine noch fehlende Einrichtung muss erkennbar bleiben. Beschreibe nur Anwendungsfälle, die die vorhandenen Funktionen tatsächlich ermöglichen.

[Der Aufnahmenachweis](../images/apps/capture-provenance.json) enthält Quellrevision, Produktfingerabdruck, Browser, Testgrenzen, angefragte lokale Pfade, Bildhashes und Hashes der Aufnahmeskripte. Er belegt keine installierte Distribution, vollständigen Archive, echten Kontoimporte oder Hardwarequalifikation. Die synthetischen Daten sind in der README und im aufgenommenen Arbeitsbereich gekennzeichnet.

Aktualisiere beide README-Fassungen, wenn sich eine Ansicht oder Aussage ändert. Checke Bilder, Herkunftsnachweis und gegebenenfalls geänderte Aufnahmeskripte gemeinsam ein. Erfasse nach Prüfung der zweisprachigen Texte nur die geänderten Dokumentationspaare und führe die Dokumentationsprüfung aus:

```bash
python3 scripts/check-docs.py --record README.md
python3 scripts/check-docs.py --check
```

Falls sich auch diese Anleitung ändert, prüfe ihre Übersetzung und erfasse zusätzlich docs/maintainers/SCREENSHOTS.md. Erneuere nicht sämtliche Reviewhashes allein wegen neu erzeugter Screenshots.

Das Kernpaket enthält das Bilderverzeichnis. Gerendertes HTML bettet lokale Bilder ein; der Downloadexport behält außerdem ihre relativen Dateien für die beigefügte Markdown-README. Prüfe diese lokalen Bildverweise bei Änderungen des Exportpfads.
