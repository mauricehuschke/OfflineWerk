# Architektur von OfflineWerk

[English](ARCHITECTURE.md) | Deutsch

## Ziel und Grenzen

Eine eigene Integrationsschicht verbindet gepflegte Komponenten auf Debian 13.
Die Komponenten werden nicht neu erfunden: Kiwix liest ZIM, CoMaps liest die
vorbereiteten MWM-Karten einschließlich Routingdaten, rclone exportiert Dateien.
Der Python-Manager koordiniert Speicher, Quellen, Updates und Status.

Hardwareziel: ThinkPad X270, 8 GB RAM, 128-GB-SSD, 2-TB-USB-HDD.
Der Rechner wird nicht zum weltweiten OSM-Render- oder Routinggraph-Buildserver.
Er lädt bereits vorbereitete Datendateien und hält aktive Teile im Speicher.
Raster-MBTiles sind ein zusätzlicher Kartenweg, nicht der Weltkartenkern.

## Prozesse und Vertrauen

| Prozess | Aufgabe | Grenzen |
|---|---|---|
| `offlinewerk serve` | Lokale HTTP-Oberfläche, API und Hintergrundaufträge | Normaler Benutzer, loopback, lokaler Token, Origin-/Host-Prüfung |
| `offlinewerk kiwix` | Kiwix-Supervisor | Nur aktive ZIMs, stoppt bei HDD-Verlust, lädt nach Versionswechsel neu |
| Inhalts-/Cloud-/Kartenjobs | Geprüfte Downloads und Dateiexporte | HDD-Identitätsprüfung, gemeinsame Kernel-Dateisperre, Speicherreserve |
| CoMaps | Darstellung, Suche, Routenberechnung | Festgelegte App-/Runtime-Commits, passende Kartenserie, Offline-Start ohne Netzfreigabe |
| APT und kontrollierter CoMaps-Installer | Betriebssystem/Programme | Separate bewusste Administration; keine Root-Kommandos aus der Web-API |

Der lokale Token liegt im privaten Laufzeitverzeichnis des angemeldeten Benutzers.
Der Desktopstarter übergibt ihn als URL-Fragment; die Oberfläche entfernt das
Fragment und verwendet einen Request-Header. Protokolle enthalten keine
HTTP-Pfade, persönlichen Dateinamen oder Tokens. Der Dateidownload-Endpunkt gibt
`config`, `state` und `recovery` nicht frei. Ein bereits kompromittierter lokaler
Benutzer wird dadurch nicht in eine neue Sicherheitsgrenze eingeschlossen.

## Laufwerksbindung

Die SSD-Datei `~/.config/offlinewerk/host.json` enthält nur Schema,
Mountpfad, Dateisystem-UUID und Bibliotheks-UUID. Auf der HDD liegt alles unter
`<mount>/offlinewerk/`. Die Markerdatei `.identity.json` identifiziert die
Bibliothek unabhängig vom Laptop.

1. `findmnt` und `lsblk` prüfen den exakten Mountpunkt, UUID, ext4, Schreibbarkeit
   und USB-/Wechselgeräteherkunft.
2. Die geprüfte Kernel-Mountinstanz wird zwischengespeichert.
3. Während großer Übertragungen werden `/proc/self/mountinfo`, Gerätekennung und
   Bibliotheksmarker erneut geprüft. Mountwechsel brechen laufende Zugriffe ab.
4. Vor Mutationen schützt `flock` den gemeinsamen Datenzustand vor parallel
   gestarteten CLI-, Timer- und Webaufträgen.

Verwaltete Pfade erlauben keine Traversals und keine beliebigen Symlinks.
Der CoMaps-Starter darf ausschließlich selbst erzeugte, geprüfte Verweise aus
seinem privaten Arbeitsprofil auf die aktive, im Flatpak schreibgeschützt
eingebundene Kartengeneration anlegen. Das ist eine explizite App-Integration,
keine Aufweichung der allgemeinen Datei-/Download-API.

Die Software kann physisches Abziehen nicht verhindern. Offene Dateien,
Dateisystem-Journaling und USB-Controller haben reale Ausfallgrenzen. Geplantes
Entfernen erfolgt nach dem Beenden der Anwendungen über die Laufwerksverwaltung.

## Inhaltszustand und Aktivierung

Große Inhalte liegen in unveränderlichen Versionsverzeichnissen. `state/content.json`
referenziert die aktive und vorige Fassung. Download und Formatprüfung erfolgen
vor dem atomaren Austausch dieser kleinen Zustandsdatei. Ein Crash vor der
Aktivierung lässt die alte Fassung maßgeblich; verifizierte, noch nicht
referenzierte Dateien können beim nächsten Lauf wiederverwendet werden.

Bei Kiwix stammt SHA-256 aus den über HTTPS bezogenen Metalink-Metadaten. Das ist
keine zusätzlich unabhängige Herausgebersignatur. Bei CoMaps wird der Regionskatalog
mit dem im geprüften Quellstand hinterlegten Ed25519-Schlüssel verifiziert. Die
publizierten Dateihashes sind SHA-1; OfflineWerk prüft sie zusammen mit exakten
Größen und protokolliert zusätzlich selbst berechnete SHA-256-Werte. Die Verfahren
werden im Status und in den Unterlagen nicht gleichgesetzt.

Eine neue Weltkartengeneration wird erst aktiviert, wenn alle eindeutigen Dateien
des signierten Katalogs einschließlich Weltbasis und Küsten geprüft vorliegen.
Eine halbe Welt ist kein erfolgreicher Gesamtstand. Katalogserie und installierte
App-Version müssen zum gepflegten Kompatibilitätsprofil passen. Unbekannte
zukünftige Kartenserien werden nicht automatisch freigeschaltet.

## Cloud-Semantik

`rclone copy` läuft ausschließlich von einem vorkonfigurierten Remote auf die HDD.
Geänderte lokale Vorgängerfassungen landen in einem eigenen `history/<run>`-Ordner.
Remote-Löschungen werden nicht als lokale Löschanweisung gespiegelt. Ein Cloudlauf
ist eine Folge von Dateioperationen, kein atomarer Snapshot sämtlicher Dateien.
Ein Teilerfolg ist kein neuer vollständiger Sicherungsstand.

Cloud-native Dokumente, E-Mails, Datenbanken, Fotoalben und Notizdienste können
besondere Exportformate benötigen. Der Anbieter muss konkret geprüft werden.
Tokens und rclone-Konfiguration bleiben auf der HDD mit Besitzerrechten.
Eine zusätzliche physische Sicherung bleibt notwendig, wenn Plattenverlust
abgedeckt werden soll; Versionsordner auf derselben HDD erfüllen das nicht.

## Betriebsmodell

Die Dienste und Timer sind systemd-User-Units. Erst eine Anmeldung startet den
Stack. Das ist bewusst ein Desktopgerät, kein unbetreuter Server vor dem Login.
Die Verwaltung kann ohne angeschlossene HDD starten; Datenfunktionen bleiben
gesperrt. Kiwix wartet auf einen registrierten Bestand.

Inhaltsfrische und Systemstabilität sind getrennt. Sicherheitskorrekturen von
Debian bleiben vorgesehen. Neue Anwendungsversionen, Kartenformatwechsel und
Distributionsupgrades benötigen eine erneute praktische Freigabe. Ein kompletter
Offline-APT-Spiegel, reproduzierbar identische ISOs über verschiedene Tage und
A/B-Systempartitionen sind noch keine implementierten Produkteigenschaften.

## Primäre technische Quellen

- https://live-team.pages.debian.net/live-manual/html/live-manual.en.html
- https://manpages.debian.org/trixie/systemd/systemd.unit.5.en.html
- https://manpages.debian.org/trixie/systemd/systemd.timer.5.en.html
- https://rclone.org/commands/rclone_copy/
- https://www.comaps.app/support/how-can-i-host-a-custom-map-server-for-downloads/
- https://www.comaps.app/support/which-data-sources-does-comaps-use/
- https://github.com/comaps/comaps

Recherche-/Entwicklungsstand: 1. Dezember 2026. Die exakt ausgewählten
CoMaps-Commits und Metadatenbelege liegen im Repository.
