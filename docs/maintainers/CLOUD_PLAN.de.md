# Cloud2OfflineWerk: Plan für Konnektoren und Abgleiche

[English](CLOUD_PLAN.md) | Deutsch

**Stand: Vorschlag, nicht implementiert. Recherche geprüft am 1. Dezember 2026.**
Dieses Dokument beschreibt einen möglichen Ausbau von OfflineWerk. Es kündigt
keine funktionsfähigen Anbieteranbindungen, keine freigegebene OAuth-Anwendung
und keine geprüfte Sicherung eines echten Kontos an. Für diesen Plan wurde kein
Konto verbunden und keine private Datei heruntergeladen. Er gehört zum
[Plattformplan](PLATFORM_PLAN.de.md) und zum [Inhaltsplan](CONTENT_PLAN.de.md).

## 1. Ziel und vorhandener Ausgangspunkt

Cloud2OfflineWerk soll ausgewählte Cloud- und NAS-Inhalte in gewöhnliche, lokal
nutzbare Dateien auf der registrierten externen Datenplatte überführen.
Anwendungen und ihre freigegebenen Laufzeitversionen bleiben auf dem
Systemlaufwerk. Ein Erstimport legt den Bestand an; spätere Läufe übernehmen
Änderungen. Heruntergeladene Dateien müssen sich ohne Anbieter, dessen
Anmeldedienst und das ursprüngliche NAS durchsuchen und öffnen lassen.

Der vorhandene [CloudManager](../../src/offlinewerk/cloud.py) ruft einseitiges
`rclone copy` auf, bewahrt überschriebene Dateien mit `--backup-dir` auf und
protokolliert Läufe in JSON. Er löscht lokale Dateien nicht, wenn sie an der
Quelle verschwinden. Das ist eine brauchbare Dateiversionierung, aber kein
konsistenter Gesamtstand eines Kontos. Die Implementierung besitzt weder ein
vom Konnektor verwaltetes SQLite-Inventar noch einen dauerhaften
Anbieter-Änderungscursor oder einen verwalteten Google-Photos-Import. Der Plan
bewahrt diese zurückhaltende Kopiersemantik und ergänzt ausdrücklich geführte
Inventare, Exportregeln und Wiederherstellung.

„Inkrementell“ braucht zwei sichtbare Bedeutungen: **geänderte Dateien nach einer
erneuten Auflistung kopieren** und **Anbieteränderungen ab einem dauerhaft
gespeicherten Cursor verfolgen**. Beides bedeutet nicht, dass innerhalb einer
großen Datei nur geänderte Blöcke übertragen werden. Die Oberfläche muss zeigen,
welche Methode die jeweilige Verbindung tatsächlich verwendet.

## 2. Anbieterumfang und Reihenfolge der Umsetzung

Die folgenden Einträge sind geplante Fähigkeiten. Ein Konnektor wird erst
aktiviert, wenn Authentifizierung, Datenumfang und Offline-Abnahme bestanden
sind.

| Quelle | Geplanter Erstimport und spätere Abgleiche | Grenze und Priorität |
| --- | --- | --- |
| Google Drive, Docs, Sheets, Slides | Gewöhnliche Dateien herunterladen; ausdrückliche Dokumentexporte erzeugen; später den [Drive-Änderungsstrom](https://developers.google.com/workspace/drive/api/guides/manage-changes) selbst verwalten. | Erste Cloud-Ausgabe. Zunächst persönliche Drives; geteilte Ablagen und delegierte Zugriffe brauchen eigene Prüfdaten und Zustimmungsprüfungen. |
| OneDrive | Gewöhnliche Dateien über einen geprüften Übertragungsweg, danach dauerhaft gespeichertes [Graph-Delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0). | Erste Cloud-Ausgabe. Personal und Business/SharePoint getrennt abnehmen; Dateikopien belegen keine Unterstützung für OneNote oder jedes Microsoft-365-Objekt. |
| Synology | Ausgewählte Ordner über [SMB](https://kb.synology.com/en-global/DSM/help/DSM/AdminCenter/file_winmacnfs_win), [SFTP](https://kb.synology.com/en-global/DSM/help/DSM/AdminCenter/file_ftp_sftp) oder [HTTPS-WebDAV](https://kb.synology.com/en-global/DSM/help/WebDAVServer/webdav_server) lesen; spätere Inventare vergleichen. | Erste Protokoll-Ausgabe. Eigenes Konto mit ausschließlich lesenden Rechten verwenden. NAS-Anwendungen und Sicherungsarchive sind getrennte Formate. |
| Nextcloud | [WebDAV mit einem App-Kennwort](https://docs.nextcloud.com/server/stable/user_manual/en/files/access_webdav.html), ausgewählte Ordner, anschließend Inventarvergleiche. | Erste Protokoll-Ausgabe. Dateien umfassen nicht automatisch Kalender, Kontakte, Unterhaltungen oder die Serverkonfiguration. |
| Allgemeines WebDAV, SFTP, SMB3 | Wiederverwendbare Protokolladapter, ausdrücklich gewählte Wurzelordner, Metadatenerfassung und Downloads geänderter Dateien. | Erste Protokoll-Ausgabe. Ein Protokollname verspricht keinen dauerhaften Änderungsstrom und keine identischen Metadaten auf jedem Server. |
| Google Photos | Vollständigen Takeout-Ausgangsbestand importieren, danach geplante Exporte neuer/geänderter Inhalte; zugestellte Archive optional über einen weiteren freigegebenen Konnektor abholen. | Früher eigener Arbeitsstrang für Archivimporte. Keine Zusage für einen uneingeschränkten laufenden API-Abgleich der Bibliothek. |
| Dropbox | Dateiimport, danach ein dauerhaft gespeicherter [Ordnercursor](https://docs.dropboxapi.com/dropbox-api/docs/detecting-changes). | Zweite Cloud-Ausgabe. Paper, Verknüpfungen, Teambereiche und andere besondere Objekte brauchen ausdrückliche Behandlung. |
| S3-kompatibler Speicher | Gewählten Bucket/Präfix lesen; Schlüssel, Versionen und verfügbare Metadaten vergleichen; geänderte Objekte abrufen. | Zweite Cloud-Ausgabe. Jeden Dienst prüfen; die Seitennavigation einer Auflistung ist nicht automatisch ein dauerhaftes Änderungsprotokoll. |
| QNAP und TrueNAS | Abgenommene Dateiprotokolle und nur lesbare Freigaben wiederverwenden; konkretes Modell und Serverversion prüfen. | Zweite NAS-Abnahme. [QNAP-Berechtigungen](https://docs.qnap.com/operating-system/qts/5.1.x/en-us/conflicts-in-shared-folder-permissions-54363A37.html) und [TrueNAS-SMB-Konfiguration](https://www.truenas.com/docs/scale/26/systemsettings/services/smbservice/) sind Einrichtungshinweise, keine pauschalen Kompatibilitätszusagen. |
| iCloud und Proton Drive | Zunächst Authentifizierung, Exportvollständigkeit, Wiederherstellung und unterstützte Clientversionen bewerten. | Ausschließlich optionale Recherche. Nicht allein wegen eines vorhandenen Drittanbieter-Backends als unterstützt aufführen. |

Synology-Archive mit mehreren Versionen im Format `.hbk` benötigen Synologys
Sicherungswerkzeuge; sie sind keine gewöhnlichen Dokumentverzeichnisse. Solch ein
Archiv nur mit einem geprüften Offline-Wiederherstellungsweg aufbewahren oder
Dateien aus einem freigegebenen Wiederherstellungsverfahren importieren. Die
enthaltenen Dokumente dürfen nicht allein deshalb als lesbar gelten, weil der
Container kopiert wurde. Siehe [Synology Hyper Backup](https://kb.synology.com/en-global/DSM/tutorial/Quick_Start_Hyper_Backup).

## 3. Google-Dokumente brauchen eine Exportrichtlinie

Binäre Drive-Dateien so speichern, wie sie geliefert werden. Für native
Google-Dokumente zwei getrennte Varianten planen: eine PDF-Lesefassung und eine
bearbeitbare ODF- oder Office-Fassung. Unterstützte Formate je Dokumenttyp
auswählen; CSV ersetzt keine vollständige Tabellenkalkulation, da Googles Export
nur das erste Tabellenblatt erfasst. Verfügbare Formate anhand von
[Googles Exporttabelle](https://developers.google.com/workspace/drive/api/guides/ref-export-formats)
prüfen.

Eine rclone-Liste wie `--drive-export-formats pdf,odt` wählt das **erste
unterstützte Format**, nicht beide. Für doppelte Exporte braucht es deshalb
getrennte Aufträge und Ziele, beispielsweise `exports/pdf/` und
`exports/editable/`, die demselben entfernten Objekt und derselben Exportrichtlinie
zugeordnet sind. Siehe [rclones Exportverhalten](https://rclone.org/drive/#import-export-of-google-documents).

Der [Drive-Endpunkt `files.export`](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export)
begrenzt exportierte Inhalte auf 10 MB. Zu große oder nicht unterstützte Exporte
müssen sichtbar unvollständig bleiben und einen vom Anbieter vorgesehenen
alternativen oder manuellen Exportweg anbieten. Keine Online-Verknüpfung,
leere PDF-Datei oder Vorschau stillschweigend als Ersatz verwenden.

Entfernte ID, beobachtete Revisions-/Versionsmetadaten, Quell-MIME-Typ,
Export-MIME-Typ, Zeitpunkt, lokalen Hash und Konvertierungsrichtlinie erfassen.
Die entfernte Version vor und nach zusammengehörigen Exporten erneut prüfen;
bei einer Änderung wiederholen oder die Varianten als inkonsistent kennzeichnen.
Google-Kommentare, Versionshistorie, Formeln, eingebettete Verknüpfungen und
Layouttreue brauchen eine eigene Angabe zum tatsächlich erfassten Umfang.
PDF bedeutet nicht automatisch PDF/A. Konvertierte Dokumente im installierten
Leser und Editor ohne Netzwerk testen.

## 4. Google Photos: unterstützte Exportwege und Grenzen

Seit dem 31. März 2025 ist die Library API auf von der jeweiligen App erzeugte
Inhalte beschränkt; die Picker API liefert vom Benutzer ausgewählte Elemente.
[Googles API-Änderungen](https://developers.google.com/photos/support/updates)
und [rclones Photos-Einschränkungen](https://rclone.org/googlephotos/) schließen
dieses Backend als vollständigen Downloader einer bestehenden persönlichen
Bibliothek aus.

Takeout ist ein anderer Weg. Die aktuelle Hilfe beschreibt geplante Exporte alle
zwei Monate für ein Jahr und, wenn nur Photos ausgewählt ist, Exporte neuer und
geänderter Daten. Mit Advanced Protection sind geplante Exporte nicht verfügbar.
Archive lassen sich über unterstützte Cloud-Ziele oder Downloadlinks zustellen.
Siehe [Google-Takeout-Hilfe](https://support.google.com/accounts/answer/3024190?hl=en-GB).

Der geplante Assistent soll Auswahl, Zeitplan, Ziel, erforderlichen Zielspeicher
und Verlängerungsdatum erklären. Der Benutzer genehmigt den Export bei Google.
OfflineWerk überwacht anschließend einen ausdrücklich eingerichteten
Zustellordner oder übernimmt vom Benutzer heruntergeladene Archivdateien. Es darf
keine Zugangsdaten aus Webseiten auslesen, kein Postfach ohne gesonderte
Autorisierung lesen und nicht vortäuschen, dass ein geplanter Export eine
unbeaufsichtigte lokale Zustellung garantiert. Zweimonatliche Exporte bedeuten
keine tägliche Aktualität; ein Jahresplan muss verlängert werden.

Vor der Bestätigung eines Exportsatzes sämtliche Archivteile importieren.
Originalarchive, Mediendateien, JSON-Begleitdateien, Albumzuordnungen und
Exportherkunft erhalten; unsichere Archivpfade zurückweisen. Originalmedien von
Vorschaubildern und erzeugten Lesefassungen trennen. Platz für Archive, entpackte
Daten, Varianten und Historie reservieren, nicht nur für komprimierte
Downloadgrößen. Duplikate zuordnen, ohne
unterschiedliche Albumzugehörigkeiten oder bearbeitete Varianten zu verlieren.
Identität nicht allein aus Dateinamen ableiten. Fehlende Teile, nicht zugeordnete
Metadaten und unsichere Duplikatzuordnungen bleiben sichtbar. Die vom Anbieter
gelieferte Qualität bewahren; ein Importer kann dort bereits verlorene
Originalpixel oder Metadaten nicht wiederherstellen.

Exportidentität, abgedeckten Zeitraum und erwartete Teile erfassen, wenn der
Anbieter sie bereitstellt. Fehlt eine verlässliche Vollständigkeitsliste, ist
eine ausdrückliche Bestätigung erforderlich; der erfasste Umfang bleibt als
unbekannt gekennzeichnet. Aufeinanderfolgende Archivnamen sind kein Nachweis.
Ein verpasster oder unvollständiger inkrementeller Export hinterlässt eine
Lücke. Nicht annehmen, dass ein späterer Export ihn wiederholt: Den fehlenden
Satz beschaffen oder einen neuen vollständigen Ausgangsbestand anlegen, bevor
eine lückenlose Abdeckung behauptet wird.

### Data Portability ist kein Ersatzweg für Photos

Die [aktuelle vollständige Scope-Liste](https://developers.google.com/data-portability/user-guide/scopes)
führt keinen Scope für die Google-Photos-Bibliothek auf.
`dataportability.maps.photos_videos` bezeichnet Beiträge in Google Maps.
Der Photos-Plan baut deshalb **nicht** auf dieser API auf.

Für unterstützte Datenkategorien erlaubt [zeitlich begrenzter Zugriff](https://developers.google.com/data-portability/user-guide/time-based)
wiederkehrende Exporte mit einer Zustimmung für 30 oder 180 Tage und mindestens
24 Stunden Abstand. [Zeitfilter](https://developers.google.com/data-portability/user-guide/time-filter)
gelten nur für ausdrücklich aufgeführte Ressourcengruppen. Das ist ein Kandidat
für einen späteren Konnektor, keine allgemeine inkrementelle API.

Die Verfügbarkeit hängt von Googles [Länder- und Kontoberechtigungsliste](https://support.google.com/accounts/answer/14452558?hl=en)
ab; Deutschland ist aufgeführt, einige Organisationskonten, Konten von unter
18-Jährigen und Konten mit Advanced Protection sind jedoch ausgeschlossen.
Die [OAuth-Konfiguration](https://developers.google.com/data-portability/user-guide/configure-oauth)
verlangt eine getrennte Portabilitätszustimmung: Diese Scopes dürfen nicht mit
anderen Google-Scopes gemischt werden; im Testmodus ausgegebene Refresh-Tokens
verfallen trotz länger gewählter Zugriffszeit nach sieben Tagen.
Eine öffentliche Bereitstellung hängt außerdem von der
[Anwendungsprüfung](https://developers.google.com/data-portability/user-guide/overview)
einschließlich einer gegebenenfalls erforderlichen Sicherheitsprüfung ab.
Bevor eine unterstützte Kategorie ins Produkt aufgenommen wird, müssten der
Scope und ein entsprechender Kontotest geprüft sein.

## 5. Getrennte Konnektordatenbanken in einem Repository

Ein Repository und gemeinsame Schnittstellen für Aufträge, Speicherreservierungen,
Zugangsdaten und Statusmeldungen beibehalten. Jeder Konnektor verantwortet seine
Implementierung, Tests, Migrationshistorie und Releaseversion. Pro
Konnektorinstanz/Konto eine eigene SQLite-Datenbank auf der externen Platte
verwenden. Ein beschädigtes oder gerade migrierendes Dropbox-Inventar darf den
Zugriff auf Drive-Dateien oder die Wissensbibliothek nicht verhindern.

Die endgültigen Pfade legt der Plattformplan fest. Ein vorgeschlagenes
Instanzlayout ist `apps/<connector_id>/instances/<connection_id>/` mit
`state.sqlite`, `files/`, `versions/`, `staging/` und Metadatenexporten. Das ist
ein zukünftiges Layout, keine bereits anzuwendende Migrationsanweisung.
Im Inventar Verweise auf Geheimnisse speichern, keine Zugangsdaten.

| Inventarbereich | Erforderliche Datensätze |
| --- | --- |
| Verbindung | Anbieter-/Kontoidentität, gewählte Wurzelordner, Berechtigungen, Versionen von Fähigkeiten und Exportrichtlinie |
| Objekte und Varianten | Stabile entfernte IDs, soweit verfügbar, ursprüngliche Namen/Elternordner, Revisionsnachweise, lokale Pfade, Hashes, Bytezahlen, Exportformat, Metadatenherkunft |
| Arbeit und Fortschritt | Aufträge, Versuche, ausstehende Seiten, dauerhafte Arbeitseinträge, vollständig verarbeiteter Cursor, Abbruchstatus, letzter erfolgreicher Import, Fehler und Umfangsausnahmen |
| Aufbewahrung und Wiederherstellung | Beobachtungen zu entfernten fehlenden Objekten, vorherige lokale Versionen, Benutzeränderungen, Schemaversion, Migrations- und Wiederherstellungsnachweise |

Begrenzte Transaktionen und einen Schreiber je Instanz verwenden; die gemeinsame
Plattform stimmt umfangreiche Schreibzugriffe auf die HDD ab. Laufende
Datenbanken liegen auf lokalem ext4, nicht auf der entfernten Quellfreigabe.
Mit einer zurückhaltenden Journal-Konfiguration beginnen; ein Wechsel zu WAL
verlangt ausdrückliche Wiederherstellungs-/Auswurftests und das Erhalten seiner
Begleitdateien. Hier gelten [SQLites WAL-Regeln](https://www.sqlite.org/wal.html).
Vor Migrationen mit der [SQLite-Backup-API](https://www.sqlite.org/backup.html)
konsistente Datenbanksicherungen erzeugen; nur eine offene Datenbankdatei zu
kopieren ist nicht das vorgeschlagene Sicherungsverfahren.

Der Wechsel vom heutigen JSON-/rclone-Layout soll bewusst gewählt werden:
vorhandene Dateien unter `cloud/<profile_id>/` an ihrem Ort erfassen, ihre
Historie bewahren, unbekannte
entfernte Identitäten kennzeichnen und nicht beim ersten Start alles erneut
herunterladen oder verschieben. Lesbare Manifeste exportieren, damit die
Wiederherstellung nicht vollständig von einer einzigen Datenbank abhängt.

## 6. Erstimport und dauerhaft erfasste inkrementelle Arbeit

1. **Vorprüfung:** Registrierte Platte, Eigentümer, Speicherreservierung,
   entsperrte Zugangsdaten, Zielerreichbarkeit und gewählten Umfang prüfen.
   Auflisten, ohne beim Anbieter zu schreiben.
2. **Inventar:** Die gewählte Quelle seitenweise erfassen. Stabile IDs und genaue
   Umfangsgrenzen speichern; Namenskollisionen, Verknüpfungen, unzugängliche
   Elemente und exportpflichtige Objekte erkennen. Eine fehlgeschlagene
   Auflistung ist keine leere Quelle.
3. **Planung:** Arbeit vor dem Download dauerhaft speichern. Einen
   Idempotenzschlüssel aus Verbindung, Objektidentität, beobachteter Revision
   und Exportrichtlinie bilden. Eine wiederholte Seite oder ein erneut
   versuchter Auftrag darf keine künstlichen Versionen erzeugen.
4. **Übertragen und prüfen:** In eine eigene Vorbereitungsdatei der Instanz
   streamen. Nur fortsetzen, wenn entfernte Version und Bereichsabruf weiterhin
   passen. Verfügbare Anbieterprüfsummen prüfen, einen lokalen SHA-256 berechnen
   und das Format validieren.
5. **Übernehmen:** Die einzelne lokale Variante dauerhaft schreiben und atomar
   ersetzen, anschließend ihren Datenbankeintrag bestätigen. Diese Grenze für
   die Wiederherstellung nach Abstürzen protokollieren; eine Datenbanktransaktion
   allein macht beliebige Dateisystemschreibvorgänge nicht atomar. Ein älterer
   wiederholter Auftrag darf keine neuere abgeschlossene Version ersetzen.
6. **Fortschritt bestätigen:** Zwischenstände der Seitennavigation gemeinsam
   mit der dauerhaften Arbeitswarteschlange erhalten. Den vollständig
   verarbeiteten Quellcursor erst vorziehen, wenn die zugehörige Arbeit lokal
   umgesetzt ist, oder ungelöste Ausnahmen ausdrücklich melden. Teilweise
   importierte Bestände ehrlich anzeigen; dies ist kein atomarer Gesamtstand
   eines Kontos.

Bei Drive den Starttoken vor der ersten Auflistung erfassen, Änderungen nach
dieser Erfassung abgleichen und den neuen vollständig verarbeiteten Token erst
an der Übernahmegrenze bestätigen. Das offizielle
[Änderungsprotokoll](https://developers.google.com/workspace/drive/api/guides/manage-changes)
verwenden, nicht nur einen Zeitstempel als Grenze.

Bei OneDrive mit einer Delta-Auflistung beginnen, `@odata.nextLink` folgen und
anschließend `@odata.deltaLink` aufbewahren. Ein `410 Gone` erfordert eine neue
Auflistung. Lokale Versionen beim Neuaufbau des Inventars erhalten; die
beidseitigen Upload-/Löschbeispiele der Dokumentation nicht auf dieses
einseitige Archiv übertragen. [Graph-Delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0)
beschreibt diese Wiederherstellung. Rclones [`--onedrive-delta`](https://rclone.org/onedrive/#onedrive-delta)
beschleunigt rekursive Auflistungen; damit entsteht noch nicht unser dauerhaftes
Fortschrittsmodell.

Dropbox-Cursor können nach einem `409 reset` eine neue Erfassung verlangen;
dies beschreibt der [Leitfaden zur Änderungsverfolgung](https://docs.dropboxapi.com/dropbox-api/docs/detecting-changes).
NAS-/WebDAV-/S3-Adapter ohne freigegebenen dauerhaften Änderungsstrom gleichen
die Metadaten vollständig ab und überspringen unveränderte Dateien.
Regelmäßige Neuerfassungen bleiben auch für cursorbasierte Adapter verfügbar.
Geänderte Auswahlgrenzen machen die bisherige Aussage zum erfassten Umfang
ungültig.

## 7. Einrichtung, Authentifizierung und portable Geheimnisse

Die bestehende Einrichtung um einen anbieterspezifischen Assistenten ergänzen:
Umfang und Berechtigungen erklären, anmelden, Wurzelordner und Exportformate
wählen, Platzbedarf schätzen, einen kleinen lesbaren Dateiimport durchführen
und danach den ersten vollständigen Auftrag samt Zeitplan anbieten.
Anbieterspezifische Hilfe für Mandantenzustimmung, App-Kennwörter, lesende
NAS-Benutzer, Hostschlüssel und Zertifikatsfehler vorsehen. Benutzer nicht zum
Abschalten von TLS-Prüfungen oder Installieren beliebiger Webskripte auffordern.

Den kleinsten lesenden Zugriff anfordern, der den gewählten Bestand umfasst.
Drives [`drive.readonly`](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
ist umfassend und eingeschränkt freigabepflichtig; die Ordnerauswahl begrenzt
unser Verhalten, nicht die Berechtigung dieses Tokens. Delegierte
Microsoft-Dateileserechte und eng begrenzte NAS- oder Objektspeicherzugänge
je Operation abnehmen. Ein Backend mit umfassenderen Berechtigungen darf nicht
als technisch ausschließlich lesend dargestellt werden.

Die öffentliche Distribution braucht eine gepflegte OAuth-Anwendung,
veröffentlichte Datenschutzinformationen, freigegebene Weiterleitungsverfahren,
erforderliche Anbieterprüfungen sowie einen Weg zum Widerruf und erneuten
Verbinden. Rclone warnt derzeit davor, dass seine gemeinsame Google-Client-ID
im Laufe des Jahres 2026 eingestellt wird; darauf zu vertrauen ist keine
Release-Strategie. Siehe [rclone-Clientkonfiguration](https://rclone.org/drive/#making-your-own-client-id).

Einen verschlüsselten Tresor auf der externen Platte planen. Standardmäßig gibt
der Benutzer eine Passphrase manuell ein; sie bleibt für die entsperrte Sitzung
ausschließlich im RAM und wird nicht dauerhaft gespeichert. Ein Entsperrgeheimnis
in einem lokalen Zugangsdaten-Dienst zu speichern ist eine gesondert aktivierte
Ausnahme zur HDD-Speicherregel. Vor dem Aktivieren den genauen Speicherort auf
dem Computer, seinen Schutz und die Folgen für die Portabilität erklären:
Diese Entsperrmethode bleibt auf diesem Computer und reist nicht mit der
Datenplatte mit. Eine Möglichkeit zum Löschen des gespeicherten Hostgeheimnisses
vorsehen, ohne den Tresor oder archivierte Dateien zu löschen; manuelles
Entsperren und Offline-Anweisungen zur Wiederherstellung bleiben erhalten.

Dieselbe Regel gilt für unbeaufsichtigte Aufträge. Ohne die gesondert aktivierte
Ausnahme zur Speicherung auf dem Computer können sie einen bereits entsperrten
Tresor verwenden, müssen ansonsten aber auf den Benutzer warten. Ein Zeitplan
darf ein Entsperrgeheimnis nicht stillschweigend dauerhaft speichern.
Das Entsperrgeheimnis vom Tresor getrennt halten. Temporär entschlüsselte
Zugangsdaten gehören in privaten RAM oder RAM-basierten Laufzeitspeicher, nicht
in Kommandozeilen oder Protokolle. Nur für den Eigentümer zugängliche
Ordner/Dateien verwenden und den Eigentümer nach einem Computerwechsel prüfen.
Rechte wie `0600` verschlüsseln keine gestohlene Platte.

Verbindungsdatenbanken, Dateinamen, Tokens, Export-URLs, private Schlüssel und
echte Kontoprüfdaten dürfen niemals in GitHub, Releasearchive oder
Supportpakete gelangen. Supportexporte entstehen lokal, nach bewusster Auswahl
und mit entfernten vertraulichen Angaben. Beim Trennen eines Kontos werden
seine Zugangsdaten unabhängig vom Löschen archivierter Dateien widerrufen oder
entfernt.

## 8. Startprüfungen und Hintergrundaufträge

Der Desktop muss zügig mit dem zuletzt gespeicherten Status öffnen. Begrenzte
Hintergrundprüfungen nach Anmeldung, Entsperren der Platte und Änderungen der
Quellerreichbarkeit einplanen. Fehlendes Internet darf weder den Start blockieren
noch das Lesen lokaler Dateien verhindern. Erreichbarkeit ist quellbezogen:
Ein LAN-NAS kann während eines Internetausfalls erreichbar sein.

Vor einem Auftrag Datenträgeridentität/Platz, Konnektor-/Datenbankkompatibilität,
Zugangsdatenverfügbarkeit und eine für TLS/OAuth plausible Uhr prüfen.
Uhrprobleme melden, statt Prüfungen zu umgehen. Für Zeitlimits laufender
Aufträge monotone Zeit verwenden. Verpasste Termine zu einem Nachholversuch
zusammenfassen, nicht jeden verpassten Tag einzeln nachholen. Ruhezeiten,
Regeln für getaktete Verbindungen und Akkubetrieb erlauben.

Anbieterwartezeiten beachten; bei vorübergehenden Fehlern begrenzte exponentielle
Wartezeiten mit zufälliger Streuung verwenden. Eine abgewiesene Anmeldung soll
zum erneuten Verbinden auffordern, nicht endlos wiederholt werden. Gleichzeitige
Übertragungen begrenzen und das Speicherbudget der Plattform mit Karten- und
Wissensdownloads teilen. Zeitpläne je Verbindung führen: tägliche Prüfungen
sind ein sinnvoller Vorschlag für Dateien, Photos-Zustellungen folgen dagegen
dem tatsächlich verfügbaren Exportzeitplan.

Der Status jeder Verbindung soll ihren gewählten Umfang, die Methode
Auflistung/Cursor/Archiv, den letzten abgeschlossenen lokalen Abzug, den letzten
Versuch, die nächste Aktion, ausstehende oder nicht unterstützte Elemente und
den Platzbedarf aktueller Dateien und der Historie zeigen. Unbekannte Zahlen
bleiben unbekannt. Warten auf die Platte, fehlende Verbindung, abgelaufene
Autorisierung, erforderliche Neuerfassung und unlesbare Inhalte unterscheiden.
Ein kürzlich erfolgreicher Versuch ist kein Beweis für Aktualität gegenüber
der Quelle. Erforderliche ungelöste Elemente verhindern die Aussage eines
vollständigen Bestands; bereits heruntergeladene Dateien bleiben lesbar.

Ein Abbruch stoppt neue Arbeit, beendet Übertragungen innerhalb einer begrenzten
Frist, speichert fortsetzbare Zustände und lässt fertige Dateien lesbar.
Herunterfahren und sicheres Auswerfen schreiben Auftrags- und Datenbankzustände
vollständig. Nach dem Abziehen anhand der registrierten Datenträgeridentität
wieder verbinden; niemals ersatzweise in einen leeren Einhängeordner auf dem
Systemlaufwerk schreiben. Ein abgestürzter Auftrag gilt als unterbrochen,
nicht als erfolgreich.

## 9. Aufbewahrung, Bearbeitungen und Nachweise

Entferntes Löschen, verlorene Berechtigungen, eine nicht erreichbare Freigabe und
ein bewusst ausgeschlossener Ordner sind unterschiedliche Beobachtungen. Sie
erfassen, ohne automatisch die letzte lokale Kopie zu löschen. Eine ausdrücklich
gewählte Bereinigung soll betroffene Versionen vorab zeigen, Aufbewahrungsregeln
und geschützte Elemente beachten und ausreichend belegen, dass keine andere
benötigte Kopie entfernt wird. Platzmangel pausiert Übertragungen; er darf die
Sicherheitshistorie nicht stillschweigend löschen.

Heruntergeladene Originale zum Lesen öffnen. Bearbeiten erzeugt eine eigene Kopie
im Arbeitsdateibereich des Benutzers, verknüpft mit ihrer Quellversion.
Unerwartete Änderungen in verwalteten Verzeichnissen ebenfalls erkennen und
vor einem Ersetzen bewahren. Cloud2OfflineWerk lädt diese Änderungen nicht hoch
und leitet daraus keine Zusammenführungsregel ab.

Nachweise für abgeschlossene Übertragung, Anbieterprüfsummenvergleich, lokale
Integrität, Formatlesbarkeit und Benutzerabnahme getrennt führen. Ein lokaler
SHA-256 hilft bei späteren Beschädigungsprüfungen, beweist aber keine
Übereinstimmung mit einem entfernten Original, wenn der Anbieter keinen
vergleichbaren Hash liefert. Ein S3-ETag ist nicht grundsätzlich eine
MD5-Prüfsumme; [AWS dokumentiert die Ausnahmen](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html).
Die tatsächliche Nachweisstufe und verbleibende Ausnahmen angeben.

## 10. Abnahme und Reihenfolge der Implementierung

Zuerst den Inventar-/Auftragsvertrag und die Übernahme bestehender Bestände mit
NAS-/WebDAV-Prüfdaten umsetzen. Danach Drive-Dokumentexporte und OneDrive-
Dateiimporte abnehmen, anschließend deren dauerhafte Cursor. Parallel den
Photos-Archivimport entwickeln; automatisches Abholen zugestellter Archive
folgt erst nach bestandenen vollständigen mehrteiligen Importen. Dropbox/S3 und
weitere NAS-Modelle danach ergänzen. iCloud, Proton und geeignete
Data-Portability-Kategorien bleiben eigene Bewertungen.

Jede Konnektorversion muss Neustart/Abbruch, volle Platte, Abziehen, doppelte
Seiten, veraltete Cursor, geänderten Umfang, abgelaufene Zugangsdaten, umbenannte
Dateien, entfernte Löschungen und das Bewahren lokaler Bearbeitungen prüfen.
Begrenzten Speicherverbrauch auf dem 8-GB-Laptopprofil sowie Migration und
Rücknahme der eigenen Konnektordatenbank testen. Synthetische oder ausdrücklich
autorisierte Testkonten verwenden; keine privaten Datensätze in CI.

Die Offline-Abnahme muss die tatsächlichen Leser kalt starten: PDF-Suche/Seiten;
bearbeitbare Dokumente, Tabellen und Präsentationen in LibreOffice; Bilder in
aussagekräftiger Auflösung mit Zeitstempeln und Begleitdateien; Videos mit
funktionierenden Codecs; Archive durch Entpacken; anbieterspezifische Ausnahmen
wie Verknüpfungen oder Notizbücher. Fehlgeschlagene oder ungeprüfte Typen
erfassen, statt aus einer erfolgreichen Kopie auf Nutzbarkeit zu schließen.

Konnektorcode und Migrationen über überprüfte, signierte Aktualisierungspakete
veröffentlichen, die zum Plattformvertrag passen. Konnektorversionen von der
Inhaltsaktualität trennen, die vorherige Programmfassung und Datenbanksicherung
bewahren und die Rücknahme vor Aktivierung testen. Inhaltsdownloads dürfen
niemals neuen Konnektorcode ausführen. API-Änderungen erfordern gepflegte
Releases, auch wenn die Debian-Basis bewusst zurückhaltend aktualisiert wird.
Die abschließende Abnahme gilt einem lesbaren, wiederherstellbaren
Offline-Bestand, nicht einem grünen Übertragungszähler.
