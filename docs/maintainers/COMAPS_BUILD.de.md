# CoMaps im OfflineWerk-Abbild bauen und prüfen

[English](COMAPS_BUILD.md) | Deutsch

Diese Datei richtet sich an Image-Maintainer. Endnutzer erhalten CoMaps und die
benötigten Laufzeiten vollständig im Abbild und führen keinen CoMaps-Installer
aus. Bedienhinweise stehen in [COMAPS.md](../COMAPS.de.md).

## Architekturprofile

| Debian-Benutzerland | Flatpak-Architektur | Gepflegtes Profil | App-OSTree-Commit |
|---|---|---|---|
| amd64 | x86_64 | `profiles/comaps-amd64.json` | `e5bb4ce694618aa10dec9bafcf48f33736238045c60354dd0d96cf1ce63e981f` |
| arm64 | aarch64 | `profiles/comaps-arm64.json` | `81c5baf0edd50fc22ae4062862a2ca4681c486a7393b8addd73d1c9a80a31b2a` |

Beide Profile enthalten CoMaps **2026.11.07**, Quellcommit
`fd11cc6f2256443d4d69112a3c22299d4e0664ce`, Kartenserie **2026.10.27** und
eingebauten Basiskatalog **261105**. Die KDE-Plattform 6.11, ihre Locale-Erweiterung
und GL.default 25.08 haben jeweils eigene gepinnte Commits pro Architektur.
Ein Quell-Gitcommit ist kein Flatpak-OSTree-Commit.

`comaps.json` bleibt eine amd64-Kompatibilitätskopie für bestehende Paketabläufe.
Neue Builds und Laufzeitprüfung verwenden die expliziten Architekturnamen.
`target_profile(architecture)` im Installer bildet Debian-Namen auf diese Dateien
ab. `navigation.debian_architecture()` fragt `dpkg --print-architecture` ab;
`profile_path_for_architecture()` wählt das benannte Profil. Das Kartenformat
selbst ist architekturunabhängig. Vollständige Kartenbestände können zwischen
Systemen mit passender Kartenserie verwendet werden.

Die beiden `comaps-*.build-manifest.json` sind die tatsächlich in den jeweiligen
App-Commits enthaltenen `/app/manifest.json`, keine nachträglich rekonstruierten
Buildrezepte. Ihr SHA256 und der zugehörige kanonische OSTree-Dateihash stehen im
jeweiligen Profil.

## Nachweis der Pins

Am 1. Dezember 2026 wurden alle acht App-/Runtime-Commitobjekte aus dem offiziellen
Flathub-Repository klein und gezielt abgerufen. Die Prüfungen umfassten:

- vollständige SHA256 der Commitobjekte gegen ihren Objektnamen;
- Bindung des enthaltenen `xa.ref` an den erwarteten Architektur-Ref;
- echte OpenPGP-Signaturprüfung der abgelösten `ostree.gpgsigs`;
- SHA256 der benötigten Verzeichnisobjekte und kanonischen Dateiinhalte bis zu
  Metainfo, `countries.txt` und eingebautem App-Buildmanifest.

Die Signaturen verwenden den Flathub-Primärschlüssel
`6E5C05D979C76DAF93C081354184DD4D907A7CAE`, mit geprüftem Signatur-Unterschlüssel
`54A6CDDD8919FB204200D8AC562702E9E3ED7EE8`. Der mitgelieferte originale
`flathub.flatpakrepo` und sein eingebetteter Schlüssel werden zusätzlich per
SHA256 gebunden. Die Profil-JSONs sind geprüfte Projektkonfiguration; eine eigene
OfflineWerk-Signatur dieser JSONs wird dadurch nicht behauptet.

Die enthaltenen `countries.txt` beider Architekturen sind identisch:
SHA256 `3313f6d86fcb4cd98f605bbc92d89b4b6a3dc3079f187ea999e0e1cbbd354998`.
Sie bestätigen die gleiche Kartenserie und Mindestversion. Die Metainfo bestätigt
Appversion 2026.11.07. Bei dieser Prüfung wurden keine Programme installiert,
keine Weltkartennutzlasten und keine vollständigen Laufzeiten heruntergeladen.

## Installation im Zielabbild

Der Installer wird **innerhalb** des bereits mit Debian-Werkzeugen ausgestatteten
Ziel-Chroots ausgeführt. Er schreibt daher unmittelbar in das spätere
`/var/lib/flatpak` des Images. Beispiel für ein vorbereitetes arm64-Ziel:

```bash
chroot "$IMAGE_ROOT" /usr/bin/python3 \
  /usr/share/offlinewerk/scripts/install-comaps.py \
  --profile /usr/share/offlinewerk/profiles/comaps-arm64.json --apply
```

`IMAGE_ROOT` bezeichnet dabei das vom übergeordneten Builder vorbereitete
Ziel-Dateisystem. Der reine Plan ist derselbe Aufruf ohne `--apply`.
Ohne `--profile` verwendet der Plan das Python-Benutzerland als Vorgabe;
`--apply` prüft unabhängig davon immer die tatsächliche dpkg-Architektur.

Voraussetzungen im Ziel:

- Debian 13/Trixie oder Raspberry Pi OS auf Trixie-Basis; akzeptierte System-IDs
  `debian` und `raspbian`;
- native amd64- beziehungsweise arm64-Buildumgebung; diese Pipeline gibt keinen
  QEMU-/Crossbuild als getestet frei;
- Debian-Pakete `flatpak`, `ostree` und `gnupg`, CA-Zertifikate und Netzwerk für
  den erstmaligen Paketabruf;
- `/usr` und `/var/lib/flatpak` auf demselben System-Dateisystem, ohne umgeleitete
  `/var`-Symlinks; mindestens 10 GiB verfügbarer Arbeitsraum;
- vom Builder bereitgestellte `/proc`, `/dev`, `/sys` und ein beschreibbares
  `/run/lock`. Es wird kein laufender Desktop gestartet.

Ein System- oder Session-D-Bus ist für die Root-Installation nicht Voraussetzung.
Im geprüften Flatpak-1.16.1-Quellcode gibt `flatpak_dir_use_system_helper()` für
`getuid() == 0` regulär `FALSE` zurück. Das optionale Nachladen der D-Bus-Konfiguration
kehrt bei fehlendem Session-Bus zurück. Diese Aussage stammt aus dem Versionscode;
eine vollständig ausgeführte Ziel-Chroot-Installation ist zusätzlich ein
Release-Test. Es werden weder Signaturprüfung noch Flatpak-Sandbox abgeschaltet.

Der Installer entfernt geerbte `FLATPAK_*`, `OSTREE_*` und `DBUS_*`-Variablen sowie
fremde XDG-Arbeitsverzeichnisse aus der Werkzeugumgebung. Damit kann ein Hoststore
oder Hostbus nicht versehentlich als Ziel genutzt werden. Proxyvariablen bleiben
verfügbar. Normale Flatpak-Exporttrigger bleiben aktiviert.

### Ablauf und Fehlerverhalten

1. Profil, Architektur, Repositorydeskriptor und Schlüssel prüfen.
2. Offiziellen Remote `offlinewerk-flathub` anlegen oder seine vorhandene URL,
   aktive Commit-/Summary-Signaturprüfung und seinen Fingerprint kontrollieren.
3. Alle angegebenen App-/Runtime-Commits mit OSTree `pull REF@COMMIT` laden und
   die lokale Ref-Auflösung gegen den vorgesehenen Commit prüfen.
4. Erst danach die lokalen Objekte mit `flatpak install --system --no-pull
   --no-deps --no-related` bereitstellen. Bereits vorhandene Deployments werden
   mit `flatpak update --commit=…` gezielt angepasst.
5. Jeden Ref gegen allgemeine automatische Updates maskieren; tatsächlichen
   installierten Commit, angeforderte Hauptruntime, Kartenserie und den SHA256
   des eingebauten App-Buildmanifests erneut prüfen.
6. Eine atomare Installationsquittung unter
   `/var/lib/offlinewerk/comaps-installed.json` schreiben.

Debian 13 bietet bei der ersten `flatpak install`-Bereitstellung keinen
`--commit`-Parameter. Der vorgeschaltete konkrete OSTree-Pull und das lokale
`--no-pull`-Deployment sind deshalb bewusst getrennt. Es wird keine beliebige
aktuelle Version zwischeninstalliert. Die Signaturen bleiben aktiv.

Das vollständige Deployment muss vor dem Packen des Abbilds vorhanden sein.
Der erste Nutzerstart braucht für CoMaps selbst keine Verbindung. Die Pipeline
muss den Fehler eines Installationsschritts übernehmen und darf bei fehlender
Quittung kein erfolgreiches Abbild melden. Ein Gesamtabbruch bietet keinen
atomaren Rollback mehrerer bereits umgestellter Runtimekomponenten; ein
fehlgeschlagenes Build-Ziel wird daher nicht veröffentlicht.

## Laufzeit und Offlineprüfung

Der kontrollierte Start prüft die tatsächlichen systemweiten Commits mit
`flatpak info --show-commit` und den vollständigen Architektur-Refs. Eine Quittung
allein genügt nicht. Das aktive Kartenarchiv wird nur lesbar in die Sandbox
gegeben; beschreibbar sind die getrennten Profile und Arbeitsverzeichnisse auf
der Datenplatte. Der Starter setzt die XDG-Pfade explizit in der Sandbox und
verwendet `--unshare=network`, `--nofilesystem=host:reset` und `--die-with-parent`.

Die automatische Prüfung belegt Architekturauswahl, Pinning und Pfadtrennung.
Vor einer Gerätefreigabe bleiben ein echter Boot des fertigen Abbilds, der Start
von CoMaps ohne Netzwerk, Kartenanzeige, lokale Suche, regionsübergreifende
Routen und die Grafikfunktion auf jeder ausgewiesenen Geräteklasse erforderlich.
GNSS, lange Routen und Desktop-Sprachführung werden durch einen erfolgreichen
Installationslauf nicht nachgewiesen. `hardware_validated` bleibt bis zu einer
separaten realen Abnahme ausdrücklich `false`.

## Quellpakete für die Weiterverteilung

**Ein Buildmanifest und ein Git-Link sind keine vollständige Quellbereitstellung.**
Der Image-Release muss außer dem OfflineWerk-Quellbaum auch die tatsächlich
benötigten Drittquellen, Patches, Lizenzen und Builddefinitionen erhalten.

Für die App veröffentlicht Flathub einen echten Sources-Ref:

```text
runtime/app.comaps.comaps.Sources/x86_64/stable
d43cd62c0af63dd80bd38661e7bfef8a4206d018d67d8cc6917e1733a54de19e
```

Flathub veröffentlicht Sources-Extensions grundsätzlich aus x86_64-Pipelines.
Ein fehlender arm64-Sources-Ref ist deshalb zunächst erwartbar. Die eingebauten
Appmanifeste enthalten für beide Architekturen die gleichen Quellmodule:
OptiPNG-Archiv, Protobuf-Archiv, CoMaps-Gitcommit mit Submodulen sowie die gehashten
World-/WorldCoasts-Daten. Ein Source-Export muss diesen Inhalt tatsächlich
materialisieren und die zugehörigen Lizenz-/Datenpflichten dokumentieren.
`flatpak-builder --download-only` ist für dieses aufgelöste Appmanifest ein
möglicher Sammler; es ersetzt keinen geprüften vollständigen Runtime-Source-Export.

Bei den hier gepinnten KDE-Laufzeiten ergibt der kleine Metadatenabruf eine
konkrete zusätzliche Grenze: `/usr/manifest.json` ist ein generiertes
BuildStream-Manifest und kennzeichnet sich selbst als nicht direkt mit
`flatpak-builder` verwendbar. Es enthält 473 Module, darunter lokale `dir`- und
`patch`-Pfade sowie projektspezifische URL-Aliase. KDE-Platform-/SDK-Sources-Refs
für 6.11 waren bei der Prüfung nicht vorhanden. Auch die GL.default-Extension
enthält kein eigenes `/usr/manifest.json`. Deren signierter Commit-Betreff nennt
den Freedesktop-SDK-Quellstand
`2115980fc5ac9dcbe10665f4caf95a6a304434af`.

Das KDE-Manifest ist bei beiden Architekturen identisch, 742803 Bytes groß und
hat SHA256 `827b58f9a935bd78b1e929111c1358dd9db140a547ba0d9b92d2a87da0c8d90c`.
Es muss zusammen mit dem exakt zugeordneten BuildStream-Projekt, Junctions,
Patches und allen Quellen archiviert werden. Ein möglicher technischer Exportweg
ist `bst source fetch`/`bst source checkout` nach eindeutiger Zuordnung des
BuildStream-Projektstands; ein beliebiger aktueller Checkout darf nicht als
Nachweis für einen älteren Binary-Commit ausgegeben werden.

Die Profile markieren daher die vollständige entsprechende Quellbereitstellung
zunächst ausdrücklich als **nicht abgeschlossen**. Das ist keine Aussage, dass
die Software unfrei wäre: Es bezeichnet den aktuellen Nachweis- und Paketumfang
dieser Distribution. Ein öffentlicher Release braucht den konkreten Source-Bundle-
Nachweis beziehungsweise den dokumentierten zulässigen Bereitstellungsweg für
jede enthaltene Komponente. Vollständigkeit darf der Collector erst nach realem
Download und Prüfung melden.

## Primärquellen

- [CoMaps: Download und Linux](https://www.comaps.app/download/)
- [Offizielles Flathub-Appmanifest](https://github.com/flathub/app.comaps.comaps/blob/master/app.comaps.comaps.yml)
- [Flathub: Quellen auffinden](https://docs.flathub.org/docs/for-users/finding-sources)
- [Flathub: Sources-Extensions und deren Architekturgrenze](https://docs.flathub.org/docs/for-users/rebuilding)
- [Flatpak Builder: Quellen und Downloadoptionen](https://docs.flatpak.org/en/latest/flatpak-builder-command-reference.html)
- [Debian Trixie: flatpak install](https://manpages.debian.org/trixie/flatpak/flatpak-install.1.en.html)
- [Debian Trixie: ostree pull](https://manpages.debian.org/trixie/ostree/ostree-pull.1.en.html)
- [Flatpak 1.16.1: System-Helper und Triggercode](https://github.com/flatpak/flatpak/blob/1.16.1/common/flatpak-dir.c)
- [BuildStream: Source-Kommandos](https://docs.buildstream.build/master/using_commands.html)
- [KDE-BuildStream-Projekt](https://invent.kde.org/packaging/kde-buildstream)
- [Freedesktop-SDK-Projekt](https://gitlab.com/freedesktop-sdk/freedesktop-sdk)

Profil- und Recherchestand: 1. Dezember 2026. Kein großer Payloadabruf, keine
vollständige Chroot-Installation und keine Geräteabnahme in dieser Entwicklungsumgebung.
