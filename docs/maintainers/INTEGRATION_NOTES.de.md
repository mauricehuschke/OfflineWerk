# Bisherige Integrationsnotizen

[English](INTEGRATION_NOTES.md) | Deutsch

Diese technischen Notizen stammen aus der ursprünglichen Projektbeschreibung. Für Installation und Bedienung durch Endanwender gelten die aktuelle README und die Nutzeranleitung.

Ein Debian-basiertes Offlinesystem für ein ThinkPad X270 mit 8 GB RAM,
128-GB-System-SSD und externer 2-TB-Datenplatte. Ziel ist eine dauerhaft nutzbare
Sammlung aus **Weltkarten mit Offline-Routing und Topografie, Wissensarchiven und
eigenen Dateien**. Solange Internet verfügbar ist, lassen sich neue Inhalte
vorbereiten. Bereits geprüfte Fassungen bleiben bei fehlgeschlagenen Updates erhalten.

**Stand: Entwicklungsvorschau 0.2.0, kein abgenommenes Rettungs- oder Navigationssystem.**
Der Quellbaum enthält eine Verwaltungsanwendung, Tests, 18 baubare Komponentenpakete
und PC-/Pi-Buildkonfigurationen. Tatsächliche lokale Browsertests sind bestanden;
ein vollständiger Systemimagebau, der Weltkartendownload, der ausgelieferte Desktop und die Abnahme auf dem X270
sind noch auszuführen. Diese Grenzen sind in [RELEASE_GATES](../RELEASE_GATES.de.md)
konkret beschrieben.

## Kein Debian-Fork nötig

Debian 13 **trixie** mit Xfce liefert Kernel, Desktop, Python und die üblichen
Werkzeuge aus den signierten Debian-Quellen. Dieses Repository pflegt die eigene
Integrationsschicht, Paketierung, Startdateien, Quellenauswahl und Buildrezepte.
Der interne Paket- und Befehlsname lautet `offlinewerk`. Projekt und Repository
heißen inzwischen **OfflineWerk**; diese früheren Notizen verwendeten
ursprünglich den Namen PrepBerlin.

CoMaps ist die begründete Ausnahme bei den Anwendungsruntimes: Der native
Linux-Client wird aus der offiziellen Flathub-Veröffentlichung mit festgelegten
Commits bereitgestellt. App und benötigte Laufzeit liegen auf der SSD. Seine
Karten und persönlichen Einstellungen liegen auf der HDD. Ein neuer CoMaps-
Programmstand wird nicht durch einen Inhaltsdownload installiert.

## Funktionsumfang

| Bereich | Implementierter Weg | Verbleibender Nachweis |
|---|---|---|
| Einrichtung | Lokale Weboberfläche; bereits eingehängte externe ext4-Partition anhand UUID und eigener Kennung registrieren | Reale HDD-/LUKS-/Suspend-Abnahme |
| Weltkarten | CoMaps-MWM-Weltarchiv, signierter Katalog, vollständige Generation vor Aktivierung, vorherige Generation behalten | Gesamtdownload, Linux-Darstellung, grenzüberschreitendes Routing und Topografie praktisch testen |
| Zusätzliche Karten | Verifizierter Raster-MBTiles-Import und lokaler Browserbetrachter | Eigene Karten und Zoomabdeckung prüfen |
| Wissen | Kiwix-OPDS-Katalog, exakte Metalink-Größe/SHA-256, ZIM-Prüfung, lokaler Kiwix-Server | Gewählte große Archive einmal vollständig laden und ohne Netzwerk lesen |
| Cloud-Dateien | `rclone copy` vom Anbieter auf HDD, geänderte Vorgängerdateien pro Lauf aufbewahren | Anbieter konfigurieren, dienstspezifische Exporte und Wiederherstellung testen |
| Eigene Dateien | Lokaler Dateibrowser, Office-/Karten-/Dateimanagerstarter mit HDD-Pfaden | Repräsentative Dokumente offline öffnen |
| Updates | Getrennte User-Dienste und Zeitpläne; atomare Inhaltsaktivierung; Betriebssystemupdates getrennt | Stromabbruch und volle HDD am Zielsystem testen |

Die Oberfläche verwendet keine CDNs, externen Schriften oder Onlinedienste.
Die Dienste binden ausschließlich an `127.0.0.1`: Verwaltung auf Port 8090,
Kiwix auf 8091. Die Verwaltungs-API verwendet einen lokalen Sitzungsschlüssel.
Alle Verwaltungsdienste laufen als normaler Desktopbenutzer.

### Welt heißt alle angebotenen Regionen

Die neue Anforderung ist ein **vollständiges Weltarchiv**, keine automatische
Beschränkung auf Deutschland oder Europa. Der CoMaps-Adapter berücksichtigt alle
eindeutigen Regionen einschließlich `World` und `WorldCoasts` desselben signierten
Katalogs. Eine vollständige Generation ist die Aktivierungseinheit.

Am 1. Dezember 2026 wurde das signierte Manifest der Serie `2026.10.27`, Ausgabe
`261122`, live geprüft: **1.161 eindeutige Dateien, 100.024.241.944 Byte**, also
100,02 GB beziehungsweise 93,15 GiB. Der Katalog enthält einige mehrfach
zugeordnete Regionen; sie werden nicht mehrfach heruntergeladen.
[Prüfbeleg mit Quellen und Manifest-Hash](../evidence/comaps-manifest-2026-12-01.json).
Das ist eine Auswertung von Metadaten, kein bereits erfolgter 100-GB-Download.

Für eine vollständige neue Generation zusätzlich zur bisherigen sind derzeit
rund 200 GB Kartenplatz plus Reserve einzuplanen. Der tatsächliche Bedarf wird
vor einem Download neu berechnet. Ältere Fassungen werden nicht automatisch
entfernt. Eine 2-TB-HDD bietet dafür grundsätzlich Platz; Cloud-Daten,
Wissensarchive und Anzahl alter Fassungen bestimmen die verbleibende Kapazität.

OSM-Weltabdeckung bedeutet nicht, dass jeder Weg oder jede Adresse vollständig
erfasst ist. Höhenlinien sind von den verfügbaren Höhenquellen abhängig; dies
ist kein weltweit lückenloses amtliches Topokartenwerk. Satellitenbilder,
Live-Verkehr, aktuelle Sperrungen und externe Bilder gehören nicht zum
Offlinearchiv. Für Positionsnavigation braucht der Laptop einen nachgewiesen
offline funktionierenden GNSS-Empfänger. Die Linux-Ausgabe von CoMaps hat noch
nicht den gesamten Funktionsumfang der Mobilversionen.

## Speicheraufteilung

| SSD | Externe HDD |
|---|---|
| Debian, Xfce, Python, installierte Programme | Wissensarchive, Weltkarten und Zusatzkarten |
| CoMaps/Flatpak-App und Laufzeiten | Cloud-Abzüge und Arbeitsdateien |
| systemd-User-Units und Desktopstarter | Inhaltskonfiguration, Status und frühere Fassungen |
| Kleine Hostzuordnung unter `~/.config/offlinewerk/host.json` | Verwaltete Anwendungsprofile und Caches |
| Flüchtiger Sitzungsschlüssel im Laufzeitverzeichnis | Wiederherstellungsinformationen, Download-Staging |

Die HDD wird nicht anhand eines wechselnden `/dev/sdX`-Namens erkannt. Vor
Zugriffen werden die Dateisystem-UUID, die tatsächliche Mountinstanz und die
Bibliothekskennung geprüft. Fehlt die Platte, gibt es keinen Ersatzordner auf
der SSD. Die Erstprüfung ermittelt die USB-/Wechselgerätezuordnung; laufende
Dateiübertragungen prüfen anschließend die Kernel-Mountinstanz ohne tausende
zusätzliche Geräteabfrageprozesse.

Das Installationssystem formatiert keine Datenplatte automatisch. Das
unterstützte Datenformat ist **ext4**, optional nach manuellem LUKS-Entsperren.
Eine einzelne HDD entkoppelt die Daten vom Laptop, ist aber keine zweite Sicherung.
`restic` ist als Werkzeug vorgesehen; ein externes Sicherungsziel und eine
automatische Restic-Richtlinie sind noch nicht eingerichtet.

## Schnellstart für die Entwicklung

Mit installierten deklarierten Debian-Python-Abhängigkeiten, ohne Installation
des Projektpakets und ohne sudo:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m offlinewerk --config /tmp/offlinewerk-host.json serve
```

Der Server zeigt zunächst die echte, noch nicht konfigurierte Einrichtung. Er
legt keine simulierte HDD an. Für den grafischen Zugriff in einem zweiten
Terminal desselben Desktopbenutzers:

```bash
PYTHONPATH=src python3 -m offlinewerk --config /tmp/offlinewerk-host.json open
```

Der Starter liest den kurzlebigen Sitzungsschlüssel und öffnet Firefox mit einem
privaten Profil auf geprüftem temporärem RAM-Speicher. Private Starts setzen eine
bestandene aktuelle Speicherprüfung voraus. Die Konfigurationsdatei im
Beispiel ist nur eine lokale Laufwerkszuordnung, keine Datenbank.

## Bauen und installieren

```bash
bash scripts/build-deb.sh dist
```

Verwende ein neues oder leeres Verzeichnis `dist`. Der Befehl erzeugt alle 18
getrennt versionierten Pakete, `packages.json` und ihr genaues Quellarchiv ohne
root oder Netzwerkzugriff. [Komponentenpakete](COMPONENT_PACKAGES.de.md) erklärt
Zuständigkeiten und signierte Bündel für unabhängige Updates.
Installation, Erststart und Dienste: [INSTALL](../INSTALL.de.md).
ISO-Build in einer separaten Debian-13-VM: [BUILD](BUILD.de.md).
CoMaps-Bereitstellung und Weltarchiv: [WORLD_MAPS](../WORLD_MAPS.de.md).

Wichtige Befehle nach der Installation:

```bash
offlinewerk status
offlinewerk doctor
offlinewerk update
offlinewerk rclone-config
offlinewerk cloud-sync
offlinewerk world plan
offlinewerk world update
offlinewerk world status
offlinewerk app navigation
```

Die Quellen und Cloud-Aufträge werden in der lokalen Oberfläche ausgewählt.
Der Weltkartenplan zeigt vor dem Download Dateizahl und Gesamtgröße. Die
Cloud-Zugangsdaten werden ausschließlich im interaktiven rclone-Assistenten
auf der Datenplatte gespeichert. Keine Geheimnisse, privaten Dateien,
Kartenarchive oder ISOs gehören in Git.

## Stabilität und Pflege

- Ein fester Debian-Codename verhindert einen unbeabsichtigten Distributionswechsel.
- Debian-Sicherheitsupdates bleiben berücksichtigt. Das Live-Profil installiert
  sie bei Netzbetrieb ohne automatischen Neustart; reguläre Systemupdates sind geplant.
- Datenupdates ersetzen keine installierten Programme. Programm- und
  Kartenformat-Kompatibilität werden getrennt geprüft.
- Ein fehlgeschlagener, unvollständiger oder falsch gehashter Download wird nicht aktiv.
- Neue ausführbare Plugins werden nicht aus Inhaltskatalogen geladen.
- Ein Inhalts-Rollback ist implementiert. Ein atomarer A/B-Rollback des gesamten
  Betriebssystems ist kein Bestandteil dieser Version.
- Timer laufen nach der Benutzeranmeldung. Ausgeschaltete Geräte aktualisieren nichts.

Eine Zusage »100 % stabil« wäre unseriös. Die Freigabe erfolgt über konkrete
Prüfungen mit getrenntem Netzwerk, realer Hardware und nachvollziehbarem Bestand.

## Dokumentation und Lizenz

- [Architektur](../ARCHITECTURE.de.md)
- [Build und reproduzierbare Eingaben](BUILD.de.md)
- [Installation und Bedienung](../INSTALL.de.md)
- [Weltkarten, Topografie und Navigation](../WORLD_MAPS.de.md)
- [Freigabe- und Abnahmekriterien](../RELEASE_GATES.de.md)
- [Quellenkatalog und Integrität](../../catalogs/README.de.md)

Der eigene Integrationscode steht unter der [MIT-Lizenz](../../LICENSE). Debian-Pakete,
CoMaps, OpenStreetMap und Wissensarchive behalten ihre jeweiligen Lizenzen und
Quellen-/Attributionspflichten. Der Name und die Identität von CoMaps werden
beibehalten. Git ist für Quellcode, Konfiguration und Prüfbelege zuständig;
der große und persönliche Datenbestand bleibt auf der externen HDD.
