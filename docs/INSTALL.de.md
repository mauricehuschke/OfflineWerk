# OfflineWerk installieren und benutzen

[English](INSTALL.md) | Deutsch

Diese Anleitung führt dich vom passenden Installationsabbild bis zu einem tatsächlich offline nutzbaren Bestand. OfflineWerk ist für eigene geeignete Computer vorgesehen. Wissen, Karten und persönliche Dateien liegen auf einer getrennten externen Datenplatte.

**Aktueller Stand:** Es gibt noch kein auf echter Hardware freigegebenes Installationsabbild. Die folgenden Schritte beschreiben den vorgesehenen Weg für ein passendes freigegebenes Abbild. Ein Quellcodearchiv oder ein einzelnes Anwendungspaket ersetzt dieses vollständige Installationsmedium nicht.

## 1. Das passende Gerät und Abbild wählen

| Dein Gerät | Benötigtes Abbild | Was du beachten musst |
|---|---|---|
| 64-Bit-PC oder Laptop mit Intel- oder AMD-Prozessor | OfflineWerk-PC-Abbild auf Debian 13 | Der Computer muss zur Geräteliste der konkreten Veröffentlichung passen. |
| Raspberry Pi 4 Model B oder Raspberry Pi 5 mit mindestens 4 GB RAM | Eigenes OfflineWerk-Raspberry-Pi-Abbild auf Raspberry Pi OS 13, 64 Bit | Das PC-Abbild funktioniert hier nicht. Andere Pi-Modelle sind bisher nicht vorgesehen. |

Für beide Gerätefamilien ist die praktische Hardwareprüfung noch offen. Ein vorgesehenes Modell ist deshalb noch keine bestätigte Freigabe. Verwende immer die Hinweise zur konkreten Veröffentlichung.

Für einen PC sind **8 GB RAM** und eine **128-GB-System-SSD** ein sinnvoller Ausgangspunkt. Für den Raspberry Pi sind **mindestens 4 GB RAM** und eine **microSD-Karte mit mindestens 32 GB** vorgesehen; empfohlen sind **8 GB RAM** und **64 GB microSD**. Eine **externe Datenplatte mit 2 TB** bietet bei beiden Gerätefamilien Platz für einen größeren Bestand. Der Raspberry Pi benötigt außerdem ein ausreichend versorgendes Netzteil und gegebenenfalls eine eigene Stromversorgung für die externe Datenplatte.

Halte außerdem Bildschirm, Tastatur, Maus und eine Internetverbindung für die erste Einrichtung bereit. Wenn du später deinen Standort auf der Karte sehen möchtest, brauchst du zusätzlich einen nachweislich mit deinem Gerät funktionierenden GPS-/GNSS-Empfänger.

## 2. Systemabbild prüfen und auf ein Startmedium schreiben

Sobald ein freigegebenes Abbild vorliegt:

1. Lade die ausdrücklich für dein Gerät bezeichnete Abbilddatei und ihre zugehörige SHA-256-Prüfsumme herunter.
2. Vergleiche die Prüfsumme der heruntergeladenen Datei mit dem veröffentlichten Wert. Verwende dafür die Prüfsummenfunktion eines geeigneten Dateiprogramms. Bei einer Abweichung verwendest du die Datei nicht.
3. Sichere vorhandene Daten auf dem Medium, das du beschreiben möchtest.
4. Öffne dein Programm zum Schreiben von Systemabbildern. Wähle die heruntergeladene Datei als eigenes Abbild und anschließend das richtige Zielmedium.
5. Prüfe Modell und Größe des Ziels, bevor du den Schreibvorgang bestätigst. Das Schreiben überschreibt dieses Medium.
6. Lass den Vorgang einschließlich einer angebotenen Schreibprüfung vollständig fertig werden und wirf das Medium sauber aus.

**PC:** Verwende einen USB-Installationsstick, der groß genug für das Abbild ist. Die spätere externe Datenplatte bleibt während der Systeminstallation abgesteckt.

**Raspberry Pi:** Schreibe das eigene Pi-Abbild auf eine ausreichend große microSD-Karte. Dieses Medium wird anschließend zum Systemlaufwerk des Pi. Wenn du Raspberry Pi Imager verwendest, wähle das heruntergeladene eigene Abbild und überspringe dessen Betriebssystem-Anpassungen für Benutzerkonto oder Fernzugriff; dein Konto wird beim ersten Start am Gerät eingerichtet. Die externe Platte für deine Bibliothek ist ein zweites, getrenntes Laufwerk.

## 3. OfflineWerk starten

### Auf einem PC oder Laptop

1. Starte den Computer vom Installationsstick. Wähle ihn dazu gegebenenfalls im Startmenü deines Computers.
2. Folge dem Installationsprogramm. Prüfe insbesondere Sprache, Tastatur, Benutzerkonto und das gewählte Systemlaufwerk.
3. Die Installation kann ein vorhandenes Betriebssystem und dessen Dateien überschreiben. Bestätige nur ein Laufwerk, dessen Inhalt du vorher gesichert hast und das du als OfflineWerk-Systemlaufwerk verwenden willst.
4. Starte nach der Installation vom Systemlaufwerk neu und melde dich am Desktop an.
5. Verbinde erst jetzt deine externe Datenplatte.

### Auf einem Raspberry Pi

1. Setze die beschriebene microSD-Karte in den vorgesehenen Raspberry Pi ein.
2. Schließe Bildschirm, Tastatur, Maus, Netzwerk und Stromversorgung an.
3. Der lokale OfflineWerk-Erststartassistent fragt auf dem angeschlossenen Bildschirm nach einem neuen Benutzernamen und einem eigenen Kennwort. Es gibt kein allgemeines Standardkonto und kein Standardkennwort.
4. Melde dich anschließend an der grafischen Xfce-Anmeldung mit diesem Konto an. Der OfflineWerk-Einrichtungsassistent öffnet sich nach der Anmeldung automatisch.
5. Verbinde die getrennte externe Datenplatte und fahre mit dem nächsten Abschnitt fort. Ein Fernzugriff wird durch diese Einrichtung nicht automatisch aktiviert.

CoMaps, die Wissensanzeige und die üblichen Arbeitsprogramme gehören zum passenden OfflineWerk-Abbild. Eine eigene CoMaps-Installation über Terminalbefehle ist kein normaler Einrichtungsschritt. Zeigt ein Abbild eine fehlende oder unpassende CoMaps-Version, prüfe zuerst seine Freigabehinweise und die gewählte Geräteausgabe.

## 4. Deine Datenplatte vorbereiten

OfflineWerk verwendet eine **separate externe HDD oder SSD mit ext4**. Die Platte muss eingehängt und für deinen angemeldeten Benutzer beschreibbar sein. Eine bereits geeignete Datenplatte kannst du ohne neue Formatierung weiterverwenden.

1. Öffne **„OfflineWerk“** im Anwendungsmenü und wechsle zur **„Einrichtung“**.
2. Wähle bei Bedarf **„Laufwerksverwaltung öffnen“**.
3. Erkenne deine externe Platte anhand von Modell, Größe und gegebenenfalls Seriennummer. Verwechsle sie nicht mit dem Systemlaufwerk.
4. Ist die Platte bereits als ext4 eingerichtet, hänge sie ein. Eine verschlüsselte Platte musst du zuvor mit ihrem Kennwort entsperren.
5. Falls sie erst vorbereitet werden muss, prüfe zuerst eine unabhängige Sicherung. Öffne im Dashboard **Datenplatte → Physische Datenträger prüfen**, kontrolliere die gewählte Platte und gib ihre genaue Löschbestätigung ein. Folge [Datenträgereinrichtung und Wiederherstellung](STORAGE_LIFECYCLE.de.md). Das Formatieren löscht alle Partitionen auf dieser physischen Platte; es beginnt niemals ohne diese Bestätigung im Hintergrund.
6. Prüfe im Dateimanager, ob du auf der Platte einen Ordner anlegen und wieder entfernen kannst. Falls der Schreibzugriff fehlt, kläre die Zugriffsrechte, bevor du fortfährst.
7. Kehre zu OfflineWerk zurück und klicke **„Neu suchen“**.

Die zusätzliche Verschlüsselung ist optional. Bewahre ihr Kennwort und nötige Wiederherstellungsinformationen unabhängig vom Computer und von dieser Platte sicher auf. Ein ext4-Datenträger ist für die Nutzung unter Linux gedacht; er wird dadurch nicht automatisch unter Windows lesbar.

### Platte registrieren

Wähle im Assistenten die passende angebotene Datenplatte. Lies den angezeigten Namen und Pfad, setze die Bestätigung und klicke **„Datenträger registrieren“**.

OfflineWerk prüft den Datenträger und legt seine Ordner an. Die Registrierung formatiert die Platte nicht. Ein internes Systemlaufwerk wird nicht als Ersatz akzeptiert. Wird keine geeignete Platte angeboten, erklärt die Anzeige die erkannten Hindernisse.

Wenn die registrierte Platte später fehlt oder gesperrt ist, bleibt der Bestand als nicht verfügbar gekennzeichnet. Schließe dieselbe Platte an, entsperre sie gegebenenfalls und aktualisiere den Status.

## 5. Wissen herunterladen und öffnen

1. Öffne **„Wissen & Karten“**.
2. Wähle die gewünschten Wissensarchive aus. Lade beim ersten Durchlauf zunächst eine überschaubare Auswahl, deren Nutzen du beurteilen kannst.
3. Klicke **„Ausgewählte aktualisieren“** oder **„Jetzt laden“** an einer Quelle.
4. Warte auf den erfolgreichen Download und die Prüfung. Lass die Datenplatte angeschlossen und den Computer eingeschaltet.
5. Klicke **„Wissen öffnen“**. Die lokale Kiwix-Bibliothek öffnet sich in einem eigenen Browserfenster oder Tab.
6. Suche nach bekannten Begriffen und öffne einige Artikel einschließlich benötigter Bilder.

Ein Archiv ist nicht schon deshalb vorhanden, weil du es ausgewählt hast. Die Oberfläche zeigt den tatsächlichen Bestand und den letzten erfolgreichen Lauf. Eine neue Ausgabe ersetzt die bisherige geprüfte Fassung erst nach erfolgreicher Prüfung.

## 6. Die vollständigen Weltkarten vorbereiten

Im oberen Bereich von **„Wissen & Karten“** findest du die CoMaps-Weltkartenverwaltung.

1. Klicke **„1. Plan prüfen“**. OfflineWerk ermittelt die verfügbare Ausgabe, alle zugehörigen Dateien und den geplanten Gesamtumfang.
2. Prüfe die Größenangabe und den freien Platz deiner Datenplatte. Für ein Update wird zusätzlich zur bisherigen Ausgabe Platz für die neue Fassung benötigt.
3. Klicke **„2. Weltarchiv laden“** und lasse den Auftrag fertig laufen. Das kann bei einer vollständigen Weltkarte lange dauern.
4. Beobachte den aktiven Bestand und die vorbereiteten Dateien der nächsten Ausgabe getrennt. Auch ein vollständig gefüllter Fortschrittsbalken ist noch keine Freigabe.
5. Warte auf **„Weltarchiv bereit“** und öffne anschließend **„CoMaps öffnen“**. Alternativ steht der Menüeintrag **„OfflineWerk Navigation“** zur Verfügung.
6. Probiere die Orts- und Adresssuche, die für dich wichtigen Darstellungen und mehrere echte Routen ohne Netzwerk aus.

Das Weltarchiv umfasst alle angebotenen Regionen derselben Ausgabe. OfflineWerk reduziert den Umfang nicht stillschweigend auf eine einzelne Region. CoMaps wird mit den gespeicherten Karten und deinem Profil auf der Datenplatte gestartet; dabei wird der Netzwerkzugriff der App gesperrt.

Die Linux-App und gespeicherte Kartendaten ersetzen keine aktuellen Verkehrsinformationen. Kartenabdeckung und topografische Angaben können regional unterschiedlich sein. Ohne geeigneten GPS-/GNSS-Empfänger kannst du Karten ansehen und Routen planen, erhältst aber nicht automatisch eine laufende Standortanzeige.

### Zusätzliche Rasterkarten

Der Bereich **„Rasterkarten im Browser“** ergänzt CoMaps um passende eigene Raster-MBTiles. Er bietet weder Adresssuche noch Routenberechnung. Hinweise zu eigenen Downloadquellen und den Grenzen lokaler Importe findest du unter [Inhaltsquellen](../catalogs/README.de.md).

## 7. Cloud-Dateien lokal sichern

Öffne **Cloud2OfflineWerk** im Dashboard. Cloud-Quellen benötigen für neue Importe
Internet; ein erreichbares NAS im LAN funktioniert auch ohne öffentliches Internet.

1. Bereite unter **Datenplatte** die Anwendungsdaten vor und erstelle oder
   entsperre deinen verschlüsselten Zugangsdaten-Tresor.
2. Wähle in **Cloud2OfflineWerk** den Dienst, einen erkennbaren Anzeigenamen und
   eine dauerhafte Verbindungs-ID. Trage das gewählte rclone-Remote und den Ordner
   ein, beispielsweise `family:Documents`.
3. Lasse die Zeitplanung während der Prüfung ausgeschaltet. Wähle
   **rclone-Assistent öffnen** oder importiere ausdrücklich eine vorhandene
   ausgewählte rclone-Konfiguration. Eine neue OAuth-Anmeldung verwendet einen
   zweiten vertrauenswürdigen Rechner mit Browser und rclone; das Terminal fragt
   das zurückgegebene Token verdeckt ab.
4. Wähle **Importieren / Änderungen prüfen**, kontrolliere das tatsächliche
   Ergebnis und Ausnahmen und öffne repräsentative Dateien offline.
5. Aktiviere geplante Importe nach der Prüfung. Sie warten auf das manuelle
   Entsperren des Tresors und eine erreichbare Quelle; Aufgaben und Kontrollpunkte
   überstehen einen Neustart.

Die [Cloud- und NAS-Anleitung](CLOUD_CONNECTIONS.de.md) beschreibt Google
Drive/Docs, OneDrive, Synology, Autorisierung, Wiederholungen und Konfliktauflösung.
Unterstützte Google Docs/Sheets/Slides erhalten getrennte bearbeitbare und
PDF-Kopien. Nicht unterstützte Objekte bleiben Ausnahmen; ein Dateiimport belegt
keinen vollständigen Konto-Snapshot.

Übertragungen laufen von der Quelle zur Datenplatte. Lokale Änderungen werden
als Konflikte erhalten; entfernte Löschungen erzeugen lokale Vermerke, ohne das
Archiv zu löschen. Alte Kopien bleiben erhalten: Plane Platz für Verlauf und
neue Dateien ein.

Bestehende Cloud-Aufgaben unter **Sammlungen und Quellen einrichten** bleiben mit
ihrer bisherigen Konfiguration verfügbar. Sie werden nicht automatisch migriert
oder verschlüsselt. Importiere nur das gewählte Remote in den neuen Tresor,
prüfe die neue Verbindung und ihre Wiederherstellung und lege anschließend den
alten Zeitplan und die alte Konfiguration bewusst still.

## 8. Eigene Dateien verwenden

Unter **„Eigene Dateien“** kannst du Arbeitsdateien, Cloud-Kopien, Wissensarchive und Karten durchsuchen. Kleine Dateien lassen sich über den Browser herunterladen. Bei großen Dateien zeigt OfflineWerk den lokalen Pfad, damit der Browser keine zusätzliche große Kopie anlegt.

Nutze zum Hinzufügen und Bearbeiten den Menüeintrag **„OfflineWerk Dateien“** und deine gewohnten Programme. **„OfflineWerk Dokumente“** öffnet die vorgesehene Office-Anwendung. Speichere persönliche Arbeiten bewusst auf deiner Datenplatte.

Die vorgesehenen nativen OfflineWerk-Starter verwenden die Datenplatte für Profile und Arbeitsbereiche. Der Dashboard-Browser verwendet ein privates temporäres RAM-Profil, damit er die Datenplatte sicher aushängen kann. Kleine Browserdownloads verschwinden beim Schließen dieses Browsers; speichere bleibende Kopien mit den verwalteten Dateiwerkzeugen. Zusätzlich selbst installierte oder direkt über allgemeine Systemeinträge gestartete Programme können eigene Speicherorte verwenden. Prüfe beim Speichern den gewählten Ordner.

## 9. Aktualisieren und Platz im Blick behalten

Die voreingestellte Pflege prüft ausgewählte Wissensquellen wöchentlich und ein eingerichtetes Weltarchiv monatlich. Cloud2OfflineWerk prüft fällige Verbindungen etwa alle fünf Minuten anhand ihres eigenen Intervalls; nach Anmeldung oder manuellem Entsperren erfolgt bei entsprechender Auswahl ebenfalls eine Prüfung. Alte Cloud-Zeitpläne laufen weiterhin täglich. Ein ausgeschalteter Computer aktualisiert nichts. Erforderlich sind eine angemeldete Sitzung, die verfügbare Datenplatte und eine erreichbare Quelle; neue Cloud-Aufgaben benötigen zusätzlich den entsperrten Tresor.

Wenn ein Termin wegen einer fehlenden oder gesperrten Platte ausfällt, kannst du nach dem Verbinden manuell aktualisieren. Das spätere Einstecken allein startet nicht zwangsläufig sofort den zuvor ausgelassenen Auftrag.

Während eines laufenden großen Auftrags sind weitere Schreibaktionen gesperrt. Fehler bleiben sichtbar. Ein fehlgeschlagener Archivdownload ersetzt keine vorherige geprüfte Fassung.

**„Vorversion“** an einer Quelle und **„Vorversion aktivieren“** beim Weltarchiv stellen eine aufbewahrte Ausgabe wieder bereit. Die Prüfung eines großen Weltarchivs kann lange dauern. Frühere Fassungen belegen weiterhin Platz und werden nicht automatisch entfernt.

Die Inhaltsknöpfe betreffen deine Bibliothek. Für das Betriebssystem und Programme gelten die Systemaktualisierungen und Freigabehinweise deiner OfflineWerk-Ausgabe. Prüfe nach größeren Änderungen deine wichtigsten Offline-Funktionen erneut.

## 10. Deinen Bestand ohne Netzwerk prüfen

Führe diesen Test nach der Ersteinrichtung und nach wichtigen Änderungen aus:

1. Trenne WLAN, Netzwerkkabel und gegebenenfalls andere Internetverbindungen.
2. Starte den Computer vollständig neu.
3. Verbinde und entsperre die Datenplatte.
4. Öffne „OfflineWerk“ und führe **„Bereitschaft prüfen“** aus.
5. Öffne Wissensartikel, wichtige eigene Dokumente und einige Cloud-Kopien.
6. Starte CoMaps, suche relevante Orte und plane mindestens eine benötigte Route.
7. Prüfe bei Bedarf den tatsächlichen Empfang deines GPS-/GNSS-Geräts.
8. Probiere eine aufbewahrte Vorversion oder die Wiederherstellung einer wichtigen Datei aus einer unabhängigen Sicherung.

Die technische Prüfung und „Weltarchiv bereit“ bestätigen jeweils begrenzte Voraussetzungen. Entscheidend für deinen Alltag ist, ob deine eigenen Inhalte und Geräte ohne Netzwerk funktionieren.

## Häufige Probleme

| Anzeige oder Problem | Nächster Schritt |
|---|---|
| Datenplatte fehlt | Anschließen, gegebenenfalls entsperren und einhängen; anschließend den Status aktualisieren. |
| Platte kann nicht ausgewählt werden | Externen Anschluss, ext4-Format, Einhängung und Schreibzugriff prüfen. Die Systemplatte wird nicht als Datenplatte übernommen. |
| Weltarchiv ist noch nicht bereit | Fehlende Dateien, letzten Fehler und die angezeigte CoMaps-Kompatibilität prüfen. Ein abgeschlossener Plan ist noch kein Download. |
| „CoMaps öffnen“ bleibt gesperrt | Vollständigen Bestand und passende Geräteausgabe prüfen. Bei einer fehlenden App die Hinweise zur installierten OfflineWerk-Ausgabe beachten. |
| Download ist fehlgeschlagen | Internetverbindung, verfügbaren Speicher und Fehlertext prüfen; danach erneut starten. Die vorherige geprüfte Archivfassung bleibt aktiv. |
| Cloud-Anmeldung funktioniert nicht mehr | In Cloud2OfflineWerk den Tresor entsperren, bei Bedarf den rclone-Assistenten erneut öffnen und die blockierte Aufgabe fortsetzen. |
| Wissensbibliothek enthält keine Bücher | Mindestens ein ausgewähltes Archiv vollständig herunterladen und prüfen lassen; anschließend „Wissen öffnen“. |
| Speicher wird knapp | Keine weiteren großen Downloads starten. Vorhandene und ältere Fassungen sowie persönliche Sicherungen bewusst prüfen; nicht während eines Auftrags löschen. |

## Datenplatte abziehen oder auf einem Ersatzgerät verwenden

Beende laufende Aufträge und Programme, die die Datenplatte verwenden. Wirf die Platte anschließend über den Desktop sauber aus, bevor du sie abziehst.

Für einen Ersatzcomputer brauchst du ein passendes OfflineWerk-System mit den erforderlichen Programmen. Verbinde und entsperre dort die vorhandene Platte und registriere sie erneut. Eine Neuformatierung ist für die Übernahme des bestehenden Bestands nicht vorgesehen. Zugriffsrechte und unterstützte Datenformate müssen zur bisherigen Einrichtung passen.

Halte deshalb auch ein geeignetes Installationsmedium unabhängig vom Internet bereit. Eine einzige Datenplatte schützt nicht vor ihrem eigenen Defekt; bewahre unersetzliche Dateien zusätzlich auf einem zweiten Datenträger auf.
