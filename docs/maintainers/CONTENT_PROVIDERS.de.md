# Technische Inhaltsquellen und Vertrauensgrenze

[English](CONTENT_PROVIDERS.md) | Deutsch

`default.json` dokumentiert die drei vorinstallierten **deaktivierten** Kiwix-Auswahlen. Die Laufzeit lädt dieselben geprüften Definitionen aus `offlinewerk.catalog`; ein eigener Dateikatalog kann über die Python-API explizit übergeben werden. Die Auswahl wird nach Registrierung des Datenträgers in `offlinewerk/config/sources.json` auf der HDD gespeichert. Die Vorlagen enthalten keine erfundenen Versionen oder Prüfsummen.

## Kiwix

Der Adapter fragt die offizielle OPDS-v2-Schnittstelle mit Buchname und Sprache ab, wählt die gewünschte `flavour` und anschließend die neueste veröffentlichte Ausgabe. Der Buchname lautet beispielsweise `wikipedia_de_all`; `maxi` ist ein getrenntes Feld. SHA-256 und die exakte Bytezahl stammen aus dem über HTTPS geladenen `.meta4`-Dokument des offiziellen Publishers. **Die OPDS-Dateigröße ist auf KiB gerundet und wird nicht als exakte Länge verwendet.**

Der Download erfolgt vom festen offiziellen Host `mirror.download.kiwix.org`. HTTP und nicht freigegebene Redirectziele werden abgelehnt. Ist dieser Mirror nicht erreichbar, bleibt die aktive Ausgabe erhalten. Es gibt keinen stillen Wechsel auf beliebige unbekannte Hosts und keinen Download ohne Digest.

Nach vollständigem SHA-256-Abgleich folgen ZIM-Headerprüfung und, falls installiert, `zimcheck --checksum`. Die Prüfungen belegen Übertragungsintegrität und eine begrenzte strukturelle Prüfung. Sie sind **keine fachliche Inhaltsprüfung** und ersetzen nicht den erstmaligen tatsächlichen Aufruf im Kiwix-Betrachter. Digest-Metadaten werden vom Publisher bezogen; es handelt sich nicht um eine zusätzliche unabhängige digitale Signatur.

Kiwix-Archive werden vollständig geladen. Unterbrochene Downloads werden nur mit konsistentem HTTP-Range und erneutem Digest über die vollständige Datei fortgesetzt. Ein atomar ersetzter Zustand in `state/content.json` entscheidet über die aktive Version; vorherige Dateien bleiben erhalten. Es gibt keine automatische Bereinigung alter Versionen. Das Speicherplatzmonitoring hält zusätzlich 20 GiB Reserve frei.

## Eigene HTTPS-Quellen

Direkte Quellen benötigen `id`, `title`, `kind`, `provider: "https"`, `url`, `sha256` und optional `size_bytes`, `max_bytes`, `version`, `enabled`. `enabled` ist zunächst `false`. Der Downloadhost muss in der veröffentlichten Trustliste in `src/offlinewerk/catalog.py` enthalten sein. Eine neue Domain erfordert eine bewusste Änderung und Prüfung der Quellenpolitik; es gibt keine Code-Plugins im Browser.

Eine direkte Quelle ist an ihren bekannten SHA-256-Inhalt gebunden. Sie verfolgt **nicht automatisch wechselnde Dateien hinter einer `latest`-URL**. Für eine neue Ausgabe werden URL/Digest gemeinsam aktualisiert; bei unpassendem Inhalt bleibt die vorige Fassung aktiv. Provider mit einem vertrauenswürdigen maschinenlesbaren Updatekatalog können künftig als eigener deklarativer Adapter ergänzt werden.

## Vollständiges Weltarchiv

Der primäre Kartenweg ist jetzt der separate CoMaps-Adapter: Er lädt sämtliche
eindeutigen Dateien eines signierten Regionsmanifests einschließlich Weltbasis
und Küsten. Die native CoMaps-Anwendung übernimmt Offline-Suche, Routing und
Topografie entsprechend ihrem Linux-Funktionsumfang. Konfiguration und Grenzen
stehen in [WORLD_MAPS.md](../WORLD_MAPS.de.md) und [COMAPS.md](../COMAPS.de.md).
Dieser Adapter ist von den folgenden zusätzlichen Rasterkartenquellen getrennt.

## Zusätzliche Rasterkarten

Der zusätzliche Browserbetrachter unterstützt **Raster-MBTiles** mit PNG/JPEG/WebP-Kacheln im üblichen TMS-Schema. Die Datei enthält bereits gerenderte Kacheln und benötigt daher weder Online-Stil, Webfont noch externe Sprites. Das eingeschränkte Format verlangt echte `metadata`- und `tiles`-Tabellen; normalisierte Archive mit Views müssen vorher in diese Form überführt werden. Dieser Rasterbetrachter verarbeitet keine Vektor-MBTiles/PBF, PMTiles oder Garmin-IMG und enthält keine Adresssuche oder Routenberechnung. Das Weltarchiv verwendet stattdessen den oben beschriebenen CoMaps-Weg.

Ein Kartenarchiv ist erst vorhanden, wenn eine reale, passende und lizenzkonform beschaffte Datei erfolgreich geprüft und aktiviert wurde. Ohne installierte Karte darf der Manager keine Offline-Kartenbereitschaft melden. Quellenangaben/Attribution aus den Metadaten müssen im Betrachter dargestellt werden. Kein automatischer Massenabruf öffentlicher OSM-Kachelserver.

Vorhandene Karten lassen sich mit `offlinewerk import-map DATEI --id region --title "Meine Region" --sha256 PRUEFSUMME` übernehmen. Die Datei muss bereits auf der registrierten HDD liegen, darf kein Symlink sein und wird nicht verschoben oder gelöscht. Der Import benötigt zusätzlich zur Quelldatei Platz für die geprüfte Bibliothekskopie und 20 GiB Reserve. Eine zweite Ausgabe unter derselben Kennung behält den Vorgänger für die Rückkehr. Katalogdefinition und Aktivierung werden gemeinsam atomar gespeichert. Lokale Quellen erscheinen als `provider: "local"` und können nur durch einen neuen geprüften Import aktualisiert werden; der Online-Updater lädt dafür keine vermeintliche neue Ausgabe. Die Python-API `ContentManager.import_local(..., kind="zim")` unterstützt außerdem vorhandene ZIM-Archive.

## Cloud-Dateien

Der Cloud-Adapter verwendet ausschließlich `rclone copy` von einem vorab eingerichteten Remote auf die lokale HDD. Pro Lauf wird ein eigener `--backup-dir` für überschriebene lokale Fassungen erzeugt. Löschungen der Cloud werden nicht auf die HDD übertragen. Die Quellkonfiguration liegt in `config/rclone.conf` mit Modus 0600; Geheimnisse erscheinen nicht in Profil-API-Antworten.

Auch `--cache-dir` und das temporäre Arbeitsverzeichnis des rclone-Prozesses liegen auf der HDD. Das installierte rclone-Programm verbleibt auf der SSD.

Das ist **Dateiversionierung, kein atomarer Gesamtsnapshot des Cloud-Dienstes**. Ein fehlgeschlagener Lauf kann bereits erfolgreich aktualisierte Dateien enthalten. Der letzte vollständige Erfolg wird dabei nicht vorgezogen; Fehler und laufende/unterbrochene Zustände bleiben sichtbar. Ein Backup auf derselben HDD schützt nicht vor Defekt der HDD. Cloud-native Dokumente, Photos- und Notizdienste benötigen eine anbieterspezifische Abnahme ihres Exportumfangs.

## Primärquellen

- Kiwix OPDS-v2 und `kiwix-serve`: https://github.com/kiwix/kiwix-tools/blob/main/docs/kiwix-serve.rst
- Kiwix veröffentlichte Prüfsummen: https://hub.kiwix.org/weblog/2026/03/question-time-q1-2026/
- MBTiles-Spezifikation: https://github.com/mapbox/mbtiles-spec/blob/master/1.3/spec.md
- rclone `copy`: https://rclone.org/commands/rclone_copy/
- rclone `backup-dir`: https://rclone.org/docs/#backup-dir-dir

Live-Providerprobe am 2026-12-01: OPDS und Metalink der deutschen Computer-Auswahl konnten gelesen und ausgewertet werden. Das große Inhaltsarchiv wurde in dieser Entwicklungsumgebung nicht heruntergeladen. Die Offline-Abnahme realer Inhalte erfolgt auf dem Zielgerät oder einer repräsentativen Testinstallation.
