# Plan für den Ausbau der OfflineWerk-Plattform

[English](PLATFORM_PLAN.md) | Deutsch

**Status: vorgeschlagene Architektur und Umsetzungsplanung, keine implementierten Funktionen.**
Am **1. Dezember 2026** anhand von `main` mit Stand
`e16b16077d3be9420726646276f360fe52b5b096` in
[mauricehuschke/OfflineWerk](https://github.com/mauricehuschke/OfflineWerk) geprüft.
Die Bereinigung nach der Repository-Umbenennung liegt im getrennten, noch offenen
[Pull Request #2](https://github.com/mauricehuschke/OfflineWerk/pull/2).
Dieser Plan führt diese Änderung nicht zusammen, ersetzt den aktuellen
Implementierungsvertrag nicht und belegt keine Hardwareabnahme eines
Distributionsabbilds.

Dieses Dokument gehört zum [Inhalts- und Erste-Hilfe-Plan](CONTENT_PLAN.de.md)
und zum [Cloud2OfflineWerk-Plan](CLOUD_PLAN.de.md). Alle drei Dokumente haben
gepflegte englische und deutsche Fassungen. Die READMEs für Endanwender bleiben
Anleitungen für verfügbare Funktionen; dieser Vorschlag gehört in die
Wartungsdokumentation.

## 1. Produktentscheidung und vorhandene Grundlage

Entstehen soll **OfflineWerk OS**, eine Debian-basierte Distribution mit lokaler
Anwendungsplattform, gemeinsamem Dashboard und portabler externer Datenfestplatte.
Quellcode, Bauanleitungen, Dokumentation, Veröffentlichungsmetadaten und Definitionen
öffentlicher Inhalte bleiben in einem Repository. Ein Fork der Debian-Quellen ist
unnötig: Eigene Pakete, Konfiguration und reproduzierbare Baueingaben setzen auf
der unterstützten Debian-Version auf. Sicherheitsaktualisierungen bleiben auch
bei zurückhaltender Übernahme neuer Funktionen notwendig.

Die zunächst unterstützten Ziele bleiben `pc-amd64` und Raspberry Pi 4 B/5 mit
`arm64`. Das PC-Rezept verwendet Debian 13; das aktuelle Pi-Rezept verwendet das
Debian-basierte Raspberry Pi OS 13 mit seinem modellspezifischen Startverfahren.
Keines verspricht beliebige Laptop-Kompatibilität, alle ARM-Platinen oder ein
universelles Installationsabbild. Siehe [Abbilder bauen](BUILD.de.md) und
[Pi-Zielplattform](RASPBERRY_PI.de.md).

| Bereich | Im geprüften Quellstand vorhanden | Vorgesehene Ergänzung |
|---|---|---|
| Distribution | PC-/Pi-Baurezepte, Docker-Bauumgebung, paketierter Desktop und Startintegration | Vollständiges OfflineWerk-Erscheinungsbild, Veröffentlichungsabnahme und unabhängig versionierte Anwendungspakete |
| Lokale Oberfläche | Deutsche lokale Weboberfläche, Schutz des Loopback-Zugriffs und Einrichtungsassistent | Gemeinsames Dashboard, englische/deutsche Oberfläche, Anwendungsregister und zugängliche gemeinsame Bedienelemente |
| Datenfestplatte | ext4-Registrierung, Dateisystem- und Datenträgeridentität, Ablehnung fehlender/falscher Datenträger | Bestätigte Provisionierung, optionale Verschlüsselung, Strukturmigrationen, sicheres Entfernen und Wiederherstellungshilfe |
| Wissen und Karten | Verwaltete Downloads, unveränderliche Versionen, atomare Aktivierung und vorhandene Kartenintegration | Geprüfte interaktive Inhaltspakete, Anwendungsdatenbanken, abgestimmte Kontingente und unabhängige Inhaltsveröffentlichungen |
| Cloud | Einseitiges `rclone copy`, aufbewahrte ersetzte Dateien und Timer nach Benutzeranmeldung | Anbieterspezifische Einrichtung, dauerhafte Bestandsverzeichnisse/Änderungszeiger, Startabgleich und ausdrückliche Vollständigkeitsprüfungen |
| Medien | VLC bereits in beiden Paketlisten | Offline-Mediathek, Vorschaubilder, Wiedergabelisten, Streaming und Dashboard-Integration |
| Zustand und Updates | Überwiegend JSON-Zustand, vorhandene APT-Verwaltung | SQLite-Zustand je Anwendung und signierte, kompatible Komponentenupdates |

Die in der [Bauanleitung](BUILD.de.md) dokumentierten bisherigen Quellcode- und
Paketprüfungen betreffen die frühere Implementierung. Sie prüfen diesen Vorschlag
nicht. Tatsächliche PC-/Pi-Abbild-Builds, Start- und Installationsnachweise sowie
vollständige zugehörige Quellen der mitgelieferten Flatpak-Anwendungen und
-Laufzeitumgebungen bleiben Veröffentlichungsaufgaben. Der bestehende
[Vertrag](../CONTRACT.de.md) gilt weiter, bis eine Implementierungsänderung
ausdrücklich einen Nachfolger mit Migration einführt.

## 2. Anwendungen und gemeinsames Dashboard

Der Produktname **OfflineWerk** wird durchgängig verwendet. Sichtbare Modulnamen
können übersetzt werden; stabile technische Kennungen bleiben sprachunabhängig.

| Geplante Anwendung | Wesentliche Interaktion | Sinnvolle optionale 3D-Ansicht | Reihenfolge |
|---|---|---|---|
| OfflineWerk Dashboard | Suche, Bereitschaft, letzte Einträge, Datenträgerzustand, Jobs und Updates | Für die Startseite nicht erforderlich | Grundlage |
| OfflineWerk Erste Hilfe | Kurze Notfallansichten, Körpernavigation und eigener Lernbereich | Geprüfte Anatomie und ausgewählte Lernanimationen | Frühe 2D-Fassung; 3D nach Inhaltsfreigabe |
| OfflineWerk Vorsorge | Haushaltspläne, Wasser-/Lebensmittelbestände, Kontakte und Checklisten | Erklärungen zu Ausrüstung und Unterkünften | Früh |
| OfflineWerk Outdoor | Wettervorbereitung, Zelt-/Unterschlupfwissen, Knoten, Brandschutz und Navigation lernen | Aufbau von Unterkünften, Knoten, Geländebeispiele | Ausbau |
| OfflineWerk Wissen | Kiwix-/ZIM-Sammlungen, Dokumente, Lesezeichen und lokale Suche | Erklärmodelle in ausgewählten Lerneinheiten | Frühe Integration |
| OfflineWerk Karten | Abdeckung, gespeicherte Orte/Routen und native CoMaps-Navigation | Optionaler Globus und regionales Gelände zum Lernen | Vorhandene Navigation zuerst |
| OfflineWerk Medien | Musik, Foto-/Videosammlungen, Alben, Wiedergabelisten und Wiedergabepositionen | Optionale Panoramen | Früh |
| OfflineWerk Dateien | Persönliche Dateien finden, ansehen, exportieren und ordnen | Vorschau unterstützter lokaler Modelle | Früh |
| Cloud2OfflineWerk | Anbieter einrichten, Erstimport, Synchronisierung, Historie und Prüfung | Für Kontenverwaltung nicht erforderlich | Früher Kern, Anbieter schrittweise |
| OfflineWerk Reparatur und Energie | Geräteunterlagen, Wartung, Teile, Energiebudgets und Handbücher | Explosionsansichten und ausgewählte Montagemodelle | Ausbau |

Alle Anwendungen erhalten gemeinsame Navigation, Fortschrittsanzeigen, Fehler,
Tastatur-/Touchbedienung, Hilfe, Suchkonventionen und denselben optionalen
Three.js-Bausteinsatz. Interaktivität bedeutet nützliche Entscheidungen, lokale
Einträge und verständliche Rückmeldungen; 3D kommt dort zum Einsatz, wo räumliche
Erklärungen helfen. Native Programme wie VLC, CoMaps, LibreOffice und Kiwix bleiben
als eigenständige Ursprungsanwendungen erkennbar und werden über kontrollierte
Starter eingebunden. Ihre Oberflächen werden dadurch nicht automatisch zu
Three.js-Webanwendungen.

Die Startseite zeigt Notfallzugang, Datenträgerzustand, installierte Sammlungen,
Suche, Medien, Cloud-Jobs und Updates, ohne auf Scans oder Synchronisierung zu
warten. Der Bereitschaftsstatus unterscheidet **nicht installiert**,
**unvollständig**, **lokal geprüft**, **letzte erfolgreiche Prüfung**,
**Überprüfung fällig** und **nicht verfügbar**. Ein fertiger Download belegt weder
benutzbare Navigation noch eine vollständige Cloud-Sicherung oder medizinisch
freigegebene Anleitungen. Der Status bezieht sich auf die ausgewählten Sammlungen
und Konten.

Die globale Suche nutzt unterstützte Anwendungsschnittstellen und neu aufbaubare
Indizes; sie liest oder verändert nicht unmittelbar die private Datenbank einer
anderen Anwendung. Ergebnisse behalten Quelle, Ausgabe und Freigabekontext.
Notfallanleitungen haben einen direkten Zugang, der weder Suche noch Anmeldung,
3D-Initialisierung oder Video voraussetzt.

## 3. Laufzeit, Anwendungsgrenzen und Datenbanken

Ausführbarer Code wird über Debian-Pakete auf der SSD installiert, beispielsweise
`offlinewerk-core`, `offlinewerk-app-media`, `offlinewerk-app-first-aid` und
`offlinewerk-connector-onedrive`. Dies sind vorgeschlagene Paketnamen, keine
bereits verfügbaren Pakete. Jedes deklariert Startpfad, API-Anforderungen,
Datenschema, Fähigkeiten, unterstützte Architekturen, Inhaltskanäle und
Funktionsprüfung.

Der lokale Server bleibt ohne erhöhte Rechte; Loopback- und Herkunftsprüfungen
bleiben erhalten. Eng begrenzte privilegierte Helfer übernehmen ausschließlich
konkrete Systemaktionen. Anwendungsprozesse starten bei Bedarf. Ein kleiner
gemeinsamer Kern verwaltet Register, Jobs, Verfügbarkeit, verteilte Suche und
Update-Transaktionen, statt für jede Anwendung einen großen Dienstestapel zu
betreiben. Freigabe im lokalen Netzwerk ist eine spätere Funktion mit eigener
Zugriffskonzeption.

Oberflächenressourcen werden beim Release gebaut und lokal ausgeliefert.
Endanwender benötigen weder Node.js-Entwicklungsserver noch Paketdownloads zur
Laufzeit, CDN, extern gehostete Schrift oder entfernten Rendering-Dienst.
Ausführbare Erweiterungen werden nicht von einer beschreibbaren Datenfestplatte
geladen. SQLite-Zustand, Three.js-Ressourcen und ein paketierter Update-Prüfer
erfordern einen überprüften Nachfolger des heutigen Vertrags mit
Standardbibliothek und JSON.

Jede Anwendung besitzt eine unabhängige SQLite-Zustandsdatenbank. Jede
Cloud-Konnektorinstanz besitzt zusätzlich eine Datenbank für Kontobestand und
Änderungszeiger. Drei Informationsarten bleiben getrennt:

- **Maßgeblicher persönlicher Zustand:** Notizen, Vorräte, Lesezeichen,
  Wiedergabelisten, Synchronisierungszeiger und übernommene lokale Änderungen.
- **Neu aufbaubare Daten:** Suchindizes, Vorschaubilder, Wellenformen und Caches.
- **Unveränderliche geprüfte Pakete:** versionierte, nur lesbare
  Inhaltsdatenbanken, Dokumente, Modelle und Lektionen. Große Medien bleiben
  gewöhnliche Dateien statt Datenbank-BLOBs.

Ein kontrollierter Schreiber und kurze Transaktionen arbeiten auf dem registrierten
lokalen ext4-Datenträger. Ausgangspunkt sind Rollback-Journale und
`synchronous=EXTRA`; WAL wird erst bei belegtem Bedarf und geprüfter paketierter
SQLite-Version eingeführt. SQLite beschreibt
[das Synchronisationsverhalten](https://www.sqlite.org/pragma.html#pragma_synchronous)
und [WAL-Begleitdateien sowie Einschränkungen bei Netzwerkdateisystemen](https://www.sqlite.org/wal.html).
Aktive Datenbanken gehören nicht auf SMB-/NFS-Freigaben. Eine geöffnete Datenbank
wird nicht wie eine gewöhnliche geschlossene Datei kopiert. Dafür dient die
[SQLite-Backup-API](https://www.sqlite.org/backup.html), gefolgt von einer Prüfung
der Sicherung. Getrennte Anwendungsdatenbanken regeln Zuständigkeiten; sie belegen
keine starke Abschottung von Code unter demselben Betriebssystembenutzer.

Die Migration erfasst vorhandenes JSON und Pfade, erstellt eine konsistente
Sicherung, importiert in eine neue Datenbank, prüft Mengen und Referenzen und
schaltet mit dauerhaftem Journal die maßgebliche Datenquelle um. Die alte
Darstellung bleibt bis zur Abnahme erhalten. Dauerhaftes doppeltes Schreiben wird
vermieden. Additive Migrationen werden bevorzugt; lesbare und beschreibbare
Schemabereiche werden deklariert. Eine Rückkehr zur vorherigen Anwendungsversion
darf keine Datenbank still zurücksetzen und dadurch seit dem Update entstandene
persönliche Änderungen verwerfen. Browserspeicher ist nur Cache, niemals die
einzige maßgebliche Kopie.

## 4. Portable Datenstruktur und Speichervertrag

Das registrierte Stammverzeichnis bleibt `<mount>/offlinewerk/`; `<mount>` wird
anhand geprüfter Dateisystem- und Datenträgeridentitäten ermittelt, nicht über einen
angenommenen Gerätenamen wie `/dev/sdb`. Die folgende versionierte Struktur ist
ein Vorschlag, keine durch diese Planung ausgeführte Verzeichnismigration.

| Pfad unterhalb des Stammverzeichnisses | Zweck |
|---|---|
| `.identity.json`, `layout.json` | Vorhandene Datenträgeridentität sowie geplante Strukturversion und Migrationsprotokoll |
| `apps/<app-id>/state/state.sqlite` | Persönlicher Zustand in Verantwortung der Anwendung |
| `apps/<app-id>/packs/<pack-id>/<version>/` | Unveränderliche geprüfte Inhalte, optional nur lesbare `content.sqlite`, Modelle und Lernmedien |
| `apps/<app-id>/cache/`, `profiles/`, `exports/`, `logs/` | Neu aufbaubare Daten, native/Browserprofile, Benutzerexporte und begrenzte Anwendungsprotokolle |
| `apps/<connector_id>/instances/<connection_id>/` | Konnektorinstanz mit `state.sqlite`, `files/`, `versions/`, `staging/` und Metadatenexporten |
| `library/documents/`, `music/`, `pictures/`, `videos/`, `recordings/` | Vom Benutzer verwaltete Medien- und Dokumentenbibliothek |
| `knowledge/`, `maps/` | Vorhandene native Wissens- und Kartensammlungen, über eine ausdrückliche Migration erhalten |
| `system/catalog/`, `updates/`, `jobs/`, `health/` | Gemeinsame lokale Kataloge, Update-Nachweise, Jobdatensätze und Zustandsübersichten |
| `security/vault/` | Portable verschlüsselte Zugangsdatenablage; Geheimnisreferenzen bleiben von Katalogen getrennt |
| `staging/`, `recovery/`, `exports/` | Begrenzter gemeinsamer Zwischenspeicher, Wiederherstellungsgenerationen und Benutzerexporte |

Bei gruppierten Zeilen teilen nachfolgende Verzeichnisnamen das vorhergehende
Elternverzeichnis: `music/` bedeutet beispielsweise `library/music/`, `jobs/`
bedeutet `system/jobs/`. Die bisherigen Pfade `cloud/<profile>/`, `config/`,
`state/` und `work/` benötigen einen ausdrücklichen Migrationsplan je Version.
Vorhandene Dateien werden, soweit sicher, registriert oder verschoben. Einrichtung
darf weder den Speicherverbrauch verdoppeln noch beiläufig historische Daten
löschen. Cloud-Dateien können über indizierte Referenzen in der Mediathek erscheinen,
ohne eine weitere vollständige Kopie anzulegen.

Die SSD enthält Betriebssystem, Pakete, Laufzeitumgebungen, eingebettete
Vertrauensanker, minimale Hostbindung und geschützten Zustand gegen das erneute
Einspielen alter Updates. Persönliche Einträge, Cloud-Zugangsdaten, Inhalte,
Indizes, Downloads und Medien bleiben auf der HDD. Anwendungsprofile liegen dort
oder werden bei fehlender HDD flüchtig angelegt. Browsercaches, Absturzabbilder
und Swap gehören zur selben Regel: zram beziehungsweise kein unverschlüsselter
dauerhafter Swap werden bevorzugt. HDD-exklusive persönliche Daten dürfen nicht
versprochen werden, während sie in eine ungeschützte SSD-Swapdatei gelangen können.

Fehlt die HDD, wird ihr Zustand angezeigt; unter einem leeren Einhängepunkt werden
keine Ersatzdaten geschrieben. **Eine optionale kleine geprüfte Notfallbibliothek
auf der SSD** benötigt ausdrückliche Zustimmung, festgelegten Umfang und Größe,
separates Update-Verhalten und eine Entfernungsmöglichkeit. Sie bleibt standardmäßig
ausgeschaltet und ist die einzige vorgeschlagene Ausnahme für Inhalte; persönliche
medizinische Unterlagen bleiben auf der HDD. Ohne diese Option sind ausführliche
Erste-Hilfe-Inhalte bei nicht verfügbarer HDD ebenfalls nicht verfügbar.

Portabilität bedeutet, dass ein zweiter unterstützter OfflineWerk-Host den
Datenträger nach Prüfung von Identität, Besitzrechten, Verschlüsselung und Schemata
neu anbinden kann. Gleichzeitige Schreiber auf zwei Computern sind damit nicht
gemeint. Eine externe Festplatte ist keine Sicherung ihrer selbst: Backup/Export
und Wiederherstellung auf ein zweites unabhängiges Gerät müssen auch
Verschlüsselungswiederherstellung und Datenbankprüfung abdecken.

## 5. Festplatteneinrichtung und bestätigte Provisionierung

Der Assistent trennt **vorhandenen geeigneten Datenträger verwenden**, **Daten
von vorhandenem Datenträger importieren** und **Datenträger vorbereiten**.
Erkennung und Vorschau lesen ausschließlich. Für die Vorbereitung sind GPT und
ext4 vorgesehen; LUKS2-Verschlüsselung ist eine ausdrückliche Wahl einschließlich
Folgen für Start, Entsperrung und Wiederherstellung. Nicht unterstützte Dateisysteme
benötigen einen Migrations-/Sicherungsplan statt eines Versprechens verlustfreier
Umwandlung an Ort und Stelle.

Vor dem Formatieren werden Modell, Seriennummer oder eine andere zuverlässige
Kennung, Größe, Partitionen, Einhängepunkte und die genaue Aktion angezeigt.
Eine ausdrückliche Bestätigung der zerstörenden Aktion wird an diesen Datenträger
gebunden; erhöhte Rechte werden separat autorisiert. Weder Countdown noch frühere
pauschale Zustimmung oder automatischer Wiederholungsversuch beim Start ersetzen
diese Bestätigung. Abbrechen muss vor jeder zerstörenden Aktion möglich sein.

UDisks/polkit wird über einen begrenzten Helfer verwendet. Ein kurzlebiger
Aktionsplan wird an aktuelle Geräteidentität und Gerätehierarchie gebunden und
unmittelbar vor Ausführung erneut geprüft. Systemdatenträger samt über- und
untergeordneten Geräten, aktiver Swap, RAID-/LVM-Mitglieder, belegte Dateisysteme,
geänderte Geräte und uneindeutige Identitäten werden abgelehnt. Die Webanwendung
erhält keine allgemeine Root-Shell. Die Vorschau darf niemals `Format` aufrufen:
Laut UDisks kann `dry-run-first` erst nach vorherigen Löschschritten ausgeführt
werden und ist daher keine sichere Simulation der Gesamtaktion. Siehe
[Block-Schnittstelle](https://storaged.org/doc/udisks2-api/2.10.0/gdbus-org.freedesktop.UDisks2.Block.html)
und [Autorisierungsaktionen](https://storaged.org/doc/udisks2-api/latest/udisks-polkit-actions.html).

Nach erfolgreicher Vorbereitung werden Dateisystem, Struktur, Identitäten und
Besitzrechte geprüft beziehungsweise angelegt, der Datenträger registriert und
ein kleiner geprüfter Schreib-/Lesetest ausgeführt. Nach Fehlern wird nur anhand
protokollierter sicherer Stufen fortgesetzt; zerstörende Schritte werden nicht
automatisch wiederholt. Sicheres Entfernen stoppt Jobs, schließt
Datenbankverbindungen, schreibt Puffer und hängt das Dateisystem aus. Verhindert
ein Leser oder Schreiber das Entfernen, wird dieser benannt, statt das Aushängen
zu erzwingen. Physisches Abziehen oder Stromverlust bleiben zu prüfende Fehlerfälle;
SQLite allein kann sie nicht beseitigen.

## 6. Umsetzungsplan für Three.js und Medien

Eine festgelegte Three.js-Version wird mit passenden Erweiterungen und sämtlichen
Schriften, Shadern, Texturen, GLB-/glTF-Modellen sowie benötigten Decoder-/WASM-
Abhängigkeiten lokal ausgeliefert. Modelle werden auf nicht deklarierte externe
URLs geprüft; eine restriktive Inhaltsrichtlinie gilt. Der aktuelle
[WebGLRenderer benötigt WebGL 2](https://threejs.org/docs/pages/WebGLRenderer.html);
WebGL-1-Unterstützung endete mit r163. Hardwarespezifikationen allein belegen
nicht, dass die tatsächliche Firefox-/Mesa-Kombination einen funktionierenden
Renderer bereitstellt. X270 und jedes unterstützte Pi-Modell werden einschließlich
Kontextverlust und Software-Rendering geprüft.

Vorläufige technische Budgets sind eine aktive 3D-Szene, zunächst ungefähr
1280×720 Renderauflösung, ein Interaktionsziel von 30 fps, etwa 128 MiB für
Geometrie/Texturen und maßvolle 1K-/2K-Texturen. Dies sind zu messende Ziele,
keine Hardwareergebnisse. Szenen laden bei Bedarf, verwenden Detailstufen und
geben Ressourcen wieder frei; aufwendige Schatten und Nachbearbeitung bleiben
standardmäßig aus. Jede wesentliche Funktion behält einen 2D-/Textweg und
Tastaturzugang. Ein 3D-Globus implementiert keine Offline-Routenberechnung;
CoMaps bleibt die Navigationsanwendung. Offline-Routenberechnung und
Live-Positionierung sind getrennt: Die tatsächliche Positionsbestimmung benötigt
einen geeigneten offlinefähigen GNSS-Empfänger und geprüfte Treiberintegration.
Die bestehenden [Integrationshinweise](INTEGRATION_NOTES.de.md) dokumentieren
Linux-Funktionsunterschiede und Grenzen topografischer Abdeckung; eine weltweit
vollständige amtliche Topokartenserie ist nicht belegt. Weltweites detailliertes
3D-Gelände benötigt eigene lizenzierte Höhendaten und eine gesonderte
Speicher-/Leistungsplanung.

OfflineWerk Medien indiziert unterstützte lokale Dateien, Ordnersammlungen und
Cloud-Importe. Alben, Schlagwörter, Wiedergabelisten, Verlauf und Vorschaubilder
liegen auf der HDD. Vorgesehen sind Dublettenvorschläge ohne automatisches Löschen,
Fotometadaten, manuelle Korrekturen, Untertitelauswahl, Fortsetzen der Wiedergabe
und kontrollierter Export. Metadatenanalyse und Vorschaubilder laufen als begrenzte
Hintergrundjobs. Eine ganze Bibliothek wird nicht auf dem X270 umkodiert;
Online-Coversuche ist keine Voraussetzung. Die
[VLC-Datenschutzinformationen](https://www.videolan.org/privacy/) beschreiben
optionale Netzwerkzugriffe für Metadaten; das Offline-Profil muss diese Abfragen
ausdrücklich abschalten.

Natives VLC ist der verlässliche vollständige Playerweg: geprüfte Datei-IDs,
aufgelöste Pfade und Argumentlisten ersetzen Shellbefehle oder beliebige URLs.
Netzwerkverweise in Wiedergabelisten gelten ohne separate Freigabe als nicht
verfügbar. Browserwiedergabe ergänzt dies, soweit tatsächlich unterstützte Codecs
es erlauben; Dateiendungen allein belegen keine Unterstützung. Repräsentative
H.264-/AAC-Dateien, WebM, Untertitel, Springen und große Dateien werden auf beiden
Architekturen getestet. Unterstützung jedes DRM-Formats oder flüssiges 4K-/AV1-
Decoding auf der Zielhardware wird nicht versprochen.

Der bisherige Attachment-/Blob-Endpunkt eignet sich nicht für große Videos.
Benötigt werden begrenztes Streaming mit authentifiziertem `HEAD`/`Range`,
korrekten `206`-/`416`-Antworten und sauberem Abbruch bei Datenträgerverlust.
HTML-Medienelemente können den bisherigen eigenen API-Token-Header nicht einfach
mitsenden: Dafür ist eine kurzlebige Wiedergabesitzung mit `HttpOnly` und
`SameSite` vorzusehen, während Host-/Origin-Prüfungen und Schutz von Änderungen
erhalten bleiben. Langlebige API-Zugangsdaten gehören nicht in Wiedergabe-URLs.
Siehe [HTTP-Bereichsanfragen](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
und [Medienformatkompatibilität](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Containers).

## 7. Unabhängige Versionen und vertrauenswürdige Updates

Unabhängig veröffentlichbare Komponenten teilen einen Kompatibilitätsvertrag
und einen sicheren Update-Dienst. Jede Anwendung beziehungsweise jeder Konnektor
hat eigene Versionen und einen eigenen Aktualisierungskanal; das erfordert keine
voneinander unabhängigen Implementierungen für Signaturprüfung und Wiederherstellung.

| Update-Klasse | Versionierte Einheit | Installationsziel | Erforderliche Trennung |
|---|---|---|---|
| Distribution | Debian-Ausgabe, Kernel, Firmware, Desktop und geprüftes Abbildrezept | SSD | APT-Vertrauen und Systemwartung; das veröffentlichte Abbild bleibt ein geprüfter Stand |
| OfflineWerk-Kern, Apps und Konnektoren | Debian-Paket und Anwendungsmanifest | SSD | Eigene Komponentenversion, Architektur und Kern-/API-Abhängigkeiten |
| Öffentliche Wissens-, Karten- und Lernpakete | Unveränderliches Paket mit Inhalts-/Schemarevision | HDD | Inhaltsprüfung, Lizenzierung und Leserkompatibilität; kein ausführbarer Installer |
| Persönliche Cloud-/NAS-Importe | Objektstand beim Anbieter und lokaler Übernahmezustand | HDD | Kontosynchronisierung und Aufbewahrung, niemals eine öffentliche Softwareveröffentlichung |

Ein Veröffentlichungsmanifest hält genaue Versionen, Hashes, Größen, Architekturen,
minimale OS-/Kernversionen, lesbare/beschreibbare Schemabereiche, Inhaltsformate,
Migrationen, Funktionsprüfungen, Wiederherstellungsverfahren, Quellen-/Lizenznachweise
und Sicherheitsmindestversionen fest. Die Distribution legt eine geprüfte Kombination
fest. Eine Anwendung kann ohne neues ISO aktualisiert werden, solange ihre
Abhängigkeiten kompatibel bleiben; eine neue Systembibliothek kann weiterhin ein
abgestimmtes Systemupdate erfordern.

Vorgesehen ist ein etablierter Prüfer für
[The Update Framework](https://theupdateframework.github.io/specification/latest/),
nach Kompatibilitätsprüfung über die
[in Debian paketierte Implementierung](https://packages.debian.org/trixie/python3-tuf).
Eigene Kryptografie und Downloads von Python-Abhängigkeiten auf dem ausgelieferten
Host werden vermieden. Anfängliche Vertrauensanker sind eingebettet; Root- und
Wiederherstellungsschlüssel bleiben offline. Signaturrollen für Programme und
Inhalte werden getrennt; der stabile Kanal braucht eine unabhängige
Veröffentlichungsfreigabe. Ein Inhaltsschlüssel darf keinen ausführbaren Code
autorisieren. Höchste bereits vertraute Versionen und Sicherheitsmindeststände
liegen in geschütztem Hostzustand sowie in einem dazu passenden
Wiederherstellungsdatensatz.

Ein Update prüft Metadaten, Zeitannahmen, Signaturen, Hashes, Längen, Architektur,
Abhängigkeiten und Speicherplatz vor der Aktivierung. Downloads werden
zwischengespeichert, betroffene Jobs gestoppt, maßgebliche Datenbanken konsistent
gesichert und Transaktionsstufen protokolliert. Kompatible Pakete/Inhalte werden
installiert, Funktionsprüfungen ausgeführt und die Aktivierung abgeschlossen.
Der privilegierte Installer muss Eingaben in einem geschützten Zwischenbereich
erneut prüfen, damit beschreibbare HDD-Dateien zwischen Prüfung und Installation
nicht ausgetauscht werden können. Unterbrechungen führen anhand des Journals zur
Fortsetzung oder Rücknahme; die bisherige Inhaltsgeneration bleibt benutzbar.

Abgelaufene Metadaten verhindern die Annahme eines neuen Updates, nicht die Nutzung
installierter Offline-Anwendungen und freigegebener Inhalte. Ein Offline-Gerät mit
nicht vertrauenswürdiger Uhr kann nicht belegen, dass eine zwischengespeicherte
signierte Veröffentlichung die neueste ist. Die Wiederherstellung einer plausiblen
Zeit wird ausdrücklich behandelt; Ablauf- und Wiederholungsschutz werden nicht
abgeschaltet. Eine autorisierte Wiederherstellung auf einen älteren Stand ist
etwas anderes als die Annahme eines erneut angebotenen alten Releases und muss
Datenbankkompatibilität sowie zurückgezogene fehlerhafte Versionen berücksichtigen.

Die normale [APT-Signaturprüfung](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html)
bleibt erhalten. Für transportierte Systemupdates dient
[apt-offline](https://manpages.debian.org/trixie/apt-offline/apt-offline.8.en.html)
oder ein geprüftes gleichwertiges Verfahren mit vollständigen Abhängigkeiten;
seine Anforderungsdatei ist keine Herausgebersignatur. GitHub und USB sind
Transportwege, keine Vertrauensinstanzen. `git pull` ist kein Produktionsupdater.
Die bestehende APT-Installation ist kein atomares A/B-Betriebssystemupdate:
Zunächst wird eine geprüfte Neuinstallation mit Wiederanbindung und gespeicherten
Bestandslisten zugesagt, kein automatisches Zurücksetzen von Kernel und
Dateisystem. A/B benötigt später ein eigenes geprüftes Start- und Speicherkonzept.

## 8. Ein Repository, Veröffentlichungen und Distributionsidentität

Quellcode, Komponentenmanifeste, festgelegte Abhängigkeiten, Migrationsdefinitionen,
Freigabenachweise und beide Dokumentationssprachen bleiben in
`mauricehuschke/OfflineWerk`. Programme des Projekts und rechtlich weiterverteilbare
öffentliche Inhaltspakete werden als signierte Release-Artefakte mit Katalogen je
Komponente und unveränderlichen Versionen veröffentlicht. Persönliche Cloud-Dateien,
OAuth-Geheimnisse oder Benutzerdatenbanken gehören niemals nach GitHub.

Vorgesehen sind ausdrückliche Komponentenkataloge wie `catalogs/apps/<app-id>.json`
und `catalogs/content/<pack-id>.json`, abgesichert durch signierte
Veröffentlichungsmetadaten. Die bisherigen Quellcode-, Paket- und Buildverzeichnisse
bleiben Ausgangspunkt der Migration. Eine spätere Aufteilung in Appverzeichnisse
muss einen gemeinsamen Build- und Dokumentationseinstieg erhalten. Jede App
verantwortet Manifest, Schemamigrationen, Oberfläche/Hilfe und Tests; der gemeinsame
Plattformcode verantwortet Update-Prüfer und Jobprotokoll. Diese Katalogpfade sind
Vorschläge, keine vorhandenen Update-Endpunkte.

GitHub blockiert gewöhnliche Git-Dateien über 100 MiB. Release-Dateien müssen
kleiner als 2 GiB sein; Veröffentlichungen haben zudem eine Grenze für die Anzahl
der Dateien. Ein ISO oder großes Inhaltsarchiv passt daher nicht zwangsläufig in
ein einzelnes Artefakt. Vorgesehen sind signierte, fortsetzbare Teile von
vorzugsweise ungefähr 1 GiB mit Hashes für jeden Teil und das Gesamtartefakt sowie
geprüfter Zusammensetzung. Die Aufteilung auf Releases muss die dokumentierte
Grenze von 1.000 Artefakten einhalten. Siehe
[Grenzen für große Dateien](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
und [Release-Grenzen](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).
Eine statische Download-Webseite oder ein Objektspeicher-Spiegel kann dieselben
signierten Artefakte ausliefern; das Repository bleibt der maßgebliche
Projektkatalog.

Für Weltkarten, Wikipedia/ZIM und vergleichbare Sammlungen anderer Herausgeber
verzeichnet das Repository freigegebene Quellversionen, Hashes und Bezugshinweise.
Die tatsächlichen Daten in Projekt-Releases zu spiegeln erfordert passende
Weiterverteilungsrechte und eine betriebliche Entscheidung zu Größe und Bandbreite.
Eine Manifeständerung verschiebt nicht das gesamte Archiv eines Dritten in dieses
GitHub-Projekt. Importierte Cloud-/NAS-Dateien stammen stets aus dem vom Benutzer
eingerichteten Dienst.

Zum Erscheinungsbild gehören Distributionsname, Boot-/Menüeinträge, Installer,
Erststartoberfläche, Standardhintergrund, Symbole, Anwendungstitel, lokale Hilfe,
Downloadseiten und Abbilddateinamen. Bearbeitbare Quellen von Hintergrund und
Symbolen samt Lizenzen liegen im Repository; fertige Ressourcen werden in beiden
Abbildern ausgeliefert. Debian- und sonstige Quellenhinweise, Markenrechte,
Paketidentitäten und Diagnosekompatibilität bleiben erhalten. Die Gestaltung darf
weder die Identität der Basisdistribution verfälschen noch fremde Urheberschaft
entfernen. PR #2 korrigiert bisherige Namensreferenzen; er vollendet dieses breitere
Erscheinungsbild noch nicht.

## 9. Startprüfungen und Jobverhalten

Eine leichte Prüfung beim Systemstart identifiziert den erwarteten Datenträger,
prüft Einhängung, Verschlüsselung und Lesbarkeit, kontrolliert Struktur- und
Schemakompatibilität und erkennt unterbrochene Jobs oder Update-Transaktionen.
Der Desktop bleibt währenddessen verfügbar. Fehlende oder unbekannte Datenträger
werden gemeldet, niemals formatiert. Kein Inhaltsschreiber startet vor erfolgreicher
Identitäts- und Speicherplatzprüfung.

Prozesse in der Benutzersitzung starten nach Anmeldung und erforderlichem
Entsperren. Optionaler unbeaufsichtigter Betrieb benötigt ein gesondert eingerichtetes
Dienstkonto sowie Einhänge- und Zugangsdatenrichtlinien; die bestehenden
Benutzerdienste belegen diese Fähigkeit nicht. Dauerhafte Timer werden mit
zusammengefassten Netzwerk-/Mount-Ereignissen und begrenzten Wiederholungen ergänzt.
Ein im lokalen Netz erreichbares NAS ist auch bei ausgefallenem öffentlichen
Internet nutzbar. Deshalb wird das eingerichtete Ziel geprüft statt einer
allgemeinen Internet-Testadresse.

Jobs erhalten dauerhafte Zustände wie wartend, laufend, pausiert, durch Datenträger
blockiert, durch Autorisierung blockiert, offline, zu wenig Speicher, fehlgeschlagen
und geprüft. Fortschrittspunkte werden erst nach lokalem Abschluss gespeichert.
Abgelaufene Autorisierung fordert im Dashboard zur Erneuerung auf und öffnet beim
Systemstart keinen Browser. Ein früherer erfolgreicher Import bleibt bei nicht
erreichbarem Anbieter verfügbar. Anbieterspezifisches Verhalten steht im
[Cloud-Plan](CLOUD_PLAN.de.md).

Anfangs läuft ein schreibintensiver Job gleichzeitig, ergänzt durch geringe
begrenzte Netzwerkparallelität und einstellbare Bandbreite. Teure Indizierung wird
bei Wiedergabe oder interaktivem 3D pausiert; große Updates warten bei niedrigem
Akkustand. Zeitpläne und Grenzen für getaktete Verbindungen sind einstellbar.
Alte persönliche Versionen werden nicht automatisch gelöscht, damit ein
fehlgeschlagener Download grün wird. Kontingent, Historiengröße und erforderlicher
Platz für sicheren Ersatz werden vor dem Start angezeigt.

## 10. Hardware- und Kapazitätsplanung

Das X270-Ziel hat 8 GB RAM, eine nominell 128 GB große SSD und eine nominell 2 TB
große externe HDD. Vor Formatierungsaufwand entsprechen diese Laufwerke ungefähr
119,2 GiB und 1.862,6 GiB. Die folgenden Werte sind vorläufige Budgets, keine
gemessenen Installationsgrößen.

| SSD-Belegung | Planungsbereich |
|---|---|
| Debian-Desktop und native Anwendungen | 18–25 GiB |
| CoMaps und Flatpak-Laufzeitumgebungen | 6–12 GiB |
| OfflineWerk-Ressourcen und paketierte Bibliotheken | 1–2 GiB |
| Geschützter Paket-/Update-Zwischenspeicher | 5–10 GiB |
| Begrenzte nicht persönliche Hostprotokolle | 1–2 GiB |
| Ziel für freien Speicher | 30–40 GiB |

zram wird zunächst bevorzugt; dauerhafter Swap benötigt eine ausdrückliche
Datenschutzregel. Browser- und Prozessspeicher werden bei tatsächlicher Nutzung
gemessen; weniger als 600 MiB für ein ruhendes Dashboard sind ein vorläufiges Ziel.
Nicht alle Anwendungen oder 3D-Ressourcen werden gleichzeitig geladen. Ein Pi mit
4 GB kann ein Prüfkandidat sein; 8 GB werden für umfangreichere gleichzeitige
Nutzung bevorzugt. Beides ist vor Tests keine Abnahmebehauptung.

| Beispielhafte HDD-Aufteilung | Budget |
|---|---|
| Aktive und vorherige Weltkartengeneration | 200 GiB |
| Wissen und geprüfte Anleitungsinhalte | 500 GiB |
| Cloud-Dateien einschließlich Versionshistorie | 400 GiB |
| Persönliche Medien | 300 GiB |
| Datenbanken, Vorschaubilder und Indizes | 40 GiB |
| Gemeinsamer Update-/Import-Zwischenspeicher | 150 GiB |
| Freie Betriebsreserve | 150 GiB |
| Gesamtzuweisung | 1.740 GiB |

Ein zuvor geprüftes CoMaps-Manifest verzeichnete 1.161 Dateien mit zusammen
100.024.241.944 Bytes, ungefähr 93,15 GiB je Weltkartengeneration; siehe den
[gespeicherten Metadatennachweis](../evidence/comaps-manifest-2026-12-01.json). Das ist eine
datierte Metadatenmessung, kein abgeschlossener Weltdownload und keine dauerhafte
Größengarantie. Aktive, vorherige und neue Kandidatengeneration benötigen zusammen
ungefähr 279,5 GiB vor zusätzlichen Ressourcen. Karten- und Zwischenbudgets aus dem
Beispiel müssen gemeinsam durchgesetzt werden; Streaming macht den Zwischenbereich
nicht kostenlos. Sämtliches Wissen, alle persönlichen Cloud-Dateien und sämtliche
Videos passen nicht auf eine beliebige 2-TB-Festplatte. Vorgesehen sind auswählbare
Sammlungen, Kontingente und Migration auf einen größeren Datenträger. Auch die
System-SSD eignet sich nicht als Standardarbeitsbereich für einen vollständigen
Abbild-Build; der bestehende Builder verlangt mindestens 100 GiB freien Platz auf
einem getrennten Build-Host.

## 11. Meilensteine und Abnahme

Rechteklärung und medizinische Inhaltsprüfung beginnen parallel zur Plattformarbeit,
weil davon abhängen kann, ob eine Funktion veröffentlicht werden darf. Die folgende
Reihenfolge legt Abhängigkeiten und Nachweise fest, keine Kalenderzusagen.

| Meilenstein | Konkretes Ergebnis | Abnahmebedingung |
|---|---|---|
| M0 — Grundlage und Identität | Geprüfte Umbenennung übernehmen, Gestaltungsressourcen vorbereiten, Nachfolgeverträge und genaue Zielhardware dokumentieren | Bisheriges Verhalten erhalten; tatsächliche Build- und Quellen-/Lizenzlücken erfasst |
| M1 — Anwendungsplattform | Register, Dashboard, EN-/DE-Bedienung, Datenbankzuständigkeit und Strukturmigration | Bestandsdaten erhalten, fehlende HDD behandelt, Suche und Status korrekt |
| M2 — Datenträgerlebenszyklus | Provisionierungshelfer, Tresor, Import, sicheres Entfernen und Wiederherstellung | Abbruch und Systemdatenträgerschutz geprüft; Gerätewechsel zwischen Prüfung und Aktion abgelehnt; wiederhergestellte HDD neu anbindbar |
| M3 — Komponentenupdates | Signierte Kataloge, Paket-/Inhaltskompatibilität, Wiederherstellungsjournal und USB-Import | Manipulierte, wiederholte oder inkompatible Updates abgelehnt; unterbrochene Migration ohne Verlust neuer Änderungen wiederhergestellt |
| M4 — Alltagsanwendungen | Dateien, Wissen, Mediathek, VLC-Integration und vorhandene Kartenstarter | Springen in großen Medien ohne Pufferung der gesamten Datei; alle ausgewählten Inhalte offline benutzbar |
| M5 — Cloud-Grundlage | Geführte Drive-/Docs-, OneDrive- und Synology-Anbindung mit dauerhaften Jobs | Erstimport und Änderungen geprüft; fehlende Autorisierung, Datenträger und Netzwerk korrekt angezeigt |
| M6 — Geprüfte praktische Pakete | Haushaltsvorsorge und freigegebenes Erste-Hilfe-Curriculum in Text/2D | Rechte, qualifizierte Prüfung, Sprachgleichwertigkeit und Zugänglichkeit freigegeben |
| M7 — Weitere Importe | Google-Photos-Exportimport, Nextcloud, Dropbox und andere unterstützte Protokolle | Wiederholte Exporte, Begleitdateien, Dubletten, Teilfehler und Aufbewahrung geprüft |
| M8 — Räumliches Lernen | Gemeinsame Three.js-Bausteine, freigegebener Körperguide, Unterkunfts-/Knotenlektionen und Panoramen | Hardwarebudgets gemessen; Kontextverlust und 2D-Ersatz funktionieren; jede Darstellung geprüft |
| M9 — Öffentliche Veröffentlichung | Geprüfte PC-/Pi-Abbilder, öffentliche Downloads, zugehörige Quellen und Endanwenderanleitungen | Kalter Offline-Start, Installation, Wiederherstellung und Nachweise für jedes zugesagte Ziel |

Eine verfolgte Abnahmematrix deckt diese konkreten Fehlerfälle und Abläufe ab:

- Kaltstart ohne Netzwerk, blockiertes DNS, nur lokal erreichbares NAS, kein
  vorheriger Browsercache und keine entfernten Ressourcen; jede installierte
  Anwendung und ihre Hilfe öffnen.
- Fehlende, falsche, nur lesbare oder volle HDD, USB-Abziehen, Stromunterbrechung
  und erneutes Verbinden; keine Ersatzschreibvorgänge auf der SSD und keine
  irreführenden Erfolgsanzeigen.
- Konsistentes Datenbank-Backup und Wiederherstellen, unterbrochene Migration,
  ältere Anwendungsversion nach neuen Benutzeränderungen und erneute
  Datenträgeranbindung an einem anderen unterstützten Host.
- Formatierungsabbruch, Ablehnung geschützter Systemgeräte, geänderte Identität,
  belegte Datenträger und gescheiterte Autorisierung, zunächst mit Wegwerf-Abbildern.
- Ungültige Signatur, Hash oder Länge, falsche Architektur, inkompatible Schemata,
  abgelaufene Metadaten, falsche Uhr, zurückgezogene Versionen und unvollständige
  USB-Pakete.
- Große Cloud-Dateien, nicht unterstützte Workspace-Exporte, Anbieterseitenwechsel,
  Ratenbegrenzungen, widerrufene Tokens, Löschmarkierungen und wiederholte
  Photos-Exportimporte.
- Springen und Fortsetzen großer Videos, Untertitel, Offline-VLC-Start,
  begrenzte Vorschaubilder, nicht unterstützte Codecs, 3D-Kontextverlust und
  wesentliche 2D-Zugänglichkeit.
- Medizinische/redaktionelle Freigabe, Quellen-/Lizenzhinweise, EN-/DE-Gleichwertigkeit,
  Bedienbarkeit der Notfallnavigation und Rücknahme bekannter schädlicher Inhalte.
- Tatsächliche BIOS-/UEFI-PC-Installation und Kaltstarts unterstützter Pi-Modelle
  einschließlich Grafik, Speicher, Stromverhalten und vollständiger
  Offline-Wiederherstellung.

Genaue Artefakte, Hardware, Nachweise und Grenzen werden erfasst. Unit-Tests, ein
Paket-Build oder ein gerenderter Screenshot ersetzen diese Abnahmeergebnisse nicht.

## 12. Vorgaben und noch nachzuweisende Entscheidungen

Die Planung setzt ein Debian-basiertes gemeinsames Repository, unabhängige
Komponentenversionen, HDD-eigene Daten, zuerst zugängliches 2D, optionales lokales
Three.js, natives VLC/CoMaps, einseitige Cloud-Übernahme und ausdrückliche
Formatierungsbestätigung voraus. Dafür sind weder ein neuer Debian-Fork noch
Cloud-Infrastruktur zur Offline-Nutzung des installierten Systems erforderlich.

Vor der jeweiligen Veröffentlichung sind verantwortliche medizinische Prüfer und
Inhaltsrechte, Eigentümerschaft und Verifizierung unterstützter OAuth-Clients,
Hosting großer weiterverteilbarer Artefakte, tatsächliche Pi-RAM-/GPU-Grundlagen
und Verschlüsselungswiederherstellung zu klären. Die SSD-Notfallkopie bleibt eine
ausdrückliche Wahl. Automatisches A/B-Systemrollback, uneingeschränkte
Erweiterungsausführung und weltweites detailliertes 3D-Gelände werden bis zu einer
eigenen Begründung zurückgestellt. Der Plan ist konkret genug für einzelne
Umsetzungsaufgaben; Veröffentlichungs- und Hardwarebedingungen bleiben sichtbar,
statt als erledigte Arbeit zu gelten.
