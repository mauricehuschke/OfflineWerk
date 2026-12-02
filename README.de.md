# OfflineWerk OS

[English](README.md) | Deutsch

**Dein eigener Offline-Computer für Wissen, Weltkarten und persönliche Dateien.**

OfflineWerk OS ist ein Linux-System auf Debian-Basis, das du auf einem geeigneten eigenen Computer installierst. Solange Internet verfügbar ist, lädst du deine Inhalte herunter. Danach kannst du sie auch ohne Internetverbindung benutzen. Programme liegen auf dem Systemlaufwerk; dein großer Datenbestand bleibt auf einer getrennten externen HDD oder SSD.

## Verfügbarkeit

**OfflineWerk OS 0.2.1 ist eine Vorabversion. Es gibt derzeit noch kein auf echter Hardware freigegebenes Installationsabbild zum Herunterladen.** Verwende diese Fassung noch nicht als einzige Informations- oder Navigationsquelle für einen Netzausfall.

Ein ZIP-Archiv des Repositorys oder ein als „Source code“ bezeichnetes Downloadarchiv ist kein Installationsmedium. Wenn ein installierbares Abbild freigegeben wird, werden sein Gerätetyp, sein Freigabestand und die zugehörige Prüfsumme ausdrücklich angegeben. Bis dahin steht hier kein Installationsdownload bereit.

Öffne dein gemeinsames Dashboard über den OfflineWerk-Starter. Dort wechselst du zwischen Englisch und Deutsch, prüfst die Datenplatte und öffnest deine Anwendungen. Nach der Zuordnung einer bestehenden Platte wählst du **Anwendungsdaten vorbereiten**; vorhandene Sammlungen bleiben erhalten. Die [Dashboard-Anleitung](docs/DASHBOARD.de.md) erklärt den Ablauf.

## Was du damit machen kannst

| Bereich | Dein Offline-Bestand |
|---|---|
| Wissen | Ausgewählte Wissensarchive herunterladen und mit Kiwix lokal lesen und durchsuchen, beispielsweise die deutschsprachige Wikipedia. |
| Weltkarten | Das vollständige angebotene CoMaps-Weltarchiv vorbereiten und in CoMaps mit Offline-Suche, Routenplanung und topografischen Informationen verwenden. |
| Zusätzliche Karten | Eigene passende Rasterkarten im Browser betrachten. Dieser Zusatzbetrachter bietet keine Routenberechnung. |
| Persönliche Dateien | Dokumente auf der Datenplatte ablegen und mit den mitgelieferten Programmen öffnen. |
| Cloud2OfflineWerk | Google Drive/Docs, OneDrive oder Synology WebDAV einrichten, Zugangsdaten im verschlüsselten Tresor behalten und geplante Importe sowie Konflikte mit lokalen Änderungen prüfen. |
| Weitere Cloud- und NAS-Dienste | Nextcloud, WebDAV, Dropbox, S3-kompatiblen Speicher, SMB oder SFTP über denselben geführten Importablauf verbinden. |
| Fotoexporte | Google-Takeout-Teile importieren, JSON-Metadaten zuordnen und Folgeexporte mit sichtbarer Abdeckung und Prüfung fehlender Teile aufbewahren. |
| Aktualisierung | Neue Inhalte bei bestehender Internetverbindung laden, ihren Status sehen und bei verwalteten Archiven zu einer aufbewahrten Vorversion zurückkehren. |
| Medien | Lokale Musik, Bilder und Videos durchsuchen, Wiedergabelisten/Alben und Abspielpositionen speichern und passende Dateien im Browser oder installierten VLC öffnen. |
| Praktische Anleitungen | Zehn zweisprachige Anleitungen für Vorsorge, Zelt/Tarp, einfache Knoten, ein erlaubtes Lagerfeuer und Geräteplanung installieren; Checklisten und eigene Notizen je Ausgabe speichern. |
| 3D-Abbildungen | Lokale Schemata zur Körperorientierung, zu Unterständen und Knoten oder ein unterstütztes 360°-Foto mit Tastatursteuerung und vollständiger Text-/2D-Alternative betrachten. |

Öffne **Vorsorge**, **Draußen** oder **Reparatur und Energie** und wähle **Mitgelieferte Übungsanleitungen installieren**, um die enthaltenen eigenen Anleitungen auf deine Datenplatte zu kopieren. Die [Anleitungsübersicht](docs/INSTRUCTIONS.de.md) erklärt Übungen, Updates und optionale Abbildungen. **Erste Hilfe** besitzt getrennte Lern- und Notfallinformationsansichten; ein unabhängig freigegebenes medizinisches Paket ist nicht enthalten.

**3D-Beispiele** verwendet das enthaltene Three.js ohne Netzwerkanfragen.
Die [3D-Anleitung](docs/3D_GUIDES.de.md) erklärt Steuerung, lokale Panoramen und
Grafikgrenzen. Schemata sind keine medizinische Freigabe oder Baufreigabe.

Die Programme gehören in das passende OfflineWerk-Installationsabbild. Große Karten- und Wissensbestände werden bei der Ersteinrichtung separat heruntergeladen. Die Auswahl einer Quelle allein macht ihren Inhalt noch nicht offline verfügbar.

## Für welche Geräte ist OfflineWerk vorgesehen?

| Gerät | Vorgesehene Ausgabe | Aktueller Stand |
|---|---|---|
| 64-Bit-PC oder Laptop mit Intel- oder AMD-Prozessor | PC-Installationsabbild auf Debian 13 | In Vorbereitung; noch keine allgemeine Hardwarefreigabe. |
| Raspberry Pi 4 Model B oder Raspberry Pi 5 mit mindestens 4 GB RAM | Eigenes 64-Bit-Abbild auf Raspberry Pi OS 13 | In Vorbereitung; noch kein auf diesen Geräten geprüftes Abbild. |

Das PC-Abbild ist nicht für ARM-Computer bestimmt. Andere Raspberry-Pi-Modelle, beliebige ARM-Geräte und Apple-Silicon-Macs sind durch diese Liste nicht abgedeckt. Prüfe vor dem Installieren immer die Geräteliste der konkreten Veröffentlichung.

Für einen PC sind **8 GB RAM** und **128 GB Systemlaufwerk** ein sinnvoller Ausgangspunkt. Für den Raspberry Pi sind **mindestens 4 GB RAM** und eine **microSD-Karte mit mindestens 32 GB** vorgesehen; empfohlen sind 8 GB RAM und 64 GB microSD. Hinzu kommt jeweils eine **externe Datenplatte**, für einen größeren Bestand beispielsweise mit **2 TB**. Beim Raspberry Pi brauchst du außerdem ein passendes Netzteil sowie Bildschirm, Tastatur und Maus. Diese Ausstattung ist keine Garantie für jedes Gerät oder jede Datensammlung. Für die Ersteinrichtung und neue Inhalte benötigst du Internet.

## So richtest du deinen Offline-Computer ein

Sobald ein passendes freigegebenes Abbild vorliegt:

1. **Geräteausgabe auswählen.** Nimm das Abbild für deinen PC oder dein ausdrücklich unterstütztes Raspberry-Pi-Modell und prüfe seine mitgelieferte Prüfsumme.
2. **System installieren.** Beim PC startest du vom Installationsstick und wählst das Systemlaufwerk. Beim Raspberry Pi schreibst du dessen eigenes Abbild auf das dafür vorgesehene Systemmedium. Sichere vorhandene Daten vorher; das Schreiben eines Abbilds überschreibt das gewählte Medium.
3. **Datenplatte verbinden.** Verwende eine separate, beschreibbare externe HDD oder SSD mit ext4. Eine verschlüsselte Platte musst du zuerst entsperren. Du kannst eine vorhandene Platte ohne Formatieren übernehmen oder eine andere Platte ausdrücklich mit gerätegebundener Löschbestätigung vorbereiten; siehe [Datenträgereinrichtung und Wiederherstellung](docs/STORAGE_LIFECYCLE.de.md).
4. **OfflineWerk öffnen.** Starte „OfflineWerk“ im Anwendungsmenü und registriere die vorbereitete Datenplatte im Einrichtungsassistenten.
5. **Bestand herunterladen.** Wähle Wissensarchive, prüfe den Weltkartenplan und richte bei Bedarf deine Cloud-Zugänge ein. Warte auf die tatsächlich bestätigten Downloads.
6. **Ohne Internet ausprobieren.** Trenne die Netzwerkverbindungen, starte neu und öffne Wissen, Karten und wichtige Dokumente. Plane auch eine Route, die du später wirklich benötigen würdest.

Die [Anleitung zu Installation, Ersteinrichtung und Nutzung](docs/INSTALL.de.md) führt durch diese Schritte. Die [Hinweise zu den Inhaltsquellen](catalogs/README.de.md) erklären, welche Inhalte sich automatisch aktualisieren lassen.

## Was du vor dem ersten großen Download wissen solltest

**Plane Platz für neue und vorherige Ausgaben ein.** Der Weltkartenplan zeigt dir vor dem Laden die aktuelle Dateizahl und Gesamtgröße. Ein Update kann vorübergehend Platz für mehrere vollständige Ausgaben benötigen. Wissensarchive und Cloud-Dateien kommen hinzu. Frühere Fassungen werden nicht automatisch entfernt.

**Cloud-Kopien laufen in eine Richtung.** OfflineWerk lädt vom Anbieter auf deine Datenplatte. Lokale Bearbeitungen werden als Konflikte erhalten und nicht hochgeladen. Unterstützte Google-Dokumente erhalten bearbeitbare und PDF-Kopien; nicht unterstützte Objekte bleiben sichtbare Ausnahmen. Eine neue OAuth-Autorisierung verwendet einen zweiten vertrauenswürdigen Rechner mit Browser und rclone. Folge der [Cloud- und NAS-Anleitung](docs/CLOUD_CONNECTIONS.de.md) und öffne wichtige Dateien anschließend ohne Netzwerk.

**Karten haben inhaltliche Grenzen.** Offline-Suche und Routen beruhen auf den gespeicherten Daten. Aktueller Verkehr, neue Sperrungen und eine lückenlose Erfassung jedes Weges oder jeder Adresse sind damit nicht zugesichert. Topografische Informationen ersetzen kein weltweit vollständiges amtliches Kartenwerk. Für eine laufende Standortanzeige benötigt dein Computer einen passenden, tatsächlich offline funktionierenden GPS-/GNSS-Empfänger.

**Eine Datenplatte ist noch keine zweite Sicherung.** Bewahre unersetzliche Dokumente zusätzlich auf einem anderen Datenträger auf. Schließe Programme und wirf die Datenplatte sauber aus, bevor du sie abziehst.

Die [Fotoimport-Anleitung](docs/PHOTO_IMPORT.de.md) erklärt, wie du vollständige
oder inkrementelle Google-Photos-Exporte bereitstellst. OfflineWerk importiert
die gelieferten Archive; es fordert Takeout-Exporte nicht automatisch an und
belegt keine vollständige Sicherung des aktuellen Kontos. Siehe
[weitere Cloud- und NAS-Dienste](docs/NAS_PROVIDERS.de.md) für Einrichtung und
Grenzen der einzelnen Anbieter.

## Im Alltag

Öffne „OfflineWerk“, verbinde deine Datenplatte und prüfe die **Übersicht**. **Wissen**, **Karten**, **Dateien**, **Medien** und **Cloud2OfflineWerk** öffnen deine Sammlungen und Werkzeuge. Über die Sprachauswahl wechselst du zwischen Englisch und Deutsch. Erweiterte Quellen- und Weltkarteneinstellungen bleiben unter **Sammlungen und Quellen einrichten** verfügbar; diese Steuerungen sind derzeit auf Deutsch.

Automatische Aktualisierungen benötigen ein eingeschaltetes Gerät, eine angemeldete Sitzung und die verfügbare Datenplatte. Cloud-Aufgaben warten zusätzlich auf das manuelle Entsperren des Tresors und eine erreichbare Quelle; ein NAS im LAN funktioniert auch ohne öffentliches Internet. Ein fehlgeschlagener Download wird nicht als neue verfügbare Archivfassung angezeigt. Wiederhole deinen praktischen Test ohne Netzwerk nach wichtigen Änderungen.

Updates einer bestehenden Installation beschreibt [OfflineWerk aktuell halten](docs/MAINTENANCE.de.md). Kompatible App- und Inhaltsupdates erhalten deine Daten und benötigen kein neues Installationsabbild.

## Lizenz und Quellen

OfflineWerk selbst steht unter der [MIT-Lizenz](LICENSE). Die mitgelieferten Programme sowie Karten, Wissensarchive und andere Inhalte behalten ihre eigenen Lizenzen und Quellenangaben. Diese Hinweise bleiben auch bei einer Weitergabe des Systems oder seiner Inhalte maßgeblich.
