# Weltkarten, Offline-Routing und Outdoor-Darstellung

[English](WORLD_MAPS.md) | Deutsch

## Was dieser Baustein bereitstellt

Der Weltkartenadapter lädt **alle eindeutigen Kartenregionen aus dem signierten CoMaps-Manifest**, einschließlich `World.mwm` und `WorldCoasts.mwm`. Die beiden World-Dateien allein sind lediglich Übersichtskarten. Die regionalen MWM-Dateien enthalten die detaillierten Kartendaten und die von CoMaps verwendeten Such- und Routinginformationen. Der Adapter erzeugt keine eigenen Planet-Routinggraphen auf dem X270 und ruft keine öffentlichen OSM-Rasterkachelserver massenhaft ab.

CoMaps ist die ausgewählte Kartenanwendung. Die offizielle Anwendung beschreibt Offline-Suche, Offline-Routenberechnung zu Fuß, per Fahrrad und im Auto sowie einen Outdoor-Modus mit Wegen, Wasserstellen, Gipfeln und Höhenlinien. Die Linux-Oberfläche hat noch nicht den vollständigen Funktionsumfang der Mobilversionen. Der vollständige Datenbestand, die tatsächliche Kartenanzeige, eine grenzüberschreitende Route und gegebenenfalls laufende GNSS-Navigation sind getrennte Abnahmepunkte.

**„Vollständig“ bedeutet hier vollständig gegenüber dem ausgewählten veröffentlichten Manifest.** Es bedeutet keine lückenlose Erfassung jeder Straße und jedes Wanderwegs auf der Erde, keine überall gleich aufgelösten Höhenlinien, keinen zusätzlichen weltweiten Höhenraster, keine garantierte Polabdeckung und keine Satellitenbilder. Datenqualität, Höhenlinienauflösung und Routingmöglichkeiten hängen von Region, OSM-Erfassung und CoMaps-Ausgabe ab. Eine Route über einen nicht verbundenen Verkehrsgraphen oder über einen Ozean wird durch zusätzliche Dateien nicht automatisch möglich.

## Tatsächlich geprüfter Anbieterstand

Am **1. Dezember 2026** wurden ausschließlich kleine Anbieter-Metadaten abgerufen und mit dem implementierten Adapter geprüft. Kein Weltkartenarchiv wurde in der Entwicklungsumgebung heruntergeladen.

| Merkmal | Beobachteter Wert |
|---|---|
| Geprüfte App-Ausgabe | CoMaps `v2026.11.07-16` |
| Zugehöriger Git-Commit | `fd11cc6f2256443d4d69112a3c22299d4e0664ce` |
| Festgelegte Kartenserie | `2026.10.27` |
| Mindest-Kartenversion der App | `261105` |
| Vom Metaserver gemeldete aktuelle Ausgabe dieser Serie | `261122` |
| Manifestzeilen mit Dateien | 1.166 |
| Eindeutige Dateinamen nach Deduplizierung | **1.161** |
| Exakte Gesamtgröße der eindeutigen Dateien | **100.024.241.944 Byte**, etwa **93,15 GiB** |
| SHA-256 des geprüften Rohmanifests | `b066572f0fd8ad9caa93d8930935c113f4d46cb470a3974d73be327ccb948c56` |

Fünf territoriale IDs sind im Länderbaum mehrfach einsortiert. Der Adapter lädt jede identische Datei einmal und lehnt widersprüchliche Angaben zur selben ID ab. Die angegebenen Größen sind eine Momentaufnahme. `world plan` berechnet für einen späteren Anbieterstand erneut die genaue Summe aus dem signierten Manifest.

Die 2-TB-HDD bietet dafür grundsätzlich reichlich Kapazität, sofern der übrige Datenbestand genügend Platz lässt. Eine Aktualisierung hält die aktive Generation vollständig vor und benötigt zusätzlich die neue Generation sowie **20 GiB freie Reserve**. Weitere alte Generationen werden nicht automatisch gelöscht. Für zwei ungefähr gleich große Ausgaben dieses Stands sind daher ungefähr 206 GiB einschließlich Reserve einzuplanen; zusätzlich kommen Wissen, eigene Dateien, Cloud-Versionen und Anwendungsprofile hinzu.

## Ablauf

```bash
offlinewerk world plan
offlinewerk world status
offlinewerk world update
offlinewerk world status
offlinewerk app navigation
```

`plan` lädt das Metadatenverzeichnis für **genau die im installierten Freigabeprofil festgelegte Kartenserie**. Anschließend werden `countries.txt` und dessen Ed25519-Signatur geladen und geprüft. Ein bestätigter Plan liegt auf der HDD in `state/world-plan.json`. Er enthält Dateiliste, Dateizahl, exakte Gesamtgröße, Versionsnummer und Integritätsangaben.

`update` verwendet diesen gespeicherten Plan. Es wechselt nicht unbemerkt auf eine inzwischen veröffentlichte andere Ausgabe und wählt keine Regionen aus. Für eine neue Ausgabe zuerst erneut `plan` ausführen. Ein Plan vor dem in der App gebündelten Mindest-Kartendatum wird ebenso abgelehnt wie eine andere Kartenserie. Eine neue Kartenserie benötigt ein geprüftes neues Anwendungsprofil.

Das Vorbereiten der HDD ist auch ohne bereits installierte CoMaps-Laufzeit möglich. Ein erfolgreich geladener Datenbestand erhält den Bereitschaftsstatus erst, wenn die separat installierte Anwendung und ihre Runtimes dem freigegebenen Profil entsprechen. Die Runtimeprüfung muss die tatsächlichen Flatpak-Commits abfragen; eine veraltete Installationsquittung allein genügt nicht.

Eine Rückkehr verwendet die vollständige vorherige Generation:

```bash
offlinewerk world rollback
```

Vor der Rückkehr werden sämtliche Dateien gegen den veröffentlichten SHA-1 und den gespeicherten eigenen SHA-256 geprüft. Das kann bei etwa 100 GB auf einer HDD längere Zeit dauern. Deshalb läuft die Rückkehr in der Weboberfläche als Hintergrundauftrag. Eine alte Generation unterhalb des Mindest-Kartendatums der inzwischen freigegebenen App kann nicht aktiviert werden.

## Integrität und Unterbrechungen

Die Vertrauenskette verwendet einen im geprüften Quellstand veröffentlichten Ed25519-Schlüssel. `countries.txt.sig` ist eine 64-Byte-Signatur. Debian-OpenSSL prüft diese Signatur vor der Übernahme eines Manifests; temporäre Prüfdateien liegen auf der HDD. Das signierte Manifest liefert für jede Karte die exakte Bytezahl und einen Base64-kodierten SHA-1-Digest. Der Adapter prüft beides vollständig und berechnet zusätzlich einen eigenen SHA-256 für spätere lokale Prüfungen.

Der eigene SHA-256 wird **nicht als veröffentlichter Anbieter-SHA-256 ausgegeben**. Die Anbieterprüfung beruht auf dem signierten SHA-1-Manifest. Der zusätzlich berechnete SHA-256 dokumentiert die lokal geprüften Bytes und dient späteren Integritätskontrollen.

Downloads laufen seriell und benötigen keinen kompletten Kartenbestand im Arbeitsspeicher. Ein abgebrochener Download bleibt als `.part` auf der HDD. Die Wiederaufnahme akzeptiert nur einen konsistenten HTTP-Range und eine zum signierten Manifest passende Größe; anschließend wird die ganze Datei geprüft. Vollständig vorhandene, aber beschädigte Teildateien werden nach `staging/comaps-rejected/` verschoben. Dort bleiben sie zur nachvollziehbaren manuellen Bereinigung erhalten und werden nie Teil einer aktiven Generation.

Erst wenn **alle** eindeutigen Manifestdateien vorhanden und geprüft sind, wird das Kandidatenverzeichnis in den Snapshotbereich verschoben. Ein atomar ersetzter Zustand in `state/world.json` entscheidet über die aktive Generation. Netzwerkfehler, eine falsche Prüfsumme, eine volle HDD oder eine fehlgeschlagene Zustandsübernahme lassen die vorherige aktive Generation bestehen. Ein bereits fertig geschriebenes, aber noch nicht aktiviertes Verzeichnis kann beim nächsten Versuch erneut geprüft und übernommen werden.

`status` prüft die kleinen Metadaten auf Konsistenz: Manifestidentität und Hash, Signaturbeleg, vollständige Dateiliste mit veröffentlichten Hashes, Summen und lokale SHA-256-Formate. Außerdem prüft es Vorhandensein und Größe der aktiven Dateien. Es liest nicht bei jedem UI-Poll 100 GB erneut. Vollständige Dateiprüfungen erfolgen beim Download, bei `update` einer bereits vorhandenen Generation und vor `rollback`. Ein bekannter fehlgeschlagener Integritätstest der aktiven Generation verhindert den Bereitschaftsstatus.

## Trennung von SSD und HDD

| Ort | Inhalt |
|---|---|
| SSD: `/usr/share/offlinewerk/profiles/comaps.json` | Geprüfte App-, Runtime-, Schlüssel- und Kartenserienvorgaben |
| SSD: `/var/lib/offlinewerk/comaps-installed.json` | Installationsquittung, keine Karten |
| SSD: Flatpak-Systeminstallation | CoMaps-Programm und gepinnte Runtimes |
| HDD: `maps/comaps/plans/<Generation>/` | Verifiziertes Rohmanifest und Signatur |
| HDD: `staging/comaps/<Generation>/` | Unvollständige Kandidatengeneration |
| HDD: `staging/comaps-rejected/` | Zurückgewiesene Teildateien |
| HDD: `maps/comaps/snapshots/<Generation>/` | Vollständige Generation mit flach liegenden `.mwm`-Dateien, `countries.txt`, `countries.txt.sig` und `verification.json` |
| HDD: `state/world*.json` | Plan, Fortschritt, Aktivierung und Fehlerstatus |
| HDD: getrenntes CoMaps-Profil | Einstellungen, Lesezeichen, Tracks, Indizes und vom Starter angelegte Verknüpfungen |

CoMaps darf den Snapshotbereich **nur lesend** sehen. Sein eigener Dateiverwalter kann ältere Länderversionen löschen; deshalb darf kein gemeinsames beschreibbares Verzeichnis mit allen Manager-Generationen als App-Datenpfad übergeben werden.

Der Starter verwendet stattdessen einen getrennten beschreibbaren HDD-Profilpfad. Unter dessen numerischem Kartenversionsverzeichnis zeigen einzelne `.mwm`-Symlinks auf die nur lesend freigegebene aktive Generation. Die Linux-Dateierkennung des geprüften CoMaps-Quellstands folgt solchen Dateisymlinks. Der Profilordner selbst bleibt beschreibbar, damit die Anwendung zusätzliche Indizes neben den Karten anlegen kann. Einstellungen werden über die XDG-Pfade und der Karten-/Lesezeichenarbeitsbereich über `MWM_WRITABLE_DIR` auf die HDD gelegt. Der Schutz muss durch die Flatpak-Freigaben durchgesetzt werden; Dateimodus 0400 allein verhindert keine absichtliche Änderung durch den Dateieigentümer.

## Status für CLI und Oberfläche

`ready` ist nur bei einer vollständigen aktiven Generation, gültigen Metadaten und einer passenden tatsächlich installierten Laufzeit wahr. Es ersetzt keine praktische Abnahme der Anzeige, Routenführung oder GNSS-Anbindung.

- `file_count`, `count`, `missing_count`, `total_bytes`, `present_bytes`, `missing_bytes` beziehen sich auf die aktive Generation. Falls noch keine aktiv ist, liefern Planumfang und null aktive Dateien die Ausgangslage.
- `downloaded_count` und `downloaded_bytes` beschreiben vollständig geprüfte Dateien der vorbereiteten Plangeneration. Sie werden nie als aktive Dateien gezählt.
- `plan` enthält die Zusammenfassung des zuletzt geprüften Plans, insbesondere Version, Serie, Umfang, Manifest-Hash und Prüfzeit.
- `active_path` und `previous_path` sind relative Pfade unter dem registrierten HDD-Datenbereich.
- `reader_test_required` bleibt wahr: Der Adapter führt selbst keine grafische CoMaps-Abnahme aus.

## Noch notwendige Offline-Abnahme

Auf dem Zielgerät oder einer repräsentativen Debian-Installation sind nach dem vollständigen Download mindestens Kartenanzeige bei abgeschaltetem Netzwerk, Ortssuche, eine lokale und eine grenzüberschreitende Route, Outdoor-Darstellung mit Höhenlinien in einer geeigneten Region, Persistenz von Lesezeichen und Startverweigerung bei fehlender HDD zu prüfen. Positionsbestimmung während der Bewegung benötigt eine tatsächlich vorhandene Offline-GNSS-Quelle; ein X270 erhält durch die Karteninstallation keinen GPS-Empfänger.

Der Bestand kann alle veröffentlichten Dateien enthalten und trotzdem fachliche Datenlücken haben. Eine hundertprozentige Stabilitätszusage oder die Behauptung einer bereits getesteten weltweiten Navigation wäre ohne diese Abnahme falsch.

## Primärquellen

- Offizielle CoMaps-Funktionen: <https://www.comaps.app/>
- Eigene Server und Spiegelung: <https://www.comaps.app/support/how-can-i-host-a-custom-map-server-for-downloads/>
- Kompatibilitätsserien und eigener Downloadserver: <https://www.comaps.app/support/how-can-i-set-a-custom-map-server-for-downloads/>
- Metadaten der Serien: <https://cdn-us-1.comaps.app/meta/maps.json>
- Geprüftes Rohmanifest: <https://cdn-fi-1.comaps.app/maps/2026.10.27/261122/countries.txt>
- Zugehörige Signatur: <https://cdn-fi-1.comaps.app/maps/2026.10.27/261122/countries.txt.sig>
- Schlüssel und Kartenserie im gepinnten Quellstand: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/private.h>
- Manifestprüfung und Versionenbereinigung: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/storage/storage.cpp>
- Kartenverzeichnisse und Indizes: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/local_country_file_utils.cpp>
- Linux-Verzeichnisse: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/platform_linux.cpp>
- Dateisymlink-Erkennung: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/platform_unix_impl.cpp>
- MWM-Generator und eingebettete Routingdaten: <https://github.com/comaps/comaps/blob/main/tools/python/maps_generator/README.md>
- Höhenlinien und regionale Datengrundlagen: <https://github.com/comaps/comaps/blob/main/docs/ISOLINES.md>
- Karten- und zusätzliche Datenattributionen: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/data/copyright.html>
- Offizielle Flathub-Builddefinition: <https://github.com/flathub/app.comaps.comaps/blob/master/app.comaps.comaps.yml>

Das Archiv bewahrt die CoMaps-/OpenStreetMap-Attributionen der Anwendung. Die veröffentlichten OSM-basierten Kartendaten werden in der CoMaps-Attribution unter ODbL geführt; zusätzliche Höhen-, Wikipedia- und andere Datensätze haben ihre eigenen dort aufgeführten Attributionsbedingungen. Programm und Runtime werden als CoMaps installiert und nicht umbenannt.
