# PrepBerlin bauen

## Stand und Aussagegrenzen

Die Quellen liefern ein Debian-Paket und eine echte `live-build`-Konfiguration für
Debian 13 (`trixie`), `amd64`, Xfce. Das Betriebssystem stammt aus den signierten
Debian-Paketquellen. OfflineWerk ist die eigene Verwaltungs- und Integrationsschicht.
Es wird kein eigener Kernel gepflegt und kein vollständiger Debian-Quellcodefork angelegt.

Version 0.1.0 ist eine **Entwicklungsvorschau**. Ein erzeugtes `.deb` oder ein grüner
Python-Test ist keine ISO-, Boot-, Installations-, Karteninhalts- oder X270-Abnahme.
Die vollständigen Datensammlungen werden nicht in den Quellcode oder ins kleine
Anwendungspaket eingebettet; sie werden nach Auswahl auf die externe HDD geladen.

## 1. Anwendungspaket ohne root bauen

Voraussetzungen: Python 3.11 oder neuer, Bash und `dpkg-deb` mit
`--root-owner-group` (Debian 13 erfüllt das).

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-build.sh
bash scripts/build-deb.sh dist
```

Das Ergebnis ist `dist/offlinewerk_0.1.0_all.deb`. Der Befehl installiert nichts
auf dem Buildhost und benötigt kein Netzwerk. Er enthält die aktuelle Anwendung,
statische lokale Oberfläche, deklarative Kataloge, User-Units und Startdateien.
Die Paketversion wird aus `src/offlinewerk/__init__.py` gelesen.
Das konkrete CoMaps-Runtimeprofil und sein manueller Installer sind enthalten;
die externen Flatpak-App-/Runtime-Nutzlasten sind es nicht. Der Desktop-Kartenstack
verwendet dafür die ausdrücklich beschriebene Flathub-Ausnahme in `COMAPS.md`.

Für identische Eingaben verwendet das Paket einen festen `SOURCE_DATE_EPOCH`;
ein Test vergleicht zwei Builds desselben Quellbaums byteweise. Das ist eine
Aussage über dieses Anwendungspaket, **nicht über das ganze Debian-ISO**.

## 2. ISO in eigener Debian-13-Build-VM bauen

Empfehlung: separate amd64-VM mit Debian 13, mindestens 8 GB RAM, 2–4 CPUs und
80–100 GB freiem Arbeitsdatenträger. Die interne 128-GB-SSD des X270 soll das
fertige System tragen und ist nicht der bevorzugte Ort für wiederholte ISO-Builds.
Der Build benötigt root für chroot-/Mount-Arbeiten. Er darf nicht neben einem
produktiven Betriebssystem in dessen Wurzelverzeichnis erfolgen.

In der **Build-VM**:

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends \
  live-build debootstrap xorriso squashfs-tools \
  isolinux syslinux-common grub-pc-bin grub-efi-amd64-bin \
  mtools dosfstools ca-certificates debian-archive-keyring \
  python3 dpkg-dev xz-utils git
```

Die Paketquellen der VM müssen `trixie`, `trixie-updates` und `trixie-security`
mit `main non-free-firmware` enthalten. Keine fremden Pakete, `testing` oder
Backports. Danach kann die Paketnamensauflösung vorab geprüft werden:

```bash
python3 scripts/verify-package-list.py
bash scripts/prepare-live.sh build/live-0.1.0
sudo bash scripts/build-iso.sh build/live-0.1.0
```

`prepare-live.sh` akzeptiert ausschließlich ein leeres Ziel. Es löscht keine
vorhandenen Builds und keine Benutzerdateien. Es kopiert die Live-Konfiguration
und baut die eigene Anwendung als lokales `.deb` in `config/packages.chroot`.
Der zugehörige eigene Quellbaum liegt zusätzlich im ISO unter
`sources/prepBerlin-source.tar.xz`; Konfiguration, Startdateien und Tests sind
enthalten, persönliche Daten und Buildverzeichnisse nicht.
`build-iso.sh` prüft Host, Architektur, Werkzeuge, Platz und Buildmarker. Der
eigentliche Build ist `lb config` gefolgt von `lb build`.

Ergebnisse im Buildverzeichnis:

- Hybrid-ISO und ein von live-build erstelltes Debian-Quellarchiv.
- `SHA256SUMS`, `build-toolchain.tsv`, `build-inputs.sha256`.
- `configure.log`, `build.log` und live-build-Paketlisten.
- Im installierten System: `/usr/share/offlinewerk/build/packages.tsv`.

Die Konfiguration aktiviert signierte Debian-Bootkomponenten für UEFI und auch
einen Legacy-Bootpfad. **Secure Boot und beide Startwege müssen praktisch getestet
werden.** Eine Konfigurationsoption ist kein Nachweis funktionierenden Secure Boots.

## 3. Was »reproduzierbar« hier bedeutet

Der Buildablauf und die Konfiguration sind versionierbar. Der Codename ist fest
auf `trixie` gesetzt; das Label `stable` wird nicht als bewegliches Ziel benutzt.
Debian kann innerhalb von `trixie` neue Sicherheits- und Punktversionen liefern.
Darum sind zwei ISO-Builds zu verschiedenen Tagen nicht automatisch identisch.

Für einen freigegebenen Release zusätzlich erforderlich:

1. Verwendeten Quellcommit, Toolchain, Paketversionen und Paketprüfsummen sichern.
2. Signierte Repository-Metadaten und die benötigten Binär-/Quellpakete archivieren.
3. Einen festen APT-Snapshot beziehungsweise lokalen Release-Spiegel konfigurieren.
4. Neu bauen und Unterschiede untersuchen; danach das resultierende ISO separat
   signieren und seine Prüfsumme veröffentlichen.

Dieser Schritt ist noch **kein vorhandener signierter OfflineWerk-Releasekanal**.
APT-Signaturen und Zertifikatsprüfung werden dafür nicht global abgeschaltet.
Bei einer Weitergabe sind Debian-Paketlizenzen, Quellbereitstellung sowie die
Lizenzen der separat gewählten Karten- und Wissensdaten zu beachten.
Das automatisch angeforderte Debian-Quellarchiv muss auf Vollständigkeit geprüft
werden. Eine von live-build gegebenenfalls erzeugte `missing-source.txt` ist kein
erfolgreicher Quellnachweis. Das lokale Paket `offlinewerk` kommt aus dem separat
mitgelieferten Projektquellarchiv und nicht aus dem Debian-Spiegel; bei jedem
anderen fehlenden Quellpaket muss die passende Paketversion vor einer Weitergabe
nachgeliefert werden. Der vollständige ISO-/Quellarchivlauf ist noch nicht geprüft.

## 4. Geplante Systemupdates

Das Live-Profil konfiguriert nur Debian-Sicherheitsupdates automatisch, nur bei
Netzbetrieb und ohne automatischen Neustart. Reguläre Paketaktualisierungen
erfolgen geplant. Ein Distributionswechsel gehört nicht in die Inhaltsautomatik.
CoMaps/Flatpak-Laufzeiten werden separat festgeschrieben und bewusst gepflegt;
der monatliche Weltkartenjob verändert ausschließlich Kartendaten.

```bash
sudo apt-get update
bash scripts/plan-os-updates.sh
```

Die Simulation installiert nichts. Die anschließende Anwendung erfolgt bewusst
mit `sudo apt-get --with-new-pkgs upgrade`. Vorher die Wiederherstellung sichern,
danach Neustart und Offline-Abnahme. Es gibt in dieser Version **kein atomisches
A/B-Systemupdate und keinen garantierten Betriebssystem-Rollback**. Der
Inhalts-Rollback ist davon unabhängig.

## 5. Freigabeschritte

- Frisch installiertes `.deb`: Einrichten, Upgrade, Entfernung ohne HDD-Löschung.
- ISO-Boot in UEFI und Legacy; Installation auf leere virtuelle SSD.
- Erststart mit HDD, ohne HDD, mit falscher HDD und mit gesperrtem LUKS-Datenträger.
- Tatsächlicher ZIM-Download, Integritätsprüfung, Lesen und Suche ohne Netzwerk.
- Tatsächliches Kartenpaket öffnen; gewünschte Regionen, Zoomstufen und
  gegebenenfalls Routing gesondert abnehmen.
- Cloud-Export mit repräsentativen Dateien; Dateiöffnung und ältere Fassung testen.
- Abbruch von Download, fehlender Platz und Neustart während Aktualisierung.
- X270: WLAN, Ethernet, USB-HDD, Akku, Suspend/Resume und Kaltstart ohne Internet.

Die vorbereitete GitHub-Actions-Datei wird nur manuell über `workflow_dispatch`
gestartet und baut kein ISO. Ein Workflow wird durch das Vorhandensein der Datei
nicht als ausgeführt oder erfolgreich betrachtet.

## Primärquellen

- [Debian Live Manual: Werkzeuge](https://live-team.pages.debian.net/live-manual/html/live-manual/overview-of-tools.en.html)
- [Debian Live Manual: Pakete und lokale Pakete](https://live-team.pages.debian.net/live-manual/html/live-manual/customizing-package-installation.en.html)
- [Debian 13: lb_config](https://manpages.debian.org/trixie/live-build/lb_config.1.en.html)
- [Debian 13: Kiwix tools](https://packages.debian.org/trixie/kiwix-tools)
- [Debian 13: ZIM tools](https://packages.debian.org/trixie/zim-tools)
- [Debian 13: QMapShack](https://packages.debian.org/trixie/qmapshack)
- [Debian 13: rclone](https://packages.debian.org/trixie/rclone)
- [Debian 13: Firmware](https://packages.debian.org/search?arch=amd64&keywords=firmware&suite=trixie)

Recherche: 1. Dezember 2026. Paketversionen werden beim tatsächlichen Build erneut
gegen die signierten Debian-Quellen aufgelöst und protokolliert.
