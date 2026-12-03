# OfflineWerk: Raspberry-Pi-Abbild bauen

[English](RASPBERRY_PI.md) | Deutsch

Das Ziel `raspberrypi-arm64` erzeugt ein vollständiges, komprimiertes
Datenträgerabbild für **Raspberry Pi 4 Model B und Raspberry Pi 5**. Es enthält
Xfce, OfflineWerk, Kiwix, die Datei-/Cloud-Werkzeuge, QMapShack und die im
arm64-Profil festgelegte CoMaps-App einschließlich ihrer Flatpak-Runtimes.
Programme liegen auf dem Systemmedium; die registrierte externe ext4-HDD bleibt
der Speicher für Wissensarchive, Weltkarten und persönliche Dateien.

**Abnahmestand:** Das Buildrezept, seine Eingabeprüfungen, die
Erstbenutzereinrichtung und die Paket-/Quellnachweise sind implementiert und
lokal ohne privilegierte Imageoperationen getestet. In dieser Arbeitsumgebung
wurde **kein Pi-Abbild gebaut oder gebootet**. Die beiden Modelle sind eine
konkrete Zielmatrix, keine bereits erfolgte Hardwarefreigabe. Ein erfolgreicher
Build erzeugt einen echten `.img.xz`-Datenträger und kennzeichnet die weiterhin
offene Boot-/Hardwareabnahme in `image-result.json`.

## Boardbasis und feste Eingaben

Das Boardprofil steht in `profiles/raspberrypi-arm64.json`. Es verwendet das
offizielle **Raspberry Pi OS Lite 64-bit vom 30. November 2026**, basierend auf
Debian 13/Trixie. Der vollständige Archivpfad und sein SHA256 sind festgelegt:

```text
https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.img.xz
a1237f5d966949f753d3aa645f3470beeabe7a392e647e6479b50aae33ed809d
```

Der Hash wurde gegen die offizielle HTTPS-Downloadseite und die zugehörige
kleine `.sha256`-Datei geprüft. Es wird keine zusätzlich geprüfte separate
Herstellersignatur des Basisabbilds behauptet. Der Builder überprüft den Hash
erneut **vor** Entpacken, Partitionserweiterung und Paketinstallation. Ein
falscher Download wird abgelehnt.

Die offizielle `.info`-Datei nennt pi-gen-Revision
`af8df1c0e183ad3cdf015efa2be0c874f5b07edf`. Die Basis enthält die Boardkernel für
`rpi-v8` und `rpi-2712` sowie `raspi-firmware`. Der Builder übernimmt die
Hersteller-Bootpartition, deren Konfiguration, Gerätedateien, APT-Schlüssel und
Erststartmechanismen. Ein vollständiges Upgrade innerhalb der festgelegten
Trixie-Quellen erfolgt beim Imagebau; der tatsächliche Paketstand wird danach
inventarisiert.

Die Partitionsvergrößerung beim echten Erststart wird durch das erhaltene
`resize`-Argument in `cmdline.txt` und den Hersteller-initramfs-Hook
`local-premount/resize_early` ausgelöst. `local-bottom/set_partuuid` vergibt
anschließend die neue Datenträgerkennung und entfernt das Argument.
`rpi-resize.service` fordert in `sysinit.target` den Dienst
`systemd-growfs-root.service` an und läuft nach dessen Abschluss sowie
`systemd-remount-fs.service`. Das funktioniert unabhängig vom hier deaktivierten
cloud-init. Der Builder prüft die Hooks und den Aktivierungslink; die erhaltene
MBR-Kennung und der Hersteller-Bootcode dürfen bei der vorherigen
Dateivergrößerung nicht verändert worden sein.

Diese Boardbasis ist eine ausdrückliche Ergänzung zu Debian. Die aktuelle
Debian-Raspberry-Pi-Dokumentation unterstützt Pi 5 erst mit Forky/Sid. Das
Pi-5-Ziel würde deshalb mit einer ausschließlich unveränderten
Debian-13-Boardbasis seine Voraussetzung nicht erfüllen. Es werden für dieses
Abbild keine Testing-/Sid-Quellen ergänzt. Raspberry-Pi-eigene Pakete können
Versionsbezeichnungen mit `rpt` oder `bpo` tragen; das ist kein zusätzlich
eingetragenes Debian-Backports-Repository.

CoMaps ist ebenfalls eine dokumentierte Ausnahme von den Debian-Paketquellen:
Das zum Debian-Ziel `arm64` gehörende Profil
`profiles/comaps-arm64.json` pinnt die Flathub-Architektur `aarch64`, den App-Commit
und alle erforderlichen Runtime-Commits. Der gemeinsame Installer prüft
offizielle Herkunft, Signaturen, installierte Commits und Kartenkompatibilität.
Es gibt keinen Image-Build-Schalter zum stillen Weglassen dieser Laufzeiten.

## Buildhost und Speicher

Erforderlich ist ein **nativer arm64-Host** mit Debian 13 oder Raspberry Pi OS
Trixie, root-Rechten und einem Kernel mit Loopgeräten und Mount-Namespaces. Ein
Pi 5 mit genügend Arbeitsspeicher und SSD kann dafür dienen; ein geeigneter
arm64-Buildserver ist angenehmer. Ein amd64-Host mit QEMU-/binfmt-Emulation ist
für dieses Rezept bewusst nicht freigegeben.

Installiere die Buildwerkzeuge auf diesem dafür vorgesehenen Host:

```bash
sudo apt-get update
sudo apt-get install --yes python3 curl xz-utils util-linux fdisk e2fsprogs \
  systemd-container dpkg tar ca-certificates
```

Der Builder prüft `curl`, `xz`, `losetup`, `sfdisk`, `e2fsck`, `resize2fs`,
`mount`, `umount`, `systemd-nspawn`, `dpkg-deb`, `dpkg`, `tar`, `unshare` und
`findmnt`. Er verlangt mindestens **80 GiB freien Arbeitsraum** und **32 GiB
freien Ausgaberaum**; Quellarchive und Arbeitsabbild benötigen erheblich mehr
Platz als das spätere komprimierte Downloadartefakt. Für wiederholte Builds und
mehrere aufbewahrte Releases entsprechend mehr vorsehen.

Arbeits- und Ausgabeordner müssen absolut, getrennt und leer sein. Symlinks in
diesen Pfaden werden abgewiesen. Das Skript akzeptiert kein Zielblockgerät und
schreibt niemals ein Abbild auf eine SD-Karte oder HDD.

## Aufruf

Der Plan funktioniert ohne root, ohne Netzwerk und ohne Imagezugriff:

```bash
./scripts/build-raspberry-pi.sh --plan
```

Baue zunächst den vollständigen OfflineWerk-Komponentensatz in ein neues
Verzeichnis. Übergebe dieses einschließlich Nachweis und Quellarchiv an den Imagebau:

```bash
./scripts/build-deb.sh /srv/offlinewerk/packages

sudo ./scripts/build-raspberry-pi.sh \
  --workdir /srv/offlinewerk/pi-work \
  --output /srv/offlinewerk/pi-output \
  --packages /srv/offlinewerk/packages
```

Alle 18 deklarierten Pakete müssen vorhanden sein und ihren erfassten Bytes entsprechen.
Die alte Form `--deb` mit einem Einzelpaket wird seit 0.2.0 abgewiesen.
Optional nimmt `--profile /absoluter/pfad/raspberrypi-arm64.json` ein anderes
bewusst überprüftes Boardprofil an. Mit
`--base-image /absoluter/pfad/zur/offiziellen.img.xz` lässt sich ein vorhandener
Basisdownload wiederverwenden; die Hashprüfung bleibt verpflichtend. Dieser
Schalter macht den gesamten Build nicht netzunabhängig: APT-Pakete,
korrespondierende Quellen, Basis-Metadaten und CoMaps-Payloads werden beim Build
weiterhin aus ihren geprüften Ursprüngen bezogen.

Der übergeordnete Distributionsbuilder kann dieses Ziel ebenfalls aufrufen.
Ein PC-ISO wird auf seinem eigenen amd64-Buildhost erstellt; der Pi-Builder ist
kein Ersatz für einen PC-Installer.

## Tatsächlicher Ablauf

1. Paketidentität, Hostarchitektur, Tools, leere Verzeichnisse und freien Platz
   prüfen; private Mount-Namespace öffnen.
2. Offizielles Basisabbild laden beziehungsweise kopieren und den festgelegten
   SHA256 vollständig prüfen.
3. Reguläre Image-Datei entpacken; das erwartete MBR-Layout mit einer
   FAT-Bootpartition und einer Linux-Rootpartition prüfen. Ausschließlich die
   Rootpartition innerhalb dieser Datei auf insgesamt 24 GiB Imagegröße
   vergrößern. Bootpartition und MBR-Kennung müssen unverändert bleiben.
4. Image über ein neu angelegtes Loopgerät mounten und in `systemd-nspawn`
   anpassen. Host-D-Bus, Host-Heimverzeichnisse und Zugangsdaten werden nicht in
   den Container eingebunden. Dienststarts werden während des Builds blockiert.
5. Feste Trixie-Quellen prüfen, Pakete aktualisieren, die explizite Pi-Paketliste
   und OfflineWerk installieren. Initramfs mit `MODULES=most` bauen, damit die
   Treiberauswahl nicht vom abweichenden Board des Buildhosts abhängt.
6. CoMaps und alle gepinnten arm64-Runtimes vollständig in
   `/var/lib/flatpak` installieren. Die Quittung enthält die tatsächlich
   installierte Architektur und Commitidentitäten. Programme werden beim ersten
   Benutzerstart nicht nachgeladen.
7. Exakte korrespondierende APT-Quellpakete und Copyright-Dateien sammeln.
   Fehlende Quellen oder Versionsabweichungen brechen den Build ab.
8. Maschinenkennung, Zufallsseed, SSH-Hostschlüssel, Cloud-Initialisierungsreste
   und mögliche Image-Konfigurationsdaten entfernen. Die neue Maschine erzeugt
   beim Erststart ihre eigene Identität. Vor Veröffentlichung dürfen weder
   gesetzte Kennwörter noch SSH-Hostschlüssel im Image stehen.
9. Bootdateien, PARTUUID, Wizardautostart und Runtimequittung prüfen; sauber
   aushängen; `.img.xz` komprimieren und mit `xz --test` prüfen. Erst danach die
   Artefaktchecksummen und den Ergebnisbeleg schreiben.

Ein abgebrochener Build hinterlässt gegebenenfalls seinen Arbeitsordner und
Teilprodukte zur Diagnose. Er erhält keinen erfolgreichen `image-result.json`.
Der nächste Build verwendet wieder leere Ordner. Das Skript entfernt weder
vorhandene Benutzerdaten noch einen fremden Arbeitsordner automatisch.

## Erster Start auf dem Raspberry Pi

Vorgesehen sind Pi 4 Model B oder Pi 5 mit mindestens **4 GiB RAM**, empfohlen
**8 GiB**. Das Systemabbild ist für eine **microSD mit mindestens 32 GB**, empfohlen
64 GB, vorgesehen. USB-/NVMe-Boot hängt zusätzlich von Bootloaderkonfiguration,
Gehäuse und Stromversorgung ab und ist nicht Bestandteil der ersten
Hardwarefreigabe. Eine externe Daten-HDD bleibt ein separates Medium; sie wird
nicht Bestandteil des SD-Abbilds.

Nach dem Schreiben des vollständigen `.img.xz` mit Raspberry Pi Imager als
eigenem Image werden **keine Imager-Zugangsdaten oder erweiterten
Initialisierungsanpassungen** eingetragen. Beim ersten Start ist lokal ein
Bildschirm mit Tastatur erforderlich:

1. Das eigene OfflineWerk-Programm auf der Konsole fragt einen neuen
   Benutzernamen ab und lässt das Kennwort mit dem regulären `passwd`-Programm
   setzen. Es gibt keinen universellen Benutzernamen und kein Standardkennwort.
2. Erst nach erfolgreicher lokaler Benutzeranlage darf LightDM starten. Die
   Konfiguration verwendet Xfce und keine automatische Anmeldung.
3. Nach der Anmeldung startet der paketierte OfflineWerk-Einrichtungsassistent
   automatisch. Die externe ext4-HDD wird dort registriert; Inhalte und Cloud-
   Zugänge werden anschließend über den normalen Assistenten eingerichtet.

Ein unterbrochener Erststart merkt sich nur den gewählten Kontonamen und setzt
dieselbe Einrichtung fort. Kennwörter werden nicht in Builddateien, Prozess-
argumenten, Image-Metadaten oder Konfigurationsvorlagen gespeichert. SSH ist
maskiert. Ein Administrator kann es nach der lokalen Einrichtung ausdrücklich
freischalten; dabei sind die eigenen neu erzeugten Hostschlüssel zu verwenden.

## Ergebnis und korrespondierende Quellen

`image-result.json` ist der Vertrag zum Distributions-/Websitepaket. Er enthält:

| Feld | Inhalt |
| --- | --- |
| `target`, `architecture`, `models` | Konkretes Pi-Ziel, `arm64`, zwei vorgesehene Modelle |
| `image` | Absoluter Pfad zur tatsächlich erzeugten `.img.xz`-Datei |
| `image_path` | Kompatibler Alias desselben Pfads |
| `image_sha256`, `image_bytes`, `raw_image_bytes` | Prüfsumme und beide Größen |
| `base_source` | Herstellerarchiv, feste Prüfsumme, Metadaten-/Quellreferenzen |
| `packages_inventory` | Tatsächlich installiertes dpkg-Inventar |
| `runtime_receipt` | Tatsächliche CoMaps-/Runtimeinstallation im Zielimage |
| `component_receipt`, `component_package_receipt`, `component_source_receipt` | Prüfung installierter Komponenten/Dateien, vollständiger Paketsatz und sein genauer Quellstand |
| `component_packages_dir`, `memory_policy_receipt` | Tatsächliche unabhängig veröffentlichbare Pakete und ausschließlich Image-bezogener Speicherkonfigurationsnachweis |
| `source_artifacts` | Separate APT- und OfflineWerk-Quellarchive |
| `source_inventory` | Exakte Quellversionen, Copyright-Dateien und SHA256-Inventar |
| `hardware_validated`, `boot_validated` | Bleiben `false`, bis separate Abnahmebelege vorliegen |

`scripts/collect-apt-sources.py` ist gemeinsam mit dem PC-Build nutzbar. Es läuft
ausdrücklich **im Build-Chroot**, nicht als Inhaltsupdater auf einem
installierten Benutzergerät:

```bash
python3 /tmp/collect-apt-sources.py \
  --output /var/tmp/offlinewerk-apt-sources --enable-sources
```

Es ergänzt `deb-src` nur zu den zugelassenen offiziellen, festen Trixie-Quellen,
erzwingt APT-Signatur-/Gültigkeitsprüfung und liest `${source:Package}` sowie
`${source:Version}` aus dpkg. Damit wird beispielsweise ein binärer
Neu-Buildsuffix `+b1` nicht fälschlich als Quellversion übernommen. Für jede
benötigte Version muss anschließend die passende `.dsc` vorhanden sein.
Fehlende Quellversionen werden nicht durch neuere Versionen ersetzt. Nur die
18 ausdrücklich deklarierten OfflineWerk-Pakete sind ausgenommen; ihr genaues
korrespondierendes Quellarchiv samt Nachweis ist dafür erforderlich. Ein Präfix
allein befreit kein unbekanntes Paket von der Quellpflicht.

`raspberrypi-apt-sources.tar.xz` umfasst auch die tatsächlich installierten
Raspberry-Pi-Kernel-/Firmware-Quellpakete und die Copyright-Nachweise der
Binärpakete. Nicht frei verfügbare Firmware-Bestandteile behalten ihre
jeweiligen Herstellerbedingungen; das eigene MIT-Projekt ändert diese nicht.
Die CoMaps-/Flatpak-Herkunft und die zugehörigen Build-/Lizenznachweise werden
zusätzlich durch die Runtimeprofile und den übergeordneten Releaseexport
geführt. Für ein öffentliches Downloadangebot müssen Image, Prüfsummen,
korrespondierende Quellen und Lizenznachweise zusammen erhalten bleiben.

Die feste Boardbasis und festen Flatpak-Commits machen die Eingaben
nachvollziehbar. APT bezieht beim Build den aktuellen signierten Stand der
festen Trixie-Suites; ohne vollständig festgelegte Repository-Snapshots,
Zeitstempel und Buildumgebung wird kein byteidentisches Image versprochen.

## Noch notwendige Abnahme

Auf **beiden** Modellen müssen mindestens Kaltstart, HDMI/Xfce, Erstbenutzeranlage,
erneute Anmeldung, Netzwerk aus/an, USB-Datenträgerverlust, Reboot ohne HDD,
Kiwix, Office, CoMaps-Grafik und Offline-Routenplanung geprüft werden. Der Test
muss ein frisch geschriebenes Medium ohne vorbereiteten Benutzer verwenden.
Zusätzlich sind individuelle Maschinenkennung/SSH-Hostschlüssel zwischen zwei
frischen Installationen sowie der verfügbare Platz nach dem ersten Start zu
prüfen. GNSS-Empfänger und Linux-Sprachausgabe benötigen ihre eigene reale
Funktionsabnahme; siehe die CoMaps-Dokumentation.

## Primärquellen

- [Raspberry Pi OS: offizielle Downloads und Kompatibilitätsliste](https://www.raspberrypi.com/software/operating-systems/)
- [Gepinnter offizieller SHA256-Nachweis](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.img.xz.sha256)
- [Basisinventar und pi-gen-Revision](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.info)
- [Offizieller pi-gen-Build der Basis](https://github.com/RPi-Distro/pi-gen/tree/af8df1c0e183ad3cdf015efa2be0c874f5b07edf)
- [Debian RaspberryPiImages: Pi-5-Grenze von Debian 13](https://wiki.debian.org/RaspberryPiImages)
- [Raspberry Pi: Betriebssystem- und Firmwarepflege](https://www.raspberrypi.com/documentation/computers/os.html)
- [Raspberry Pi: Hardware und Bootmedien](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)
- [Raspberry Pi: systemd-Erststart und Schlüsselgenerierung](https://github.com/RPi-Distro/raspberrypi-sys-mods/tree/pios/trixie)
- [Raspberry Pi Imager: aktuelle Initialisierungsformate](https://github.com/raspberrypi/rpi-imager/blob/main/doc/os_customisation_formats.md)
- [Debian 13: systemd-nspawn](https://manpages.debian.org/trixie/systemd-container/systemd-nspawn.1.en.html)
- [Debian 13: apt-get, Quellversionen und Signaturprüfung](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)
