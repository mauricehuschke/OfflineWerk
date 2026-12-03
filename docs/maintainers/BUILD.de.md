# OfflineWerk-Abbilder bauen und bereitstellen

[English](BUILD.md) | Deutsch

Diese Anleitung ist für die Pflege und Veröffentlichung der Distribution. Die
Anleitung für Anwender steht in [Installation](../INSTALL.de.md).

Eine vorbereitete Debian-Buildumgebung für Docker auf Linux und für Docker
Desktop mit WSL 2 beschreibt [Bauen mit Docker](DOCKER_BUILD.de.md).

Der [Plan zum Plattformausbau](PLATFORM_PLAN.de.md) beschreibt vorgeschlagene
Anwendungen, unabhängige Updates, Festplattenvorbereitung sowie Inhalts- und
Cloud-Integration. Er ist ein künftiger Entwurf und ändert weder die verfügbaren
Funktionen noch den in dieser Bauanleitung beschriebenen Veröffentlichungsstand.

Der Abbildbau wendet das [OfflineWerk-OS-Erscheinungsbild](BRANDING.de.md) mit
Standardhintergrund und Anmeldegestaltung an und erhält die Kennungen der
Debian-basierten Grundlage. Die Installation des Anwendungspakets auf einem
vorhandenen Desktop wendet diese Abbildeinstellungen nicht an. Die
[Hardware-Abnahmematrix](HARDWARE_ACCEPTANCE.de.md) enthält ungeprüfte Kandidaten;
der [Plattform-Nachfolgevertrag](PLATFORM_CONTRACT.de.md) verzeichnet die ausdrücklich implementierten Vorschaufunktionen.

## Ein Einstieg, zwei Geräteklassen

`scripts/build-distribution.sh` erzeugt aus dem aktuellen Projektstand ein
installierbares Abbild und einen dazugehörigen Downloadordner. Der aktuelle Stand
ist eine Entwicklungsversion: Ein erfolgreicher Build belegt noch keine
Hardwarekompatibilität, erfolgreiche Installation oder vollständige Offline-Nutzung.

| Ziel | Buildhost | Ergebnis | Basis |
| --- | --- | --- | --- |
| `pc-amd64` | Debian 13, amd64 | Hybrid-ISO für Intel-/AMD-PCs, BIOS und UEFI | Debian 13 / trixie |
| `raspberrypi-arm64` | Debian 13, arm64, nativ | `.img.xz` für Raspberry Pi 4 B und 5 | Raspberry Pi OS 13 / trixie, Debian-basiert |

Die Ziele verwenden bewusst verschiedene Bootpfade. Das Pi-Abbild ist kein
allgemeines ARM-Installationsmedium. Es gibt keinen freigegebenen Cross-Build,
kein 32-Bit-Abbild und keine Zusage für Apple Silicon oder beliebige ARM-Boards.
Die Pi-Basis und ihre Prüfsumme stehen in `profiles/raspberrypi*.json`; die
Einzelheiten beschreibt [Raspberry Pi](RASPBERRY_PI.de.md).

## Voraussetzungen

Verwende eine eigene Debian-13-Buildumgebung mit mindestens 100 GiB freiem Platz
für Arbeitsverzeichnis und Ausgaben, besser 150–200 GiB. Während des Builds
werden Betriebssystempakete, Quellen, CoMaps und dessen Runtimes heruntergeladen.
Der Build braucht root für chroot und Mounts. Er installiert kein System auf
physische Datenträger und akzeptiert keine Zielgeräte wie `/dev/sda`.

Python 3 und Bash müssen bereits vorhanden sein. Mit `--install-build-deps`
installiert das Skript die weiteren Buildwerkzeuge über APT in der Buildumgebung.
Deren Paketquellen müssen `trixie`, `trixie-updates` und `trixie-security` mit den
benötigten Firmware-Komponenten anbieten. Signaturprüfungen bleiben aktiv.

## Bauen

Ein Plan ist ohne root und ohne Netzwerk abrufbar; er schreibt keine Dateien:

```bash
./scripts/build-distribution.sh --target pc-amd64 --plan
```

PC-ISO auf dem amd64-Buildhost:

```bash
sudo ./scripts/build-distribution.sh \
  --target pc-amd64 \
  --workdir /srv/offlinewerk/pc-build \
  --output /srv/offlinewerk/pc-download \
  --install-build-deps
```

Pi-Abbild auf dem arm64-Buildhost:

```bash
sudo ./scripts/build-distribution.sh \
  --target raspberrypi-arm64 \
  --workdir /srv/offlinewerk/pi-build \
  --output /srv/offlinewerk/pi-download \
  --install-build-deps
```

Arbeits- und Ausgabeordner müssen neu oder leer sein und dürfen nicht ineinander
liegen. Vorhandene Builds werden nicht automatisch gelöscht. Für einen weiteren
Build neue Verzeichnisnamen wählen. Ein fehlgeschlagener Build behält seine
Protokolle und den Marker `.offlinewerk-build-in-progress`; diese Ausgabe noch
nicht als fertigen Download veröffentlichen.

Optional signiert `--signing-key FINGERPRINT` die erzeugte `SHA256SUMS` mit einem
bereits eingerichteten GPG-Schlüssel. Private Schlüssel gehören weder ins Repo
noch ins Abbild. Eine allein veröffentlichte Prüfsumme schützt vor beschädigten
Downloads; für die Herkunftsprüfung muss der Signaturschlüssel über einen
vertrauenswürdigen Weg bekannt sein.

## Öffentliche Update-Richtlinie des Herausgebers einbetten

Führe die einmalige Signiereinrichtung unter [Updates veröffentlichen](PUBLISHING.de.md)
aus und gib ausschließlich deren unabhängig geprüfte öffentliche Richtlinie an
den Image-Builder weiter:

```bash
sudo bash scripts/build-distribution.sh --target pc-amd64 \
  --workdir /srv/offlinewerk/work-pc --output /srv/offlinewerk/download-pc \
  --update-trust /srv/offlinewerk/publisher-public.json
```

Dieselbe Option `--update-trust` wird für `raspberrypi-arm64` und vom direkten
Pi-Builder unterstützt. `prepare-live.sh BUILD_DIR PUBLIC_POLICY` akzeptiert den
öffentlichen Input als optionales zweites Argument. Ein privater Signierschlüssel
gehört weder in ein Abbild noch in dessen Quellarchiv. Der Image-Hook prüft die
Richtlinie, installiert sie als administratorverwaltete Konfigurationsdatei und
hält öffentliche Schlüsselkennungen und Hash in `metadata/update-trust.json`
fest. Das Komponentenverzeichnis erfasst diese eine geprüfte
Konfigurationsabweichung; die genauen Prüfungen der Codedateien bleiben bestehen.

Ohne ausgewählte, nichtleere öffentliche Richtlinie bleibt ein Entwicklungsimage
für Komponentenupdates ausdrücklich nicht eingerichtet. Das ist in
`release.json` und der Oberfläche sichtbar. Gewöhnliche `.deb`-Updates erhalten
die vom Administrator eingetragene Richtlinie. Die [Wartungsanleitung](../MAINTENANCE.de.md)
beschreibt den UI-Ablauf; neue Imagebauten und Updates bestehender Installationen
sind getrennte Vorgänge.

## Was im Abbild enthalten ist

Der Build friert den aktuellen Quellbaum ein, einschließlich lokaler Änderungen.
Alle folgenden Schritte verwenden diesen Snapshot. Erfasst werden eigene
Programme, statische Oberfläche, Assistent, Kataloge, Architekturprofile,
Startskripte, Desktop-Einträge und Benutzer-Services. Persönliche Dateien,
Zugangsdaten, `.git`, lokale Ausgaben und Datensammlungen gehören nicht zu diesem
Snapshot. `metadata/source-inputs.json` enthält Commitbezug, Änderungsstatus und
Prüfsummen der tatsächlich erfassten Dateien.

Der gemeinsame Desktop enthält Xfce, Firefox ESR, LibreOffice, Kiwix, rclone,
QMapShack und die Hilfsprogramme der Paketliste. CoMaps wird bereits im Image-
Chroot aus den festgelegten signierten Flathub-Commits installiert. Ein fehlendes
oder abweichendes Runtime-Deployment bricht den Build ab. Es gibt keinen
nachträglichen manuellen CoMaps-Installationsschritt für den Endanwender.

Auf PCs kopiert der Debian-Live-Installer das vorbereitete Live-Dateisystem auf
die Systemplatte. Benutzer und Kennwort werden im Installer angelegt. Beim Pi
richtet der lokale Erststart den persönlichen Benutzer ein. Der Assistent öffnet
sich nach der Desktop-Anmeldung. Eine Laufwerksverwaltung lässt sich aus dem
Assistenten öffnen; Änderungen an Datenträgern bestätigt der Benutzer dort.

Karten, Wissensarchive und Cloud-Dateien werden nach der Installation auf die
externe Datenplatte geladen. Das Installationsabbild selbst ist deshalb noch
kein vollständig befülltes Welt- und Wissensarchiv. Ohne Internet funktioniert
der fertig befüllte Bestand, nicht ein noch ausstehender Download.

## Eigene Änderungen einbauen

- Anwendung und Assistent: `src/offlinewerk/`.
- Desktopmenü, Sitzungsstart und Jobs: `packaging/`.
- PC-Programmpakete: `live/config/package-lists/offlinewerk.list.chroot`.
- Systemdateien für das PC-Abbild: `live/config/includes.chroot/`.
- Pi-spezifische Pakete und Bootkonfiguration: Pi-Profil und Pi-Buildskript.
- Voreingestellte Wissensquellen: `catalogs/`.
- Freigegebene CoMaps-Versionen je Architektur: `profiles/comaps-amd64.json` und
  `profiles/comaps-arm64.json`.

Keine beliebigen Installationsskripte aus dem Netz beim Anwender-Erststart
nachladen. Neue Pakete und Runtime-Versionen gehören in einen überprüften Build.
Die bewusst getrennte Inhaltsaktualisierung tauscht keine Systemprogramme aus.

## Der Downloadordner

Ein erfolgreicher Lauf erzeugt das echte ISO beziehungsweise Pi-Abbild und:

| Datei / Ordner | Zweck |
| --- | --- |
| `index.html` | Englische Standard-Downloadseite ohne CDN oder Webframework |
| `index.de.html` | Deutsche Fassung der Downloadseite |
| `SHA256SUMS` | SHA-256 aller bereitgestellten Dateien |
| `SHA256SUMS.asc` | Optionale Signatur der Prüfsummen |
| `release.json` | Version, Architektur, Modellumfang, Größe, Herkunft und Prüfstatus |
| `guide/` | Englische und deutsche Anwenderanleitungen als HTML und Markdown |
| `metadata/` | Paketbestand, Runtime-Nachweis und Build-Eingaben |
| `sources/` | Eigene Quellen und eingesammelte Betriebssystemquellen |
| `packages/` | Alle 18 unabhängig versionierten Debian-Komponentenpakete |
| `SOURCES.md`, `SOURCES.de.md` | Lizenz- und Quellenstatus auf Englisch und Deutsch |

`metadata/branding.json` protokolliert Abbildeinstellungen und Ressourcenhashes,
keine visuelle oder Startabnahme. Der Export verlangt einen Nachweis, der zu Ziel,
Paketversion und enthaltenen Gestaltungsquellen passt. Die exportierten Hardware-
und Nachfolgevertragsdeklarationen behalten ihren ungeprüften beziehungsweise
schrittweisen Umsetzungsstand. Das PC-Quellarchiv heißt `offlinewerk-source.tar.xz` und verwendet
das Präfix `offlinewerk/`.

Nach den unten genannten Prüfungen kann der gesamte Ausgabeordner unverändert
auf einen statischen HTTPS-Webserver kopiert werden. Kein Node.js-, Python- oder
PHP-Backend wird dafür benötigt. Das Skript meldet sich an keiner Webseite an und
veröffentlicht keine Dateien automatisch. Ein Download ist ein Betriebssystem-
abbild, nicht GitHubs automatisch erzeugtes ZIP des Quellcodes.

## Quellen und Veröffentlichung

`collect-apt-sources.py` sammelt die exakten Quellen der tatsächlich installierten
APT-Pakete und deren Copyright-Hinweise. Ein fehlendes Quellpaket gleicher Version
führt zum Abbruch. Die 18 ausdrücklich deklarierten OfflineWerk-Pakete sind an
ihren genauen mitgelieferten Komponenten-Quellstand gebunden. Bei PCs läuft die zusätzliche
Sammlung nach Fertigstellung des ISO und vergrößert daher das installierte System
nicht. Die von live-build erzeugten Quellarchive werden zusätzlich aufbewahrt.

**Freigabevoraussetzung:** Die korrespondierenden Quellen jedes enthaltenen
Flatpak-App-/Runtime-Commits und des festgelegten Three.js-Archivs müssen
bereitgestellt und geprüft werden. Die [Quellannahme](SOURCE_INTAKE.de.md)
bietet einen ausführbaren Weg zum Sammeln, Prüfen und Einbinden über
`--runtime-sources`. Ohne diese Artefakte enthält `metadata/source-closure.json`
ausdrückliche Sperrgründe. Manifeste, Versionslisten und URLs allein schließen
sie nicht. Der Exporter erzeugt stets eine Entwicklungsvorschau; vertrauenswürdige
Freigabenachweise müssen zusätzlich finales Image, Komponentenpakete,
Quellartefakte und tatsächliche Hardwareprüfungen binden.

Die [Komponentenpaketanleitung](COMPONENT_PACKAGES.de.md) erklärt getrennte
Versionen, signierte Updatebündel, installierte HTML-Anleitungen und die
ausschließlich im Image eingerichtete Speicherrichtlinie. Konfigurationsnachweise
belegen keinen sicheren installierten Rechner: Nach der Installation muss dessen
Laufzeitprüfung ohne persistentes Swap, Resume-Ziel oder Verarbeitung von
Absturzabbildern bestehen.

Vor einer stabilen Veröffentlichung müssen genau die angebotenen Binärabbilder
gebootet und installiert werden: PC mit BIOS/UEFI, Pi auf jedem zugesagten Modell,
Desktop-Erststart, Datenträgerbindung, Kartenöffnung, Suche/Route, Wissenssuche und
Cloud-Dateien nach Kaltstart ohne Internet. Secure Boot ist konfiguriert, aber ohne
praktischen Test nicht zugesagt. Prüfungen, Zielhardware und Image-Prüfsumme
gehören gemeinsam in den Release-Nachweis. Die Quelltests ersetzen diese Prüfung
nicht. Eine Garantie für jeden Laptop oder vollständige Kartendaten existiert
nicht.

## Entwicklungsprüfungen

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-build.sh
bash scripts/build-deb.sh dist/package-check
```

Verwende ein neues oder leeres Paketausgabeverzeichnis. Der vollständige
Paketsatz kann ohne root und Netzwerk gebaut werden; für denselben Quellbaum
wird die Bytegleichheit jedes Pakets geprüft. Für die vollständigen Abbilder wird keine
Bit-Reproduzierbarkeit behauptet: Die signierten Trixie-Paketquellen können neue
Sicherheits- und Punktversionen enthalten. Ein strikt wiederholbarer Release
benötigt zusätzlich archivierte Paketstände und einen gepflegten APT-Snapshot.
Die vorhandene GitHub-Actions-Prüfung führt Quell- und Pakettests aus; sie baut
kein vollständiges Installationsabbild.

## Primärquellen

- [Debian Live Manual: Installer und Anpassungen](https://live-team.pages.debian.net/live-manual/html/live-manual.en.html)
- [Debian-Pi-Abbilder und Modellgrenzen](https://raspi.debian.net/)
- [Raspberry Pi OS und Paketquellen](https://www.raspberrypi.com/documentation/computers/os.html)
- [Flathub: Nachbauen aus Quellen](https://docs.flathub.org/docs/for-users/rebuilding)
