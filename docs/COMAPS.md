# PrepBerlin: weltweite Karten mit CoMaps

## Entscheidung und Grenzen

Für die weltweite Vektorkarte mit Adress-/POI-Suche, Fuß-, Rad- und Autorouten
wird die **native Linux-Desktopversion von CoMaps** integriert. Es handelt sich
um die offizielle Anwendung `app.comaps.comaps`, nicht um eine Android-Emulation
und nicht um einen umbenannten Fork. QMapShack bleibt für eigene Karten, Tracks
und ergänzende Arbeit mit Geländedaten vorgesehen.

CoMaps verweist offiziell auf Flathub für Linux. Der Desktopstand hat laut
Projekt **noch keine vollständige Funktionsgleichheit mit Android/iOS**. Auch
Organic Maps hat eine native Flatpak-Version; dessen offizielle Linux-Hilfe
beschreibt die Desktopanwendung ausdrücklich als vorwiegend für Entwicklung
genutzt. Für keines der beiden Projekte wurde bei dieser Prüfung ein offizieller
Debian-13-DEB-/AppImage-Veröffentlichungsweg nachgewiesen. Eigene native Builds
sind möglich, bringen aber eine zusätzliche C++-/Qt-Build- und Paketpflege mit.

Die Entscheidung für Flatpak ist eine **offengelegte Ausnahme**: Debian 13
liefert Betriebssystem, Python-Manager und Flatpak/OSTree. Die CoMaps-Anwendung
und ihre festgelegten Laufzeiten kommen aus dem signierten offiziellen
Flathub-Repository. Sie werden getrennt und bewusst eingerichtet, nicht während
eines Wissens- oder Kartenupdates nachgeladen.

### Was offline zu erwarten ist

| Funktion | Einordnung für diesen Linux-Aufbau |
|---|---|
| Kartenanzeige, Adress-/POI-Suche | Aus den heruntergeladenen regionalen MWM-Dateien. Der tatsächliche OSM-Datenbestand bestimmt die Abdeckung. |
| Fuß-, Rad- und Autorouten | Berechnung aus lokalem Kartenmaterial. Alle benötigten durchquerten Regionen müssen vorhanden sein; lange Routen brauchen eine eigene Leistungsprobe. |
| Topografische Information | Gelände-/Outdoor-Darstellung, Höhenlinien und weitere enthaltene Details. Eine MWM-Sammlung ist kein vollständiges weltweites Rohhöhenmodell und keine Satellitenbildsammlung. |
| Aktuelle Position | Linux nutzt Qt Positioning/GeoClue. Ein tatsächlich offline verfügbarer GNSS-Empfänger und seine Anbindung müssen separat eingerichtet und geprüft werden. Der X270 wird nicht als bereits GPS-fähig angenommen. |
| Sprachgeführte Navigation | **Nicht als vorhandene Linux-Funktion zugesagt.** Die mobilen Funktionslisten sind kein Nachweis für Desktop-TTS. In der geprüften Qt-Anbindung wurde kein nutzbarer TTS-Ausgabepfad nachgewiesen. |
| Offline-Routenplanung ohne GPS | Start und Ziel können selbst gewählt werden. Dafür ist kein Positionssensor notwendig. |
| Live-Verkehr, aktuelle Sperrungen und neue Wege | Können ohne Verbindung nicht aktuell bezogen werden. Vorhandene Kartendaten behalten ihren dokumentierten Stand. |

Die Linux-Installation, Grafikdarstellung, routenübergreifende Suche, Höhenlinien
und ein gegebenenfalls angeschlossener GNSS-Empfänger sind **noch nicht auf dem
X270 abgenommen**. Die Freigabe erfordert einen tatsächlichen Start ohne Netzwerk.

## Festgelegte Anwendung und Laufzeiten

Das maschinenlesbare Profil liegt im Repository in `profiles/comaps.json` und im
installierten System in `/usr/share/offlinewerk/profiles/comaps.json`.

| Bestandteil | Festgelegter Stand |
|---|---|
| CoMaps | `2026.11.07`, Quelltag `v2026.11.07-16` |
| Quellcommit | `fd11cc6f2256443d4d69112a3c22299d4e0664ce` |
| Flatpak-Ref | `app/app.comaps.comaps/x86_64/stable` |
| App-OSTree-Commit | `e5bb4ce694618aa10dec9bafcf48f33736238045c60354dd0d96cf1ce63e981f` |
| KDE-Laufzeit | `org.kde.Platform/x86_64/6.11` |
| Grafik-Erweiterung | `org.freedesktop.Platform.GL.default/x86_64/25.08` |
| Übersetzungen | `org.kde.Platform.Locale/x86_64/6.11` |
| MWM-Kompatibilitätsserie | `2026.10.27` |
| Eingebauter Basiskatalog | `261105` |

Auch alle aufgeführten Runtimekomponenten haben im JSON einen vollständigen
OSTree-Commit. Ein Quell-Gitcommit ist **kein** Flatpak-OSTree-Commit. Die Werte
wurden am 1. Dezember 2026 aus offiziellen Flathub-Refs und Projektquellen
ermittelt. Die kleinen App-/KDE-Commitobjekte wurden gegen ihren SHA256-Namen
geprüft; die Programme wurden dabei nicht installiert oder ausgeführt.

`hardware_validated: false` bleibt ausdrücklich gesetzt. Identifizierte
Versionen und bestandene Installer-Vertragstests ersetzen keine Laufzeitabnahme.

## Bewusste Erstinstallation

Zunächst den lokalen Plan ansehen; dieser Schritt benötigt weder root noch
Netzwerk und verändert nichts:

```bash
bash scripts/install-comaps.sh
```

Auf einem vorhandenen Debian 13 gegebenenfalls zunächst die **Debian-Werkzeuge**
installieren; das Live-Profil enthält sie bereits:

```bash
sudo apt-get install flatpak ostree gnupg
sudo bash scripts/install-comaps.sh --apply
```

Nach Installation nur des PrepBerlin-`.deb` stehen dieselben Dateien hier bereit:

```bash
bash /usr/share/offlinewerk/scripts/install-comaps.sh
sudo bash /usr/share/offlinewerk/scripts/install-comaps.sh --apply
```

Der Anwender wählt damit ausdrücklich die im Plan genannten Versionen. Das
Skript legt den Remote `prepberlin-flathub` mit dem mitgelieferten, gehashten
offiziellen Flathub-Repositorydeskriptor an. Es kontrolliert URL, aktivierte
Signaturprüfung und Fingerprint des offiziellen Signaturschlüssels. Bereits
vorhandene gleichnamige oder für diese Komponenten verwendete Remotes müssen
dieselben Prüfungen bestehen.

Da `flatpak install` in Debian 13 keinen `--commit`-Parameter anbietet, lädt das
Skript die ausgewählte Version zuerst mit OSTree `pull REF@COMMIT`. Danach wird
mit `flatpak install --no-pull --no-deps --no-related` ausschließlich der lokal
vorliegende Stand bereitgestellt. Vorhandene Installationen werden ausdrücklich
auf den vorgesehenen Commit gesetzt. Es wird nicht erst eine beliebige aktuelle
App-Version installiert. Alle Nutzlasten werden vor der ersten Änderung einer
bereitgestellten Komponente heruntergeladen.

Die Installation liegt systemweit unter `/var/lib/flatpak` auf dem internen
Systemdateisystem. Das Skript verlangt die für diesen Aufbau vorgesehene
gemeinsame interne Ablage mit `/usr` und mindestens 10 GiB freien Platz. Ein
abweichendes Layout mit separatem `/var` muss gesondert geprüft werden.

Nach erfolgreicher Prüfung der installierten Commits und des eingebauten
Kartenkatalogs entsteht `/var/lib/offlinewerk/comaps-installed.json`. Diese
Quittung enthält keine privaten Daten und wird für die Kompatibilitätsprüfung
verwendet. Eine fehlende oder widersprüchliche Quittung ist keine Freigabe.

## HDD-Daten und kontrollierter Start

Der vorgesehene Einstieg ist **»PrepBerlin Navigation«** beziehungsweise
`offlinewerk app navigation`. Der Starter muss die registrierte Platte, die
aktive vollständige Kartenfassung und die tatsächlich installierten
Flatpak-Commits prüfen. Der allgemeine CoMaps-Menüeintrag von Flatpak bietet diese
PrepBerlin-Prüfung nicht.

Im geprüften CoMaps-Quellstand gilt:

- `MWM_WRITABLE_DIR` legt den beschreibbaren Karten-/Arbeitsbereich fest.
- `MWM_RESOURCES_DIR` legt die mit der Anwendung gelieferten Ressourcen fest.
  Im Flatpak liegen sie unter `/app/share/comaps/data` und bleiben auf der SSD.
- Einstellungen liegen unter `XDG_CONFIG_HOME/CoMaps`, Lesezeichen darunter in
  `bookmarks`. Zusätzliche Lesezeichenmetadaten können im Writable-Verzeichnis
  liegen; dieses muss deshalb dauerhaft erhalten bleiben.
- Regionale MWM-Dateien einschließlich `World.mwm` und `WorldCoasts.mwm` liegen
  unter `<WritableDir>/<YYMMDD>/`. `World` allein ist eine Übersichtskarte und
  ersetzt keine regionalen Detaildateien.
- Ein `countries.txt` im Writable-Verzeichnis wird angenommen, wenn seine Serie
  zur App passt und seine Version mindestens dem eingebauten Katalog entspricht.
  Für dieses App-Profil dürfen deshalb keine Fassungen vor `261105` aktiviert
  werden. Eine ältere Datei würde sonst zugunsten des eingebauten Katalogs
  übergangen.

Die vollständigen geprüften Kartensammlungen bleiben getrennt von diesem
Arbeitsprofil. CoMaps darf ältere eigene Kartenstände aufräumen. Deshalb erhält
es **nur Lesezugriff auf den ausgewählten Snapshot**. Im beschreibbaren Profil
zeigen einzelne MWM-Dateilinks auf diesen Snapshot; Zusatzindizes können daneben
angelegt werden. Eine ganze readonly verlinkte Versionsstruktur würde solche
Schreibvorgänge blockieren. Alte verwaltete Dateilinks werden beim Wechsel der
aktiven Fassung kontrolliert ersetzt, persönliche Lesezeichen bleiben erhalten.

Für den Sandboxstart sind enge Dateifreigaben vorgesehen: beschreibbar nur die
Anwendungsprofile, Cache-/Temporärdaten und der Arbeitsbereich, lesbar nur die
aktive Kartensammlung. Keine pauschale Schreibfreigabe auf die gesamte HDD.
`--nofilesystem=host:reset` entfernt vorherige allgemeine Dateifreigaben;
`--unshare=network` entzieht der App ihren direkten Netzwerkzugriff;
`--die-with-parent` bindet die Sandbox an ihren Starter.

Flatpak setzt XDG-Verzeichnisse selbst. Daher müssen die gewünschten HDD-Pfade
mit `flatpak run --env=XDG_CONFIG_HOME=…` sowie den entsprechenden DATA-, CACHE-
und STATE-Variablen **im Sandboxaufruf** gesetzt werden. Nur Variablen im
übergeordneten Prozess zu ändern reicht nicht.

GeoClue läuft auf dem Host. Der Netzwerkentzug der App ist daher kein Nachweis,
dass ein Host-Positionsdienst keine Netzquellen verwendet. Für echte Offline-
Positionierung sind ein lokaler GNSS-Datenweg und ein Versuch ohne WLAN/Ethernet
erforderlich. Die erste Version richtet diesen Hardwarepfad nicht automatisch ein.

## Karten aktualisieren, Anwendung gezielt warten

Die erste weltweite Sammlung wird bewusst ausgewählt und heruntergeladen.
Der User-Timer `offlinewerk-world.timer` startet am Monatsersten um 20 Uhr
mit bis zu einer Stunde Streuung `offlinewerk world refresh`. Dieser Befehl
aktualisiert nur eine bereits vorhandene Sammlung innerhalb der unterstützten
Kartenserie. Er installiert keine Anwendung und keine Runtime.

Der Rechner muss angemeldet sein; bei fehlender HDD wird der Lauf übersprungen.
Nachträglich starten:

```bash
systemctl --user start offlinewerk-world.service
```

Die CoMaps-App und die festgelegten Runtime-Refs werden durch `flatpak mask`
gegen allgemeine automatische Updates gesperrt. `flatpak pin` wäre dafür nicht
ausreichend: Es schützt Runtimes vor Entfernung, nicht vor Aktualisierung.
Änderungen an App, Runtime oder Kartenserie gehören zu einem bewussten
Wartungstermin mit aktualisiertem Profil und erneuter Abnahme. Festgeschriebene
Runtimes brauchen ebenfalls regelmäßige Sicherheitsbewertung; sie werden nicht
durch Debians `unattended-upgrades` gepflegt.

Eine Änderung gemeinsam benutzter systemweiter Runtimes kann andere Flatpak-
Anwendungen mit derselben Runtime betreffen. Das Installationsskript bietet
keinen atomaren Gesamtrollback aller App-/Runtimekomponenten.

## Wiederherstellung und Lizenzen

Für eine Wiederherstellung ohne Internet sind **App und alle Laufzeiten als
reale Installationsdaten** erforderlich. Ein Commitname oder JSON-Profil allein
reicht nicht. Nach erfolgreicher Abnahme kann Flatpaks `create-usb` die
installierten Komponenten für eine spätere Offlineinstallation kopieren. Das
Wiederherstellungsmedium ist selbst separat zu sichern; die alten Objekte müssen
nicht dauerhaft auf Flathub verfügbar bleiben.

CoMaps steht unter Apache-2.0. OpenStreetMap-Daten stehen unter ODbL; weitere
Bibliotheken, Schriftarten und Daten haben eigene Hinweise im mitgelieferten
`copyright.html`. Die MIT-Lizenz von PrepBerlin ersetzt keine dieser Lizenzen.
Offizielle App-ID und Herkunft bleiben sichtbar; eine unveränderte Drittanwendung
wird nicht als eigene Entwicklung ausgegeben.

## Primärquellen und Prüfumfang

- [CoMaps: offizieller Download](https://www.comaps.app/download/)
- [CoMaps auf Flathub: Desktopgrenzen](https://flathub.org/apps/app.comaps.comaps)
- [Flathub: konkretes CoMaps-Buildmanifest](https://github.com/flathub/app.comaps.comaps/blob/master/app.comaps.comaps.yml)
- [CoMaps: Desktop-Build](https://github.com/comaps/comaps/blob/main/docs/INSTALL_DESKTOP.md)
- [Organic Maps: Linux-Hilfe](https://organicmaps.app/faq/linux/how-to-use-flatpak/)
- [Gepinnter CoMaps-Plattformcode](https://github.com/comaps/comaps/blob/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/platform_linux.cpp)
- [Gepinnte Katalogauswahl](https://github.com/comaps/comaps/blob/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/storage/country_tree.cpp)
- [Gepinnte Lesezeichenpfade](https://github.com/comaps/comaps/blob/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/map/bookmark_helpers.cpp)
- [CoMaps: eigene Kartenserver und Serien](https://www.comaps.app/support/how-can-i-host-a-custom-map-server-for-downloads/)
- [Debian 13: Flatpak install](https://manpages.debian.org/trixie/flatpak/flatpak-install.1.en.html)
- [Debian 13: OSTree pull mit konkretem Commit](https://manpages.debian.org/trixie/ostree/ostree-pull.1.en.html)
- [Debian 13: Flatpak run und Dateifreigaben](https://manpages.debian.org/trixie/flatpak/flatpak-run.1.en.html)
- [Debian 13: Flatpak mask](https://manpages.debian.org/trixie/flatpak/flatpak-mask.1.en.html)
- [Flatpak: Offlinebereitstellung](https://docs.flatpak.org/en/latest/usb-drives.html)

Recherche und Profilstand: 1. Dezember 2026. Kleine Metadaten-/Quellabrufe,
Prüfungen des Installationsplans und Paket-/Unitprüfungen sind erfolgt. Eine
vollständige Flatpakinstallation, GNSS-Probe und Offline-Navigationsabnahme
wurden in dieser Entwicklungsumgebung nicht durchgeführt.
