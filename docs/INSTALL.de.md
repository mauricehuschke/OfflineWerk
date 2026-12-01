# OfflineWerk installieren und benutzen

[English](INSTALL.md) | Deutsch

OfflineWerk bewahrt Wissen, Karten, eigene Dateien und Anwendungseinträge auf einer getrennten externen Datenplatte auf. Betriebssystem und Programme laufen auf dem Systemlaufwerk. Diese Anleitung führt dich von der Auswahl eines Abbilds bis zur Prüfung deines eigenen Bestands ohne Netzwerkverbindung.

**Aktueller Stand:** Noch kein Installationsabbild ist durch Tests auf echter Hardware freigegeben. Die folgenden Installationsschritte beschreiben den vorgesehenen Ablauf für ein geeignetes, freigegebenes Abbild. Ein Quellarchiv oder einzelnes Anwendungspaket ist kein vollständiges Installationsmedium. Auch eine installierte Anwendung bedeutet noch nicht, dass ihre Offline-Inhalte vorhanden sind.

## 1. Das richtige Gerät und Abbild wählen

| Dein Gerät | Vorgesehenes Abbild | Worauf du achten musst |
|---|---|---|
| 64-Bit-PC oder Laptop mit Intel- oder AMD-Prozessor | OfflineWerk-PC-Abbild auf Debian 13 | Beachte die Geräteliste der konkreten Veröffentlichung. Ein ThinkPad X270 mit 8 GB RAM und 128-GB-SSD ist eine vorgesehene Ausgangskonfiguration, noch keine Hardwarefreigabe. |
| Raspberry Pi 4 Model B oder Raspberry Pi 5 mit mindestens 4 GB RAM | Eigenes OfflineWerk-Raspberry-Pi-Abbild auf Raspberry Pi OS 13, 64 Bit | Das PC-Abbild funktioniert hier nicht. Andere Pi-Modelle sind bisher nicht vorgesehen. |

Für einen PC sind **8 GB RAM** und eine **128-GB-System-SSD** ein sinnvoller Ausgangspunkt. Für einen Pi verwende mindestens **4 GB RAM** und eine **32-GB-microSD-Karte**; empfohlen sind **8 GB RAM** und **64 GB microSD**. Die Hardwareabnahme steht für beide Familien noch aus.

Eine **externe HDD oder SSD mit 2 TB** bietet Platz für einen größeren Bestand. Der Platzbedarf hängt von Archiven, persönlichen Dateien und aufbewahrten Ausgaben ab; Updates benötigen zusätzlichen Arbeitsbereich. Ein Pi braucht ein ausreichend versorgendes Netzteil und gegebenenfalls eine eigene Stromversorgung für die Datenplatte. Halte Bildschirm, Tastatur, Maus und Internet für die Ersteinrichtung bereit. Eine laufende Standortanzeige benötigt außerdem einen kompatiblen GPS-/GNSS-Empfänger.

## 2. Systemabbild prüfen und auf ein Startmedium schreiben

Sobald ein freigegebenes Abbild vorliegt:

1. Lade das ausdrücklich für dein Gerät bezeichnete Abbild und seine veröffentlichte SHA-256-Prüfsumme herunter. Vergleiche die Datei mit diesem vertrauenswürdigen veröffentlichten Wert über die Prüfsummenfunktion deines Dateiprogramms. Verwende keine Datei mit abweichender Prüfsumme.
2. Sichere das Zielmedium. Wähle im Abbild-Schreibprogramm das heruntergeladene eigene Abbild und das richtige Ziel. Prüfe Modell und Größe: Das Schreiben überschreibt dieses Medium.
3. Lass Schreiben und Prüfung fertig werden und wirf das Medium sauber aus.

**PC:** Verwende einen ausreichend großen USB-Installationsstick. Die externe Datenplatte bleibt während der Betriebssysteminstallation abgesteckt.

**Pi:** Schreibe das eigene Pi-Abbild auf die microSD-Karte, die zum Systemlaufwerk wird. Überspringe in Raspberry Pi Imager die Betriebssystem-Anpassungen für Benutzerkonten oder Fernzugriff; dein Konto legst du beim ersten Start lokal an. Die Bibliothek gehört auf eine zweite, getrennte Platte.

## 3. OfflineWerk starten

### Auf einem PC oder Laptop

1. Starte vom Installationsstick und folge dem Installationsprogramm. Prüfe Sprache, Tastatur, Konto und gewählte Systemplatte.
2. Bestätige die Installation nur auf der vorgesehenen Systemplatte, deren Inhalt du gesichert hast. Die Installation kann deren vorhandenes Betriebssystem und Dateien überschreiben.
3. Wähle eine Aufteilung **ohne Swap-Partition oder Swap-Datei auf einem Datenträger**. Die vorgesehene OfflineWerk-Speicherrichtlinie verwendet bei Bedarf komprimierten RAM und deaktiviert Ruhezustand und Speicherabbilder.
4. Starte vom Systemlaufwerk neu, melde dich am Desktop an und verbinde die externe Datenplatte.

### Auf einem Raspberry Pi

1. Setze die vorbereitete microSD-Karte ein und schließe Bildschirm, Tastatur, Maus, Netzwerk und Stromversorgung an.
2. Wähle im lokalen Erststartassistenten einen Benutzernamen und ein Kennwort. Es gibt kein allgemeines Standardkonto und kein Standardkennwort.
3. Melde dich an der grafischen Xfce-Anmeldung an. Das Dashboard öffnet sich nach der Anmeldung; verbinde die externe Datenplatte. Ein Fernzugriff wird dadurch nicht automatisch eingeschaltet.

### Das Dashboard öffnen

Öffne bei Bedarf **OfflineWerk** aus dem Anwendungsmenü. Wähle oben unter **Sprache** Englisch oder Deutsch. Beginne unter **Datenplatte** und öffne danach Anwendungen über die **Übersicht**. Die [Dashboard-Hilfe](DASHBOARD.de.md) erklärt die Statusanzeigen.

CoMaps, die lokale Wissensanzeige und die üblichen Arbeitsprogramme gehören zum passenden Abbild. Bei einer fehlenden Anwendung oder unpassenden CoMaps-Version prüfst du dessen Freigabehinweise und Geräteausgabe.

Der private Dashboard-Browser und der Tresor setzen die unterstützte Speicherrichtlinie voraus. Bei einer bestehenden Debian-Installation können persistenter Swap, Ruhezustand oder Speicherabbild-Einstellungen den Start verhindern. Lass die gemeldeten Einstellungen administrativ korrigieren und starte vor dem nächsten Versuch neu. OfflineWerk ändert nicht automatisch Partitionen oder schaltet bestehenden Swap ab. Diese Richtlinie schützt entschlüsselte Werte nicht vor einem Administrator, der das laufende System untersucht.

## 4. Deine Datenplatte vorbereiten

Verwende eine getrennte externe **ext4-USB-Platte**, die eingehängt und für deinen Desktop-Benutzer beschreibbar ist. Die Systemplatte ist kein Ersatz. Wähle den Ablauf für deine Situation.

### Eine bestehende Platte registrieren

1. Hänge die externe ext4-Platte im Desktop-Dateimanager ein. Entsperre sie vorher, falls du bereits Datenträgerverschlüsselung verwendest. Prüfe, ob du einen Testordner erstellen und wieder entfernen kannst.
2. Wähle unter **Datenplatte** den Knopf **Datenträger suchen**. Vergleiche Einhängepunkt, Dateisystem-UUID und Größe mit deiner Platte.
3. Wähle **Diese Platte verwenden**. Die Registrierung erhält vorhandene Dateien und formatiert die Platte nicht.
4. Wähle **Anwendungsdaten vorbereiten**. Das erstellt oder migriert ausdrücklich die Anwendungsordner und Datenbanken auf der registrierten Platte. Bestehende Sammlungen bleiben erhalten. Verbinde nach einer Unterbrechung dieselbe Platte und versuche es erneut; ein unbekanntes neueres Layout benötigt eine kompatible OfflineWerk-Version.

Ein vorhandener OfflineWerk-Bestand kann auf einem anderen kompatiblen Rechner registriert werden. Verhindert ein fremder Ordner namens `offlinewerk` die Übernahme, beachte vor Änderungen [Datenträgereinrichtung und Wiederherstellung](STORAGE_LIFECYCLE.de.md).

### Eine Platte vorbereiten, die formatiert werden muss

**Dabei werden alle Partitionen und Daten des ausgewählten physischen Datenträgers gelöscht.** Öffne zuerst deine unabhängige Sicherung, um sie zu prüfen.

1. Schließe Programme, die das Ziel verwenden, und hänge dessen Partitionen in der Desktop-Laufwerksverwaltung aus.
2. Wähle unter **Datenplatte** zuerst **Physische Datenträger prüfen** und bei der richtigen Platte **Vorbereitung ansehen**. Prüfe Modell, Seriennummer/WWN, Größe und Partitionen.
3. Tippe die angezeigte Bestätigung exakt ein und wähle **Diese Platte löschen und vorbereiten**. Bestätige die gesonderte Betriebssystemautorisierung. Der Plan läuft nach fünf Minuten ab. **Ohne Löschen abbrechen** verwirft die Vorschau; eine bereits gestartete Formatierung lässt sich damit nicht rückgängig machen.
4. Lass die Platte bis zum Ende der Prüfungen verbunden. Wähle **Vorbereitete/wiederhergestellte Platte verwenden** und anschließend **Anwendungsdaten vorbereiten**.

Die Vorbereitung erstellt GPT und eine ext4-Partition. Sie aktiviert keine vollständige Datenträgerverschlüsselung und löscht nicht jeden alten Sektor sicher. Kläre vor dem Fortfahren, warum eine Platte abgelehnt, belegt oder nicht eindeutig identifizierbar ist. Siehe die [vollständige Datenträgeranleitung](STORAGE_LIFECYCLE.de.md).

### Den Zugangstresor anlegen

Wähle unter **Datenplatte → Portabler Zugangstresor** den Knopf **Tresor anlegen** und eine eigene Passphrase mit mindestens 12 Zeichen. Bewahre eine Wiederherstellungskopie getrennt auf; eine vergessene Passphrase lässt sich nicht zurücksetzen. Wähle später **Entsperren**, bevor du Cloud-Importe einrichtest oder startest. Jede neue Sitzung muss manuell entsperrt werden; ungenutzte Sitzungen sperren sich wieder.

Der Tresor schützt Zugangsdaten der Anbieter. Er verschlüsselt keine Fotos, Dokumente, ganze Datenträger oder alten Cloud-Konfigurationsdateien. Bereits importierte eigene Dateien kannst du bei gesperrtem Tresor lesen.

### Vorhandene Dateien übernehmen

Trage unter **Vorhandene Dateien übernehmen** ein **Absolutes Quellverzeichnis** und eine **Neue Importkennung** ein und wähle **Importieren und prüfen**. Eine geprüfte Kopie erscheint unter `offlinewerk/library/imports/<import-id>/`; die Quelle bleibt erhalten. Verwende ein getrenntes Quellverzeichnis und eine neue Kennung und halte genügend Platz für die Kopie frei. Ein früherer Import wird dabei nicht stillschweigend zusammengeführt oder ersetzt.

## 5. Wissen herunterladen und öffnen

1. Öffne **Wissen**. Wähle für weitere Quellen **Sammlungen und Quellen einrichten**. Das öffnet die bisherige Sammlungsseite, derzeit auf Deutsch. Deren Bereich **Wissen & Karten** enthält **Eigene geprüfte Quelle hinzufügen**. Folge [Inhaltsquellen](../catalogs/README.de.md).
2. Wähle zurück unter **Wissen** für ein Archiv **Dieses Archiv aktualisieren** oder markiere **Bei Aktualisierungen berücksichtigen** und wähle **Aktive Wissenssammlungen aktualisieren**.
3. Lass die Platte verbunden und warte auf erfolgreichen Download und Prüfung.
4. Wähle **Lokales Kiwix öffnen**, suche bekannte Begriffe und öffne Artikel einschließlich benötigter Bilder.

Das Auswählen eines Archivs lädt es nicht herunter. Prüfe die tatsächlich installierte Ausgabe und die letzte erfolgreiche Aktualisierung. Bei fehlgeschlagenen Downloads bleibt die bisherige geprüfte Ausgabe verfügbar. **Sammlungen und Quellen einrichten** führt zu diesen Quellen- und Weltkartenfunktionen; die Ersteinrichtung der Platte erfolgt unter **Datenplatte**.

## 6. Die vollständigen Weltkarten vorbereiten

Öffne **Karten**. Wähle für den ausführlichen ersten Downloadplan **Sammlungen und Quellen einrichten** und anschließend **Wissen & Karten** auf der deutschen Sammlungsseite.

1. Wähle **1. Plan prüfen**. Kontrolliere die vorgesehene Ausgabe, alle Dateien und den Gesamtumfang. Halte zusätzlich zur bisherigen Ausgabe Platz für die neue frei.
2. Wähle **2. Weltarchiv laden** und lasse Download und Prüfung fertig werden. Ein abgeschlossener Plan oder Fortschrittsbalken allein bedeutet noch kein bereites Archiv.
3. Warte auf **Weltarchiv bereit**. Kehre zu **Karten** zurück und wähle **CoMaps-Navigation öffnen**; im Desktop-Menü gibt es außerdem **OfflineWerk Navigation**.
4. Prüfe Orts-/Adresssuche, benötigte Kartendarstellungen und mehrere echte Routen ohne Netzwerkverbindung.

Spätere Aktualisierungen kannst du unter **Karten** auch mit **Weltaktualisierung planen** und **Geplantes Archiv herunterladen** durchführen. Das Archiv enthält alle angebotenen Regionen derselben Ausgabe. CoMaps verwendet gespeicherte Karten und Profil auf deiner Datenplatte; sein Netzwerkzugriff ist gesperrt.

Abdeckung und topografische Details unterscheiden sich regional. Diese Karten liefern keine aktuellen Verkehrsinformationen. Ohne geeigneten GPS-/GNSS-Empfänger ergeben Kartenansicht und Routenplanung keine laufende Standortanzeige.

### Zusätzliche Rasterkarten

**Lokale Rasterkarten öffnen** zeigt kompatible Raster-MBTiles. Das ergänzt CoMaps und bietet keine Adresssuche oder Routenberechnung. Ergänze geprüfte Quellen über die Sammlungsverwaltung; siehe [Inhaltsquellen](../catalogs/README.de.md).

## 7. Cloud-Dateien und Fotoexporte lokal sichern

### Cloud2OfflineWerk

Cloud-Quellen benötigen für neue Importe eine Verbindung; ein erreichbares NAS im LAN funktioniert auch ohne öffentliches Internet.

1. Erstelle oder entsperre den Tresor unter **Datenplatte**.
2. Wähle unter **Cloud2OfflineWerk → Verbindung hinzufügen** Dienst, Anzeigename und dauerhafte Verbindungs-ID. Trage das gewählte rclone-Remote und den Ordner ein, beispielsweise `family:Documents`, und wähle **Verbindung speichern**. Lasse geplante Importe während der ersten Prüfung ausgeschaltet.
3. Wähle **rclone-Assistent öffnen** oder für das gewählte Remote **Vorhandene rclone-Konfiguration importieren**. Eine neue OAuth-Autorisierung verwendet einen zweiten vertrauenswürdigen Rechner mit Browser und rclone; folge dem Assistenten und gib das zurückgegebene Token an dessen verdeckter Abfrage ein.
4. Wähle **Importieren / Änderungen prüfen**. Prüfe Ergebnis, Ausnahmen und Konflikte und öffne repräsentative Dateien offline.
5. Wähle nach der Importprüfung **Zeitplan aktivieren**. Geplante Aufgaben benötigen die Datenplatte, eine erreichbare Quelle, eine angemeldete Sitzung und einen manuell entsperrten Tresor. **Fortsetzen / erneut versuchen** setzt unterbrochene Aufgaben fort.

Die [Cloud-Anleitung](CLOUD_CONNECTIONS.de.md) und [weiteren Cloud-/NAS-Dienste](NAS_PROVIDERS.de.md) erklären die anbieterspezifische Einrichtung. Unterstützte Google Docs/Sheets/Slides erhalten getrennte bearbeitbare und PDF-Kopien. Nicht unterstützte Objekte bleiben Ausnahmen; ein Dateiimport belegt keinen vollständigen Konto-Snapshot. Lokale Änderungen und frühere Kopien bleiben erhalten; entfernte Löschungen löschen das lokale Archiv nicht. Plane Platz für diesen Verlauf ein.

Alte Cloud-Zeitpläne und Klartextkonfigurationen werden nicht automatisch migriert oder verschlüsselt. Importiere das gewählte Remote in den Tresor, prüfe die neue Verbindung und Wiederherstellung und lege die alte Konfiguration und den alten Zeitplan anschließend bewusst still.

### Google-Photos-Exporte

Öffne **Fotoimporte** oder unter Cloud2OfflineWerk **Google-Photos-Exporte importieren**. Das importiert bereits heruntergeladene Google-Takeout-Archive; deine Google-Fotobibliothek wird dadurch nicht automatisch angefordert oder heruntergeladen.

Lade jeden Teil eines Exports herunter. Trage absolute Pfade, angegebene Gesamtzahl, eine dauerhafte Importkonto-Kennung mit Präfix `photos-` und eine neue Exportkennung ein. Wähle für einen vollständigen ersten Export **Vollständiger Ausgangsbestand** und anschließend **Gewählte Teile ansehen**. Setze die Umfangsbestätigung erst nach Prüfung der ausgewählten Alben und aller angegebenen Teile und wähle dann **Importieren und prüfen**. Ein späterer **Folgeexport** benötigt außerdem die vorherige Exportkennung und denselben Umfang.

Fehlende Teile, ungeklärte Metadaten oder nicht unterstützte Dateien bleiben als unvollständig sichtbar. Identische Originale werden dedupliziert und lokale Änderungen erhalten. Die Prüfung umfasst den angegebenen Export, nicht den aktuellen Inhalt deines gesamten Google-Kontos. [Fotoimporte](PHOTO_IMPORT.de.md) erklärt alle Felder und Wiederholungsregeln.

## 8. Dateien, Medien und interaktive Anleitungen verwenden

### Dateien und Medien

Durchsuche unter **Dateien** die Bibliothek, nutze Vorschauen, **Dokument öffnen** oder **Enthaltenden Ordner öffnen**. Die nativen Menüeinträge heißen derzeit auch auf Englisch **OfflineWerk Dateien** und **OfflineWerk Dokumente**. Speichere Dokumente unter `offlinewerk/library/documents/` und Musik, Bilder sowie Videos unter `library/music/`, `library/pictures/` und `library/videos/` innerhalb desselben Verzeichnisses `offlinewerk/`.

Wähle unter **Medien** den Knopf **Dateien erfassen** und setze eine unvollständige Erfassung fort. Durchsuche den entstandenen Index, markiere Dateien und wähle **Ausgewählte Dateien speichern** für eine Wiedergabeliste oder ein Album. **In VLC öffnen** startet den installierten Player, wenn der Browser ein Format nicht abspielen kann. Fotos und Cloud-Importe erscheinen über ihre öffentlichen Dateiordner. Siehe [Dateien](FILES.de.md) und [Medien](MEDIA.de.md).

Der Dashboard-Browser verwendet temporären RAM-Speicher. Kleine Browserdownloads verschwinden beim Schließen; speichere bleibende Kopien mit den verwalteten Dateiwerkzeugen. Andere Programme können andere Speicherorte wählen; kontrolliere deshalb immer das Ziel. Bearbeite verwaltete Archiv-/Kartenausgaben oder Anwendungsdatenbanken nicht von Hand.

### Interaktive Übungsanleitungen

Öffne **Vorsorge**, **Draußen** oder **Reparatur und Energie** und wähle **Mitgelieferte Übungsanleitungen installieren**. Das installiert die gelieferten zweisprachigen Anleitungen ohne Internet auf der Datenplatte. Öffne eine Lektion, arbeite Schritte und Checklisten durch und wähle **Übung speichern** für Notizen und Fortschritt.

**Optionale 3D-Abbildung zeigen** öffnet, wo vorhanden, die lokale schematische Ansicht. Texte, Checklisten und Notizen bleiben ohne 3D-Unterstützung nutzbar. Die Anleitungen behandeln Haushaltsplanung für Ausfälle, Zelt-/Tarpübungen, Knoten, erlaubte Übungen mit Feuer im Freien und Gerätesicherheit; ihre Grenzen sowie Quellen-/Prüfdaten gehören zu jeder Lektion.

**Erste Hilfe** trennt **Lernen** und **Notfallinformationen**. Es wird kein freigegebenes medizinisches Paket mitgeliefert. Ein Körperschema ist keine Behandlungsanleitung; medizinische Ausgaben bleiben bis zu bestandenen unabhängigen Freigaben gesperrt. Siehe [interaktive Anleitungen](INSTRUCTIONS.de.md).

## 9. Aktualisieren und Platz im Blick behalten

Die Wissens- und Kartenfunktionen aktualisieren ihre ausgewählten Sammlungen. Die voreingestellten Zeitpläne prüfen Wissen wöchentlich und ein eingerichtetes Weltarchiv monatlich. Cloud2OfflineWerk prüft fällige Verbindungen nach deinen Intervallen. Ein ausgeschalteter Rechner, eine nicht verfügbare Platte, ein gesperrter Tresor oder eine unerreichbare Quelle verhindern die jeweilige Aufgabe. Prüfe Fehler und wiederhole den Vorgang, sobald die Voraussetzungen stimmen.

**Updates** verwaltet getrennte Versionen für Anwendungen, Konnektoren und Inhalte. Verwende für eine freigegebene Veröffentlichung **Auf Datenplatte herunterladen** oder trage das absolute Verzeichnis eines vollständigen, per USB mitgebrachten Pakets ein. Wähle **Ohne Installation prüfen** vor **Geprüftes Paket anwenden**. Softwareinstallation verlangt Administratorautorisierung; folge einer Aufforderung zum Neustart der Sitzung.

Diese Entwicklungsversion liefert keinen Projekt-Freigabeschlüssel und verspricht keine bereits veröffentlichten signierten Pakete. `trust_unconfigured` bedeutet, dass zuerst ein Administrator einen unabhängig geprüften Herausgeberschlüssel hinterlegen muss. Das Betriebssystemabbild bleibt eine eigene Veröffentlichung. Siehe [Anwendungs- und Inhaltsupdates](COMPONENT_UPDATES.de.md).

Halte Platz für aktive Inhalte, neue Ausgaben, aufbewahrte Versionen und unabhängige Sicherungen frei. Fehlgeschlagene Downloads aktivieren keine unvollständigen Ausgaben. **Vorheriges Archiv verwenden** unter **Karten** kann eine aufbewahrte Weltausgabe wieder aktivieren; alte Ausgaben belegen weiter Platz. Lösche während einer Aufgabe keine Sammlungsdateien.

## 10. Deinen Bestand ohne Netzwerk prüfen

Nach Ersteinrichtung und wichtigen Änderungen:

1. Trenne WLAN, Netzwerkkabel und weitere Netzwerkverbindungen und starte den Rechner neu.
2. Verbinde die registrierte Datenplatte und hänge sie ein. Öffne **OfflineWerk**, prüfe **Übersicht** und einzelne Anwendungen. Der Zugangstresor wird für neue authentifizierte Importe benötigt, nicht zum Lesen vorhandener Dateien.
3. Öffne Wissensartikel, wichtige Dokumente, Cloud-Kopien und importierte Fotos. Spiele Musik/Video ab, einschließlich einer Datei in VLC.
4. Öffne eine Übungsanleitung, speichere eine Notiz und öffne sie erneut. Probiere benötigte optionale 3D-Abbildungen aus.
5. Starte CoMaps, suche relevante Orte und plane eine benötigte Route. Prüfe den tatsächlichen GPS-/GNSS-Empfänger, falls du einen verwendest.
6. Prüfe eine getrennte Wiederherstellungskopie einer wichtigen Datei aus deiner unabhängigen Sicherung.

Ein lokaler Bereitschaftsstatus belegt nur seine konkreten Prüfungen. Entscheidend ist, ob Inhalte und Geräte bei diesem echten Offline-Test funktionieren. Halte das Systemdatum für Update- und Freigabeablaufprüfungen korrekt.

## Häufige Probleme

| Anzeige oder Problem | Nächster Schritt |
|---|---|
| Platte fehlt oder kann nicht ausgewählt werden | Richtige externe Platte, ext4, Einhängung und Schreibzugriff prüfen, dann **Datenträger suchen**. Formatiere niemals eine vorhandene Bibliothek, um eine fehlende Einhängung zu beheben. |
| Anwendung fordert Vorbereitung | Unter **Datenplatte** auf der registrierten Platte **Anwendungsdaten vorbereiten** wählen. |
| Tresor/privater Browser durch Speicherrichtlinie gesperrt | Gemeldete Swap-, Ruhezustands- oder Speicherabbild-Einstellungen administrativ korrigieren lassen und neu starten; die Prüfung nicht umgehen. |
| Wissensbibliothek ist leer | Ein Archiv herunterladen und prüfen lassen, dann **Lokales Kiwix öffnen**. |
| Weltarchiv oder CoMaps nicht verfügbar | Fehlende Dateien, Kompatibilität und gewählte Geräteausgabe prüfen. Ein abgeschlossener Plan ist kein abgeschlossener Download. |
| Cloud-Aufgabe oder Fotoimport unvollständig | Ausnahmen lesen. Cloud-Zugang entsperren/erneuern, fehlende Exportteile bereitstellen oder dokumentiertes Wiederholungsverfahren verwenden. |
| Mediensuche findet Dateien nicht | **Dateien erfassen** und unvollständige Erfassung fortsetzen; gewählten Ordner und Filter prüfen. |
| Speicher wird knapp | Keine neuen großen Downloads starten und aufbewahrte Versionen sowie Sicherungen nach Ende laufender Aufgaben prüfen. |

## Datenplatte abziehen oder auf einem Ersatzgerät verwenden

Beende Aufgaben und native Programme mit Zugriff auf die Platte, einschließlich VLC und ungespeicherter Dokumente. Wähle unter **Datenplatte** den Knopf **Sperren und sicher aushängen** und warte vor dem Abziehen auf Erfolg. Eine belegte Platte wird abgelehnt; kläre die gemeldete Nutzung, statt das Entfernen zu erzwingen.

Nutze für Sicherungen **Unabhängige Sicherung und Wiederherstellung** mit einem neuen Verzeichnis auf einer **zweiten physischen ext4-USB-Platte**. Wähle **Sicherung erstellen**, danach **Sicherung prüfen**. **Getrennt wiederherstellen** erzeugt einen getrennten geretteten Bestand, ohne neuere Änderungen zu überschreiben. Die vollständige Wiederherstellung auf eine leere Ersatzplatte hat eine zusätzliche Bestätigung; folge [Datenträgereinrichtung und Wiederherstellung](STORAGE_LIFECYCLE.de.md).

Ein Ersatzcomputer benötigt ein kompatibles OfflineWerk-System und passende Programme. Registriere dort die vorhandene Datenplatte ohne Formatierung; erhalte ihre Bibliotheksidentität und verwende die ursprüngliche Tresorpassphrase. Halte Installationsmedium und unersetzliche Dateien auf einem unabhängigen zweiten Gerät bereit. Eine Datenplatte schützt nicht vor ihrem eigenen Defekt.
