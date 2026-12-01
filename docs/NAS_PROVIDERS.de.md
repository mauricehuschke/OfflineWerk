# Weitere Cloud- und NAS-Dienste verbinden

[English](NAS_PROVIDERS.md) | Deutsch

Mit **Cloud2OfflineWerk** bewahrst du ausgewählte Ordner aus Nextcloud, WebDAV,
Dropbox, S3-kompatiblem Speicher, SMB oder SFTP auf deiner Datenplatte auf.
Google Drive, Google Docs, OneDrive und Synology HTTPS-WebDAV stehen ebenfalls
im Verbindungsassistenten bereit. Verwende für Google Photos den getrennten
[Takeout-Importer](PHOTO_IMPORT.de.md).

Jede Verbindung besitzt eigene Dateien, Importstände und einen Verlauf. Ein Lauf
lädt neue oder geänderte Dateien herunter. Entfernte Löschungen löschen das
lokale Archiv nicht. Konflikte mit lokalen Änderungen benötigen eine Auswahl;
beide Versionen bleiben im Verlauf verfügbar. Die Abdeckung gilt nur für den
gewählten entfernten Pfad. Eine erfolgreiche Anmeldung beweist keine
vollständige Archivierung des Kontos oder NAS.

## Eine Verbindung einrichten und prüfen

1. Verbinde und registriere die Datenplatte und bereite unter **Datenplatte**
   die Anwendungsdaten vor. Beachte bei der ersten Nutzung die
   [Installation](INSTALL.de.md).
2. Erstelle oder entsperre unter **Datenplatte** den Zugangsdaten-Tresor. Bewahre
   die Tresorpassphrase getrennt von der Datenplatte auf. Zugangsdaten liegen
   verschlüsselt auf der Datenplatte und werden für die aktuelle Sitzung
   entsperrt.
3. Öffne **Cloud2OfflineWerk** und **Verbindung hinzufügen**. Wähle den Dienst,
   trage Anzeigename und Verbindungs-ID ein und wähle genau das rclone-
   `Remote:Pfad`, das du aufbewahren möchtest. Beispielsweise wählt
   `homecloud:Documents` den Ordner `Documents` eines Remotes namens `homecloud`.
   Eine Verbindungs-ID ist eine lokale Kennung und keine Anmeldung.
4. Lass **Geplante Importe aktivieren** bis zur Prüfung des Erstimports
   ausgeschaltet. Speichere die Verbindung und wähle **rclone-Assistent öffnen**.
   Erstelle das passende Remote anhand der folgenden Anbieterhinweise. Die
   Autorisierung benötigt die entsprechende Internet- oder LAN-Verbindung.
5. Besitzt du bereits eine passende rclone-Konfiguration, kannst du stattdessen
   **Vorhandene rclone-Konfiguration importieren** verwenden. Nur das gewählte
   Remote gelangt in den Tresor. Das Formular enthält Geheimnisse: Kopiere es
   nicht in Bildschirmfotos, Issues oder geteilte Notizen. Der Assistent
   akzeptiert keine beliebigen Backend-Optionen oder Shellbefehle.
6. Wähle **Importieren / Änderungen prüfen**. Prüfe den Endzustand der Aufgabe,
   Ausnahmen und Konflikte. Öffne beispielhafte lokale Dokumente, Bilder und
   Videos bei nicht erreichbarer Quelle. Prüfe deine wichtigsten Dateien
   einzeln.
7. Aktiviere den Zeitplan, sobald das funktioniert. Wähle ein geeignetes
   Intervall und bei Bedarf ein Bandbreitenlimit. **Nach Anmeldung und manuellem
   Entsperren prüfen** ermöglicht die Startprüfung, sobald Desktopsitzung und
   Tresor verfügbar sind. Ein unbeaufsichtigter Neustart entsperrt deine
   Zugangsdaten nicht automatisch.

Der eingebaute Einrichtungsassistent verwendet temporäre geschützte
Zugangsdaten-Dateien im RAM; seine angenommene Konfiguration wird wieder
verschlüsselt im Tresor gespeichert. Beim Import einer älteren
Klartextkonfiguration wird deren Ursprungsdatei nicht automatisch entfernt.
Prüfe Import und Wiederherstellung, bevor du diese ältere Kopie selbst entfernst.

Eine neue OAuth-Autorisierung, auch für Dropbox, verwendet den manuellen Ablauf
auf einem zweiten vertrauenswürdigen Rechner mit Browser und rclone. Der
OfflineWerk-Assistent öffnet keinen Standardbrowser. Folge der
[Cloud-Autorisierung](CLOUD_CONNECTIONS.de.md) und füge das zurückgegebene Token
an der verdeckten Eingabeaufforderung des Assistenten ein.

## Den richtigen Anbieter wählen

| Dienst | Verbindungsdaten | Besonders beachten |
| --- | --- | --- |
| Nextcloud | Die HTTPS-WebDAV-URL aus den Nextcloud-Dateieinstellungen; WebDAV-Anbieter `nextcloud`; Benutzername und App-Passwort. | Die URL enthält den richtigen Kontopfad. Geteilte Ordner hängen von den tatsächlichen Kontorechten ab. |
| Allgemeines WebDAV | Genauer HTTPS-Endpunkt; passender Anbieter oder `other`; eigenes Konto oder App-Passwort. | Allgemeine Server liefern möglicherweise keine verlässlichen Änderungszeiten oder Hashes. Prüfe Abdeckungsausnahmen. |
| Dropbox | Browserautorisierung für das gewünschte Konto; gewählter persönlicher oder Teampfad. | Das persönliche Hauptverzeichnis bedeutet keinen Zugriff auf jeden Teamordner. Prüfe Namensraum und tatsächliche Dateiliste. |
| S3-kompatibler Speicher | Anbieter, Region, nötigenfalls HTTPS-Endpunkt, Bucket und Präfix; eigene Zugangsdaten. | Vergib nur die benötigten Listen-/Leserechte für die gewählten Objekte. Objektversionen und Archivspeicherklassen benötigen eine getrennte Betrachtung. |
| SMB-NAS | NAS-Host, Freigabe, Konto, gegebenenfalls Domäne und Port. | Verwende das vertrauenswürdige LAN oder eine gesondert gesicherte Verbindung. Das NAS muss eingeschaltet und erreichbar sein. |
| SFTP-NAS/-Server | Host, Port, Konto und unterstützte Passwort-/Schlüssel-Zugangsdaten; geprüftes `known_hosts_file`. | Fehlende oder geänderte Hostschlüssel blockieren die Verbindung. Prüfe den Fingerabdruck unabhängig, bevor du ihm vertraust. |

Verwende bei allen Diensten nach Möglichkeit ein Konto, das auf die zu
archivierenden Ordner beschränkt ist. Der OfflineWerk-Import lädt nichts hoch,
spiegelt keine Löschungen und verändert keine entfernten Dateien.

### Nextcloud und WebDAV

Kopiere die in den Nextcloud-Dateieinstellungen angezeigte WebDAV-Adresse.
Leite sie nicht aus der Browseradresszeile ab. Erstelle ein App-Passwort und
wähle im Einrichtungsassistenten den Anbieter `nextcloud`. Verwende bei einem
anderen WebDAV-Dienst dessen dokumentierte HTTPS-Adresse und passenden Anbieter.
HTTP-Endpunkte werden abgewiesen. Siehe
[Nextcloud-WebDAV-Zugriff](https://docs.nextcloud.com/server/latest/user_manual/en/files/access_webdav.html)
und [rclone WebDAV](https://rclone.org/webdav/).

Ein lokales NAS kann einen privaten Hostnamen besitzen und trotzdem HTTPS
verwenden. Richte Zertifikat und Systemvertrauen korrekt ein; das Abschalten der
Zertifikatsprüfung ist kein zugelassener Ausweg. Der getrennte Anbieter
**Synology NAS — HTTPS-WebDAV** verwendet den WebDAV-Dienst des NAS. SMB oder
SFTP sind Alternativen, wenn diese Dienste auf deinem NAS aktiviert sind.

### Dropbox

Autorisiere das richtige Konto bei der Browseranmeldung des Anbieters. Prüfe den
gewählten Pfad vor einem großen Erstimport. Bei Dropbox Business unterscheiden
sich das persönliche Hauptverzeichnis und die Teamwurzel von rclone; ein
führendes `/` wählt die Teamwurzel, soweit dein Konto sie sehen darf. Siehe
[rclone-Dropbox-Konfiguration](https://rclone.org/dropbox/).

Native Dokumente wie Dropbox Paper können einen getrennten unterstützten Export
benötigen. Ein ungeklärtes natives Dokument bleibt eine Abdeckungsausnahme.
Gehe nicht davon aus, dass ein erfolgreicher Transfer gewöhnlicher Dateien
dieses Dokument offline lesbar gemacht hat.

### S3-kompatibler Speicher

Wähle genau den benötigten Bucket und Präfix. Verwende ausdrücklich im Tresor
gespeicherte Zugangsdaten; diese Einbindung lehnt die Zugangsdaten-Suche über
Umgebungsvariablen ab. Vergib für eine Downloadverbindung keine Schreib- und
Löschrechte. Der Import lädt nicht automatisch jede historische Objektversion
herunter. Folge für Objekte aus Archivspeicherklassen zuerst den
Wiederabrufhinweisen deines Anbieters, bevor du eine lokale Kopie erwartest.
Siehe [rclone S3](https://rclone.org/s3/).

Ein S3-ETag ist nicht allgemein eine MD5-Prüfsumme, insbesondere bei mehrteiligen
oder bestimmten verschlüsselten Objekten. OfflineWerk darf einen nicht
unterstützten entfernten Hash nicht als Beweis gleicher Dateiinhalte behandeln.
Siehe [Amazon-S3-Objektmetadaten](https://docs.aws.amazon.com/AmazonS3/latest/API/API_Object.html).

### SMB und SFTP

Erstelle für SMB ein NAS-Konto mit Leserechten für die gewählte Freigabe und
prüfe dessen tatsächlichen Ordnerzugriff. Bei einem Internetausfall können
lokales Netz und NAS weiterarbeiten; Stromausfall oder ein defekter Router
können diesen Zugriff entfernen. Bereits heruntergeladene OfflineWerk-Dateien
bleiben lokal. Siehe [rclone SMB](https://rclone.org/smb/).

Prüfe für SFTP den SSH-Fingerabdruck des Servers über einen unabhängigen
vertrauenswürdigen Weg, beispielsweise die NAS-Konsole oder eine bereits
vertrauenswürdige Administration. Speichere eine korrekte `known_hosts`-Datei
innerhalb der registrierten Datenbibliothek und richte ihren absoluten Pfad als
`known_hosts_file` ein. Sie enthält öffentliche Hostschlüssel, keinen privaten
Anmeldeschlüssel. Das bloße Abrufen eines Schlüssels über dieselbe ungeprüfte
Verbindung belegt die Serveridentität nicht.

OfflineWerk verlangt die Hostschlüsselprüfung, obwohl die allgemeinen
SFTP-Standardeinstellungen von rclone sie auslassen können. Eigene Shell- oder
Hashbefehle in einer importierten Konfiguration werden ebenfalls abgewiesen.
Eine Hostschlüsseländerung benötigt eine Prüfung und einen neu verifizierten
Eintrag. Siehe [rclone SFTP](https://rclone.org/sftp/).

## Das lokale Archiv pflegen

Prüfe Aufgaben nach dem erneuten Verbinden mit Internet oder NAS. Ein gesperrter
Tresor, fehlende Platte, unerreichbare Quelle, abgelaufene Autorisierung oder
Platzmangel können einen geplanten Import blockieren. Entsperre oder korrigiere
die betreffende Verbindung und setze die Aufgabe fort oder wiederhole sie. Das
Datum der letzten Prüfung ist nur zusammen mit dem gewählten Umfang und offenen
Ausnahmen aussagekräftig.

Halte beim Sichern der registrierten Bibliothek auf ein zweites Gerät Dateien,
Verlauf und Datenbank jeder Verbindung zusammen. Das Archiv ist kein atomarer
Snapshot eines sich verändernden entfernten Dienstes. Prüfe Wiederherstellung
und Offline-Öffnen, bevor du dich bei einem Ausfall darauf verlässt.

Anbieterdefinitionen und lokale Validierung sind in OfflineWerk enthalten.
Automatische Archivimport-Prüfungen belegen keinen Test mit einem echten
Dropbox-, NAS-, Nextcloud- oder S3-Konto. Erstimport und beispielhafte
Offline-Dateiprüfungen bleiben mit deinen tatsächlichen Konten, Serverversionen
und Geräten notwendig.
