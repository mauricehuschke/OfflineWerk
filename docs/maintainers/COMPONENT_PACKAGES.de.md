# Komponentenpakete und Imagebau

[English](COMPONENT_PACKAGES.md) | Deutsch

OfflineWerk 0.2.0 teilt das bisherige Anwendungspaket in **17 unabhängig versionierte Debian-Pakete** auf. Paketkennungen, Versionen, Dateizuständigkeiten und Vollständigkeitsanforderungen für Images stehen in [component-packages.json](../../profiles/component-packages.json). Programme bleiben auf dem Systemdatenträger; die Paketaufteilung verschiebt oder leert keine Anwendungsdatenbanken auf dem externen Datenträger.

## Paketzuständigkeiten

| Komponentenkennungen | Debian-Pakete | Zuständigkeit |
|---|---|---|
| `core` | `offlinewerk` | Plattform, Einrichtung, Datenträger, Tresor, Updates, geschützte Hilfsprogramme, Systemgestaltung und alle Offline-Anleitungen |
| `dashboard` | `offlinewerk-app-dashboard` | HTML, CSS und JavaScript der gemeinsamen Zentrale |
| `files`, `knowledge`, `maps`, `media`, `cloud` | `offlinewerk-app-<id>` | Feste Anwendungseinstiege, anwendungsspezifische Oberflächen und native Starter |
| `preparedness`, `outdoors`, `repair`, `first-aid` | `offlinewerk-app-<id>` | Getrennte Einstiege für Anleitungs-Apps; medizinische Inhalte benötigen weiterhin eine unabhängige Prüfung |
| `content`, `library`, `cloud-sync`, `photo-import`, `guides`, `scene3d` | `offlinewerk-connector-<id>` | Gemeinsame Engines für Inhalte, Dateien/Medien, rclone, Takeout, Anleitungen und lokales Three.js |

Gemeinsame Engines besitzen ihren Code jeweils genau einmal. Anwendungseinstiege registrieren bei der Engine ausschließlich ihre feste App. Ein Engine-Update kann deshalb mehrere Apps betreffen; unabhängige Versionen bedeuten keine vervielfachten Engines. Die 3D-Engine benötigt für Panoramen die Bibliotheks-Engine.

Der Kern empfiehlt den vollständigen Komponentensatz. Jedes vollständige PC-/Pi-Abbild installiert alle 17 Pakete ausdrücklich und prüft sie. Ein allein installierter Kern kann Wartung und fehlende Komponenten anzeigen, bildet aber keinen vollständigen Offline-Stack.

## Bauen und prüfen

Verwende eine Debian-13-Bauumgebung mit `python3`, `python3-markdown`, `python3-cryptography`, `dpkg-dev`, `git` und `xz-utils`. Der Paketbau benötigt weder root noch Netzwerk.

```bash
bash scripts/build-deb.sh /srv/offlinewerk/packages-0.2.0
python3 scripts/build-components.py --help
dpkg-deb --field /srv/offlinewerk/packages-0.2.0/offlinewerk-app-media_0.2.0_all.deb
```

Das Ausgabeverzeichnis muss neu oder leer sein. Es erhält alle `.deb`-Dateien, `packages.json`, `source-inputs.json` und `offlinewerk-components-source.tar.xz`. Fehlende erforderliche M6-/M7-/M8-Dateien lassen den vollständigen Bau scheitern; eine fehlende App erhält kein erfolgreich gebautes Platzhalterpaket.

Jede installierte Komponente besitzt eine root-eigene Datei `/usr/share/offlinewerk/components/<id>.json` mit Paket/Version, Kompatibilität, Abhängigkeiten, Quellstand und Hashes ihrer installierten Dateien. Das sind beschreibende Metadaten; beschreibbare HDD-Manifeste dürfen keine ausführbaren Pfade liefern. Jedes Paket enthält seinen Lizenzhinweis. Das Three.js-Paket enthält zusätzlich den MIT-Hinweis des Herstellers und die festgelegte Herkunft.

Installierte Anleitungen werden unter `/usr/share/offlinewerk/guide/*.html` mit einem Index in `guide-index.json` gerendert. Zum Lesen werden weder Markdown-Laufzeit noch CDN oder Netzwerk benötigt. Technische Quellverweise erscheinen als maskierter HTML-Text, nicht als Routen zum Ausführen oder beliebigen Ausliefern von Dateien.

## Eine Anwendung aktualisieren

Ändere Version und Implementierung dieser Komponente im versionierten Profil/Quellcode, baue einen vollständigen neuen Paketsatz und wähle anschließend die tatsächlich geänderte Komponente für ein Bündel aus:

```bash
python3 scripts/component-catalog.py \
  --packages /srv/offlinewerk/packages-0.2.0 \
  --output /srv/offlinewerk/media-update \
  --component media --channel preview --sequence 1 --valid-days 30
python3 scripts/component-release.py sign \
  --catalog /srv/offlinewerk/media-update/catalog.unsigned.json \
  --private /secure/offlinewerk-release-key.pem \
  --output /srv/offlinewerk/media-update/catalog.json
```

Der Beispielpaketsatz ist 0.2.0; eine spätere App-Veröffentlichung muss ihre tatsächliche höhere Version verwenden. Wähle eine Sequenznummer oberhalb der bisher auf diesem Kanal angenommenen Kataloge. Der erste Befehl nutzt tatsächliche Pakethashes und erstellt ein **unsigniertes** Bündel; er aktiviert oder veröffentlicht nichts. Der zweite benötigt deinen vorhandenen berechtigten privaten Schlüssel. Ein Produktionsschlüssel wird weder mitgeliefert noch vom Build angefordert.

Ohne `--component` wird der gesamte Satz in Abhängigkeitsreihenfolge vorbereitet. Ein Teilbündel setzt seine deklarierten Abhängigkeiten als bereits installiert voraus. Das Katalogwerkzeug übersetzt die beschreibenden installierten Bereiche in die numerischen Bereichspaare von M3 und führt dessen tatsächliche Kompatibilitätsprüfungen aus. Der Updater prüft Signaturrollen, Ablaufzeit, Sequenz, Versionen, Abhängigkeiten und Schemas erneut, sichert Datenbanken und übergibt die Codeinstallation an das feste privilegierte Hilfsprogramm. Siehe [Komponentenadministration](COMPONENT_UPDATES.de.md).

Das monolithische Paket aus 0.1.x muss zunächst auf den vollständigen 0.2.0-Satz wechseln. Getrennte Pakete deklarieren `Breaks/Replaces: offlinewerk (<< 0.2.0)` und passende Kern-/Engine-Abhängigkeiten. Der Kern hängt nicht zwingend von Apps ab; so entsteht kein Abhängigkeitszyklus. Die Quell-/Paketprüfung ersetzt keinen tatsächlichen Installations-, Upgrade- und Entfernungstest in einer Debian-VM.

## Aufrufer für PC und Pi

`prepare-live.sh` bindet alle Pakete und den genauen eigenen Quellstand ein. Der Pi-Builder akzeptiert mit `--packages DIR` das vollständige Ausgabeverzeichnis; die veraltete Form mit einem einzelnen `--deb` wird abgewiesen. Beide Builder prüfen installierte Komponentenbytes und genaue dpkg-Identitäten mit `component-inventory.py`. Der Downloadexport enthält jede Komponenten-`.deb` unter `packages/`.

Die Image-Metadaten enthalten `components.json`, `component-packages.json`, `component-source-inputs.json`, `memory-policy.json` und `source-closure.json`. Freigabenachweise binden diese an die genauen Image-, Quellen- und Paketbytes.

## Speicherrichtlinie im Image

Das Kernpaket enthält Vorlagen unter `/usr/share/offlinewerk/image-policy`; eine Paketinstallation wendet sie **nicht** auf einen bestehenden Rechner an. PC-live-build-Hook und Pi-nspawn-Anpassung rufen `apply-memory-policy.py` ausschließlich innerhalb einer geprüften Image-Grenze auf.

Die Richtlinie richtet zram ohne Writeback ein, deaktiviert persistente Swap-Einträge in der fstab des verwerfbaren Images, schaltet Ruhezustand/Resume und die Verarbeitung von Absturzabbildern ab und maskiert bekannte Disk-Swap-Dienste. Der PC-Livestart verwendet zusätzlich `noswap noresume`. Dazu kommen Core-Grenzen für System und Nutzer sowie ein nur verwerfender Kernel-Core-Handler. Paketierte Dienste nutzen `LimitCORE=0`; direkte CLI-Aufrufe härten ihre Prozessgrenzen.

Der Installer kann neue Swap-/Resume-Einstellungen im Zielsystem anlegen. Die Laufzeitprüfung liest den laufenden Kernel, aktive Auslagerung, geprüften zram-Backing-Status, fstab, wirksame systemd-Drop-ins und Prozessgrenzen. Sie sperrt private Vorgänge, bis der installierte Rechner die Prüfung besteht. Weder Konfigurationsnachweis noch Bautests gelten als Laufzeitabnahme. Siehe [Speicheranleitung](../MEMORY_POLICY.de.md) und [Quellannahme](SOURCE_INTAKE.de.md).

Der Prüfer für Freigabenachweise verlangt weiterhin tatsächliche Nachweise für Zielgeräte, Start, Offline-Betrieb, Wiederherstellung, erneute Datenträgeranbindung, Speicher und Review. Der Builder bleibt ein Entwicklungsvorschau-Exporter mit `public_release_ready: false`.

## Quelle

[Debian Policy: Paketabhängigkeiten, Dateiersatz und Breaks](https://www.debian.org/doc/debian-policy/ch-relationships.html)
