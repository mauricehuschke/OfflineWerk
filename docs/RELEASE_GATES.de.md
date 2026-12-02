# Freigabe und tatsächlicher Offline-Nachweis

[English](RELEASE_GATES.md) | Deutsch

Eine bestandene automatische Prüfung belegt den getesteten Teil. Sie bestätigt
weder funktionierende Hardware noch vollständige Kartographie oder ein
ausgeführtes Backup. Kein fehlender Nachweis wird als erledigt angezeigt.

## Aktuelle Aussage

- Quellcode, 17 unabhängig versionierte Komponentenpakete und PC-/Pi-Buildrezepte sind vorhanden.
- Automatisierte Tests prüfen kritische Fehler- und Transaktionspfade mit realen
  Dateien, Dateisperren, HTTP-Sockets sowie gezielt injizierten Geräte-/Netzfehlern.
- Die CoMaps-Weltmanifest-Signatur wurde gegen reale veröffentlichte Metadaten geprüft.
- Ein vollständiges Weltarchiv wurde in dieser Entwicklungsumgebung **nicht geladen**.
- Tatsächliche Chromium-Browsertests haben Zentrale, Medien, geführte
  Cloud-Einrichtung, lokale 3D-Ansichten, Sprachwechsel und mobile Ansichten gegen
  das lokale Testbackend geprüft. Screenshots und revisionsbezogene Ergebnisse
  sind Entwicklungsnachweise. Sie nehmen weder den ausgelieferten
  Firefox-Desktop noch die tatsächliche Hardware ab.
- Kein vollständiger ISO-/Installations-/Secure-Boot-/X270-Test wurde durchgeführt.

Die aktuellen Testergebnisse sind im Commit bzw. PR dokumentiert. Ein manuell
auslösbarer CI-Workflow ist vorbereitet; erst ein tatsächlicher Lauf liefert
einen CI-Status.

## Vor der ersten Systemfreigabe

| Gate | Durchführung | Erfolgskriterium |
|---|---|---|
| Paket | Frische Debian-13-VM, Paket installieren/aktualisieren/entfernen | Oberfläche und Dienste funktionieren; Entfernung löscht keine HDD-Daten |
| Unabhängige Komponenten | Vollständiges 0.1.x-Paket auf alle 17 getrennten Pakete anheben, anschließend eine App und eine Engine mit signierten Bündeln aktualisieren | Keine konkurrierende Dateizuständigkeit; tatsächliche dpkg-Versionen, Abhängigkeiten, App-Datenbanken und Rückkehrgrenzen stimmen überein |
| Quellen | Genaue eigene, APT-, Flatpak- und Three.js-Quellartefakte prüfen; Lizenzen/Bauanleitungen begutachten | Vollständige Quellabdeckung für die angebotenen Bytes; keine Ausnahme durch bloße URLs oder fehlende Quellen |
| Privater Arbeitsspeicher | Installiertes Ziel kaltstarten; Swap, zram-Backing, Resume, Absturzabbilder und Grenzen verwalteter Prozesse prüfen | Laufzeitprüfung besteht; nachträglich aktiviertes persistentes Swap sperrt private Vorgänge und den Tresor |
| ISO | Build in eigener VM; UEFI, Secure Boot und Legacy separat booten | Alle vorgesehenen Startwege und Installer funktionieren nachweislich |
| SSD/HDD-Trennung | Anwendungsprofile, Cache, Downloads und eigene Dateien verfolgen | Verwaltete Nutzdaten landen auf HDD; SSD hält OS/Programme/Hostbindung |
| Fehlende HDD | Ohne HDD kaltstarten; anschließend richtige und falsche HDD einhängen | OS startet; keine Datenjobs auf SSD; falsche Kennung wird abgewiesen |
| Datenintegrität | Download abbrechen, falschen Hash liefern, Reserve unterschreiten | Alte aktive Fassung bleibt unverändert; Fehler wird sichtbar |
| Stromabbruch | Nur auf entbehrlichem Testdatenträger während Staging und Aktivierung abschalten | Nach Dateisystemprüfung konsistenter alter/neuer Zustand, kein Teilbestand als fertig |
| Hardware | X270 mit tatsächlichem USB-Gehäuse, Akku und WLAN | Kaltstart, Grafik, USB, Suspend/Resume und Akkuverhalten brauchbar |
| Datenwechsel | HDD auf zweitem Debian-Rechner anbinden | Identität und Bestand bleiben erhalten; Programme werden passend neu installiert |
| Offline-Nutzung | Internet und Heimnetz trennen, neu starten | Keine ausgelagerten Schriften, Karten, Suchindizes oder Lizenzprüfungen notwendig |

## Zusätzliche Gates für das komplette Weltarchiv

1. Alle Dateien des signierten Regionsmanifests vorhanden, Größe und Hash geprüft;
   `World` und `WorldCoasts` enthalten; keine fehlenden Regionen.
2. Weltstand vollständig laden, dann Hardware ohne Netz kaltstarten.
3. In mindestens Europa, Afrika, Asien, Nord- und Südamerika sowie Ozeanien
   gespeicherte Regionen öffnen, hineinzoomen und einen bekannten Ort suchen.
4. Fuß-, Rad- und Autorouten ausschließlich offline berechnen. Geeignete lokale
   und grenzüberschreitende Strecken testen. Extrem lange oder nicht verbundene
   Kontinentrouten sind kein sinnvoller Vollständigkeitstest.
5. Topografie in mehreren Gebirgsregionen prüfen: Höhenlinien, Höhenangaben,
   Darstellung im Outdoorstil und gegebenenfalls Routen-Höhenprofil.
6. GNSS-Empfänger offline testen: echter Fix, Bewegung und Neuberechnung ohne
   WLAN-Ortung. Text-/Sprachausgabe in der Linux-Version separat dokumentieren;
   ein Mobilfeature gilt nicht automatisch für Linux.
7. Neue Weltgeneration laden, Nutzung des alten Bestands währenddessen prüfen,
   vollständige Aktivierung durchführen und auf die vorige Generation zurückgehen.
8. Ein Update mit fehlender Einzeldatei darf den Weltbestand nicht als komplett
   melden. Platzreserve und verbleibende HDD-Kapazität müssen sichtbar sein.

»Weltarchiv vollständig« bedeutet vollständig gegenüber diesem freigegebenen
Herstellerkatalog. Fehlende OSM-Objekte, lokale Sperrungen, Datenlücken der
Höhenquellen und Plattformfunktionen werden dadurch nicht ergänzt.

## Wissen, eigene Dateien und Wiederherstellung

- Ein echtes großes ZIM laden; Suche, Bilder und mehrere Artikel ohne Internet lesen.
- Cloud-Anbieter mit typischen Dateitypen prüfen. Besonders Cloud-Office-Dokumente,
  geteilte Ordner, Fotometadaten und verschlüsselte Bereiche separat berücksichtigen.
- Dateien nach Remote-Änderung und Remote-Löschung lokal prüfen. Vorgängerfassung
  in einen separaten Arbeitsordner zurückkopieren.
- Eine unabhängige zweite Sicherung herstellen und auf einem anderen Datenträger
  zurücklesen. Solange dies fehlt, existiert nur eine physische Kopie.
- Offline-Installations-/Wiederherstellungsmedien einschließlich benötigter
  CoMaps-/Runtime-Bundles und passender Systempakete auf Vollständigkeit prüfen.
  Die Existenz von `recovery/` allein ist kein Wiederherstellungsnachweis.

## Automatische Prüfungen ausführen

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-build.sh
node --check src/offlinewerk/static/app.js
node --check src/offlinewerk/static/map.js
bash scripts/build-deb.sh dist
```

Der [Prüfer für Freigabenachweise](maintainers/RELEASE_EVIDENCE.de.md) bindet
abgegrenzte Prüfersignaturen und Belege an das genaue finale Image, Pakete,
Quellen und Metadaten. Sein Standard-Vertrauensspeicher ist leer; Vorlagen bleiben
ungetestet. Ein Quell- oder Browsertest ersetzt keine geforderten Geräteprüfungen.

Der optionale Browser-Smoke-Test unter `tests/ui_smoke.cjs` benötigt eine echte
Playwright-/Chromium-Installation auf dem Testhost. Er arbeitet mit einem
kontrollierten API-Harness und ersetzt deshalb ebenfalls keinen End-to-End-Test
der realen HDD, des Backends und der Desktopanwendungen.
