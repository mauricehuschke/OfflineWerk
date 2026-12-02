# Cloud- und NAS-Dateien in OfflineWerk behalten

[English](CLOUD_CONNECTIONS.md) | Deutsch

Öffne **Cloud2OfflineWerk** im [OfflineWerk-Dashboard](DASHBOARD.de.md), um eine Verbindung
anzulegen, zu autorisieren, ihre Dateien zu importieren und spätere Änderungen
zu prüfen. Die heruntergeladenen Dateien liegen auf deiner registrierten externen
Datenplatte. Du kannst sie ohne Netzwerk lesen; neue Änderungen benötigen
weiterhin Zugriff auf die ausgewählte Quelle.

## Vor der ersten Verbindung

Bereite unter **Datenplatte** die App-Ordner vor und erstelle deinen verschlüsselten
Zugangsdaten-Tresor. Folge bei Bedarf [Datenplatte und Wiederherstellung](STORAGE_LIFECYCLE.de.md).
Entsperre den Tresor für Einrichtung und Importe. Bereits vorhandene Dateien
kannst du auch mit gesperrtem Tresor lesen.

Plane Platz für den Erstdownload, alte und neue Kopien geänderter Dateien und
die Betriebsreserve der Datenplatte von 20 GiB ein. Ältere Versionen und
Konfliktkopien bleiben erhalten; es gibt keine automatische Bereinigung des
Verlaufs. Das Archiv ist keine zweite physische Sicherung. Nimm es in deine
Wiederherstellungsroutine mit einer separaten Platte auf.

## Verbindung anlegen und autorisieren

1. Wähle den Dienst. Vergib einen erkennbaren Namen und eine dauerhafte ID,
   beispielsweise `family-drive`. IDs enthalten Kleinbuchstaben, Ziffern, `_`
   oder `-`. Das Präfix `photos-` ist für Fotoarchiv-Importe reserviert.
2. Gib das gewählte rclone-Remote und den Ordner an, etwa `family:Documents`.
   `family` ist der Remote-Name in der rclone-Konfiguration, nicht deine
   E-Mail-Adresse. Nutze getrennte Verbindungen für getrennte Konten oder
   wesentlich andere Datenbereiche.
3. Lege Prüfintervall und optionales Bandbreitenlimit fest. Lasse den Zeitplan
   während der Prüfung des Erstimports ausgeschaltet.
4. Wähle **rclone-Assistent öffnen**. Das Terminal stellt die unterstützten
   Anbieterfragen. Bei OAuth-Diensten folgst du den Autorisierungsanweisungen auf
   einem zweiten vertrauenswürdigen Rechner und fügst das zurückgegebene Token
   verdeckt ein. Remote und Backend sind durch deine Verbindung festgelegt.
   OfflineWerk verschlüsselt die entstandene Konfiguration im Tresor.
5. Alternativ öffnest du **Vorhandene rclone-Konfiguration importieren** und fügst
   eine ausdrücklich ausgewählte Konfiguration ein. Nur der passende Remote-Abschnitt
   wird übernommen. Nicht unterstützte Optionen werden abgewiesen, nicht still ignoriert.
6. Wähle **Importieren / Änderungen prüfen** und kontrolliere Aufgabe und
   Abdeckungsausnahmen. Eine angenommene Konfiguration bleibt **Eingerichtet —
   Erstimport noch nicht geprüft**, bis auch die Dateien geprüft wurden.

OfflineWerk erstellt keine eigene Google- oder Microsoft-OAuth-Anwendung.
Prüfe den tatsächlichen Zustimmungsdialog sowie Konto und Berechtigungen. Eine
Organisation kann die Freigabe durch einen Administrator verlangen. Erneuere
verweigerten oder widerrufenen Zugriff über die Einrichtung und wähle anschließend
**Fortsetzen / erneut versuchen** für die blockierte Aufgabe.

Der Assistent verwendet immer rclones manuelle/headless Autorisierung und öffnet
keinen Standardbrowser auf OfflineWerk. Seine Terminalkonfiguration ist temporär
und privat. Für eine neue OAuth-Anmeldung benötigst du einen zweiten
vertrauenswürdigen Rechner mit internetfähigem Browser und kompatibler
rclone-Version. Führe dort genau den angezeigten Autorisierungsbefehl aus.
Behandle das zurückgegebene Token wie ein Passwort. Der Import einer vorhandenen
Konfiguration bleibt verfügbar, wenn du die Autorisierung bereits abgeschlossen
hast. Der offizielle
[rclone-Leitfaden für entfernte Einrichtung](https://rclone.org/remote_setup/)
beschreibt diesen Ablauf.

## Google Drive, Docs, Sheets und Slides

Wähle das Backend **drive** und den Bereich **drive.readonly**. Wähle den vorgesehenen
persönlichen Ordner oder den Stamm einer geteilten Ablage. Erteilter Zugriff
beweist nicht, dass jede freigegebene Datei sichtbar ist; prüfe Bereich und
Beispieldateien selbst.

Gewöhnliche Dateien behalten ihr Format. Unterstützte Google-Dokumente erhalten
zwei getrennte Downloads:

| Quelle | Bearbeitbare Kopie | Lesekopie |
| --- | --- | --- |
| Google Docs | DOCX | PDF |
| Google Sheets | XLSX | PDF |
| Google Slides | PPTX | PDF |

Die Kopien werden anhand der Objekt-ID der Quelle zugeordnet. OfflineWerk prüft
die Quelle vor und nach dem Kopieren. Ändert sie sich während des Laufs, bleibt
das Ergebnis unvollständig. PDF-Signatur und Office-Containerstruktur werden
geprüft; Darstellung, Formeln und Seitenlayout musst du weiterhin anhand
repräsentativer Dokumente öffnen und prüfen. Dies ist kein atomarer Snapshot
eines Google-Kontos.

Forms und andere nicht unterstützte native Objekte erscheinen als
Abdeckungsausnahmen. Fehlende oder ungültige Exporte werden nicht zu leeren,
erfolgreichen Dateien. Google-Dokumente können außerdem die Exportgrenze
überschreiten: Googles Dokumentation zu `files.export` nennt 10 MB für den
exportierten Inhalt. Kommentare, Freigaberechte und vollständige Versionsgeschichte
gehören nicht zu diesem Dateiimport. Siehe
[rclones Drive-Exportdokumentation](https://rclone.org/drive/) und
[Googles Export-API-Grenzen](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export).

## Microsoft OneDrive

Wähle **onedrive** und in rclone den vorgesehenen Bereich Personal, Business oder
Dokumentbibliothek. Kontrolliere Konto, Laufwerk und Mandant beim Anbieter.
Die Verbindung liest und listet Dateien; sie lädt keine lokalen Änderungen hoch
und löscht keine entfernten Dateien. Die Anbieterautorisierung kann dennoch
weitergehende Rechte anfordern: Prüfe den Zustimmungsdialog.

OneNote-Notizbücher werden ausdrücklich in Listen angefordert und, soweit
sichtbar, als nicht unterstützt gemeldet. Sie werden nicht in nutzbare
Offline-Notizbücher umgewandelt. Freigaben und Organisationsbibliotheken benötigen
einen eigenen geprüften Bereich; ihre Sichtbarkeit lässt sich nicht aus einem
persönlichen Stammverzeichnis ableiten. Beachte die aktuellen
[rclone-Grenzen für OneDrive](https://rclone.org/onedrive/).

## Synology NAS

Aktiviere auf dem NAS HTTPS in **WebDAV Server**. Erstelle ein eigenes Konto mit
Leserechten für die vorgesehenen Freigaben. Verwende das Backend **webdav** mit
Anbietertyp **other**. Trage in rclone die genaue HTTPS-Adresse des NAS und den
konfigurierten Port ein. Das Zertifikat muss zum Hostnamen passen und vom
OfflineWerk-Host als vertrauenswürdig anerkannt sein. Das Abschalten der
Zertifikatsprüfung wird nicht unterstützt.

Ein erreichbares NAS im LAN kann auch bei ausgefallenem öffentlichem Internet
Dateien liefern. OfflineWerk prüft die konfigurierte Quelle direkt und verlangt
vorher keinen erfolgreichen Internettest. QuickConnect ist kein WebDAV-Endpunkt.
Siehe [Synologys WebDAV-Zugriffsanleitung](https://kb.synology.com/en-sg/DSM/tutorial/How_to_access_files_on_Synology_NAS_with_WebDAV)
und [seine Hilfe bei Verbindungsproblemen](https://kb.synology.com/en-my/DSM/tutorial/How_to_fix_WebDAV_connection_issues).

Diese Verbindung importiert Dateien. NAS-Anwendungen, Systemeinstellungen und
die Wiederherstellung eines Hyper-Backup-Archivs brauchen eigene Werkzeuge und
ein eigenes Wiederherstellungsverfahren.

## Spätere Läufe, Änderungen und Löschungen

Aktiviere den Zeitplan nach Prüfung des Erstimports. Auch die Prüfung nach
Anmeldung wartet auf dein manuelles Entsperren des Tresors. Aufgaben und
Kontrollpunkte überstehen einen Neustart; Zugangsdaten werden beim Booten nicht
automatisch entsperrt. Eine nicht erreichbare Quelle wird verzögert erneut geprüft,
höchstens dreimal automatisch je Aufgabe. Andere fehlgeschlagene Läufe warten auf
das konfigurierte Intervall oder deinen ausdrücklichen Wiederholungsversuch.
Du kannst eingeplante oder laufende Aufgaben pausieren.

Jeder Lauf holt ein vollständiges Metadateninventar; rclone übernimmt dabei die
Seitennavigation des Anbieters. Danach werden geänderte Dateien kopiert. Es wird
kein Google- oder Microsoft-Delta-Cursor gespeichert. Liefert ein Anbieter
keinen brauchbaren Inhaltshash, werden scheinbar unveränderte gewöhnliche Dateien
erneut gelesen, damit Änderungen trotz gleicher Größe oder Zeitangabe auffallen.
Geänderte gewöhnliche Dateien werden zur Byteprüfung ein zweites Mal gelesen;
plane dafür ungefähr zwei Downloads ein. Quellen ohne Hashes können mehr
Datenverkehr erfordern. Für Google-Exporte gelten die oben beschriebenen getrennten
Struktur- und Quellenprüfungen.

Eine entfernte Löschung erzeugt einen Löschvermerk in der lokalen Datenbank.
Deine heruntergeladene Datei bleibt bestehen. Weicht deine lokale Datei von der
zuletzt gespeicherten Kopie ab, wird die neue entfernte Version getrennt als
Konflikt aufbewahrt. **Lokale Änderung behalten** lässt deine Bearbeitung aktiv
und zeigt weiterhin unvollständige Abdeckung. **Entfernte Version verwenden**
bewahrt die Bearbeitung im Verlauf auf und aktiviert danach die geprüfte entfernte
Kopie. Eine spätere entfernte Änderung erzeugt erneut einen Konflikt mit einer
behaltenen lokalen Abweichung. Es wird nichts still hochgeladen oder entfernt gelöscht.

| Aufgabenstatus | Was du tun kannst |
| --- | --- |
| Eingeplant / Läuft | Warten oder Aufgabe pausieren. |
| Pausiert / Unterbrochen | Bei Bedarf fortsetzen; vorbereitete geprüfte Dateiübernahmen werden zuerst wiederhergestellt. |
| Quelle nicht erreichbar | Quelle wieder erreichbar machen; bisherige Downloads bleiben verfügbar. |
| Entsperren oder Anmeldung erneuern | Tresor entsperren oder Anbieteranmeldung erneuern, dann erneut versuchen. |
| Datenplatte nicht verfügbar | Registrierte Platte wieder anschließen und erneut entsperren. |
| Mehr freier Speicher nötig | Verlauf und andere Daten prüfen; es wird nichts automatisch gelöscht. |
| Unvollständig | Ausnahmen, nicht unterstützte Objekte und lokale Konflikte prüfen. |
| Ausgewählter Bereich geprüft | Dieser beobachtete Bereich hat seine Prüfungen bestanden; Beispieldateien offline öffnen. |

Der Zeitpunkt der letzten erfolgreichen Prüfung bleibt bei einem späteren Fehler
erhalten; der aktuelle Status zeigt den Fehler. Ein alter erfolgreicher Import
wird niemals als frisch erfolgreicher Download ausgegeben.

## Wo deine Dateien liegen

Die Pfade beziehen sich auf den OfflineWerk-Datenstamm auf deiner HDD:

| Pfad | Inhalt |
| --- | --- |
| `apps/cloud/instances/<id>/files/originals/` | Importierte gewöhnliche Dateien |
| `apps/cloud/instances/<id>/files/exports/editable/` | Bearbeitbare Google-Exporte |
| `apps/cloud/instances/<id>/files/exports/pdf/` | Google-PDF-Exporte |
| `apps/cloud/instances/<id>/versions/` | Frühere Versionen, lokale Änderungen und Konflikte |
| `apps/cloud/instances/<id>/exports/last-run.json` | Begrenzter Abdeckungsbericht |
| `apps/cloud/instances/<id>/state.sqlite` | Privates Verbindungsinventar und Wiederherstellungsjournal |

Nur der Teilbaum `files` ist für gewöhnliches Durchsuchen und Medienindexierung
vorgesehen. Lösche `state.sqlite`, `staging` oder `versions` nicht, um einen Fehler
zu beseitigen. Nach unterbrochenem abschließendem Umbenennen kann die bisherige
Kopie im Verlauf liegen, bis der nächste Worker die ausstehende Übernahme
wiederherstellt. Ein unterbrochener einzelner Download kann von vorn beginnen;
Fortsetzung ab einem Byteoffset wird nicht zugesagt.

## Kapazitäts- und Prüfgrenzen

Ein ausgewählter Stamm ist auf 100.000 gelistete Objekte und 64 MiB je
Inventarantwort begrenzt. Teile größere Bäume in getrennte Verbindungen auf.
Eine Datei ist auf 2 TiB sowie tatsächlichen freien Platz zuzüglich Betriebsreserve
begrenzt; deine 2-TB-Platte erreicht ihre Platzgrenze früher. Ein Quellenbefehl
ist auf acht Stunden begrenzt. Diese Grenzen verhindern unbegrenzt laufende
Aufgaben auf dem Host.

Für diese Implementierung bestehen automatisierte Nachweise mit tatsächlichen
lokalen rclone-Dateiübertragungen, SQLite-Persistenz, verschlüsselten Zugangsdaten,
unterbrochenen Übernahmen, Konflikten und kontrollierten Google-Export-Testdaten.
Diese Testdaten belegen keine Live-Kompatibilität von Google-/Microsoft-Konten,
NAS-Abnahme, Verhalten des OAuth-Browsers oder Hardwareabnahme des Gesamtimages.
Prüfe deine eigenen ausgewählten Quellen und das Lesen nach einem Kaltstart ohne
Netzwerk, bevor du dich darauf verlässt.
