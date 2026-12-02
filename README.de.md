# OfflineWerk OS

[English](README.md) | Deutsch

**Dein Wissen, deine Karten und deine persönlichen Dateien — gemeinsam auf deinem eigenen Offline-Computer.**

OfflineWerk bringt deine Sammlungen in ein lokales Dashboard. Solange eine Verbindung besteht, bereitest du sie vor. Danach kannst du ohne öffentliches Internet lesen, hören, schauen und arbeiten. Die Programme liegen auf dem Systemlaufwerk; Dokumente, heruntergeladene Sammlungen, App-Einträge und Medien bleiben auf einer getrennten externen HDD oder SSD.

> **Vorabversion 0.2.1:** Es gibt derzeit noch kein auf echter Hardware freigegebenes Installationsabbild zum Herunterladen. Die folgenden Screenshots zeigen die tatsächlich laufende Vorabversion mit erzeugten Beispieldaten; ihre Sammlungen und Gerätezustände gehören zu dieser Demonstration.

![OfflineWerk-Übersicht auf Deutsch mit Datenplattenstatus, Suche nach gespeicherten Einträgen und Anwendungskarten](docs/images/apps/dashboard.de.png)

**Ein gemeinsamer Einstieg:** Prüfe deine Datenplatte, sieh die aktuelle Aufgabe, öffne eine App und wechsle zwischen Deutsch und Englisch. Die Suche findet deine gespeicherten App-Einträge; Wissensarchive haben ihre eigene Suche in Kiwix. Siehe [Dashboard verwenden](docs/DASHBOARD.de.md).

## Wofür du OfflineWerk nutzen kannst

| Wenn du es brauchst | Was du vorbereitest | Welche Apps du verwendest |
| --- | --- | --- |
| Dein Internetanschluss zu Hause fällt aus | Handbücher, Haushaltsnotizen, heruntergeladene Lesestoffe und eine lokale Mediensammlung | Dateien, Wissen, Vorsorge und Medien |
| Du bist außerhalb zuverlässiger Netzabdeckung unterwegs | Heruntergeladene Karten, Tournotizen und Anleitungen für deine eigene Ausrüstung | Karten, Draußen, Dateien und 3D-Beispiele |
| Du möchtest deine Unterlagen unabhängig vom Cloudzugang öffnen | Ausgewählte Cloud-Ordner, unterstützte Dokumentexporte und bereitgestellte Fotoarchive | Cloud2OfflineWerk, Fotoimporte und Dateien |
| Du richtest einen Offline-Computer für deinen Haushalt ein | Einen gemeinsamen Bestand, einen Haushaltsplan für Ausfälle, Kontaktnotizen und eine zweite Sicherung | Übersicht, Vorsorge und Datenplatte |

Was offline verfügbar ist, hängt von den tatsächlich geladenen Beständen ab. Große Weltkarten- und Wissensarchive lädst du separat. Eine ausgewählte Quelle ist noch kein abgeschlossener Download.

## Entdecke die Apps

Jede Sprache besitzt echte Aufnahmen ihrer eigenen Oberfläche mit synthetischen Dateien, Übungsnotizen und Fotoarchiven. Die Wissens-, Karten- und Medienseiten zeigen ihre lokalen Funktionen; Kiwix, CoMaps und VLC öffnen sich separat. Die Aufnahmen zeigen Sammlungsverwaltung und Startschaltflächen einschließlich sichtbarer fehlender Inhalte oder Einrichtung.

### Dateien und Medien

| **Dateien** | **Medien** |
| --- | --- |
| ![Dateien-App mit dem lokalen Beispielbestand](docs/images/apps/files.de.png) | ![Medien-App mit erzeugten lokalen Medien und Wiedergabesteuerung](docs/images/apps/media.de.png) |
| Gehe Bibliotheksordner durch, finde indizierte Dateinamen und öffne Vorschauen unterstützter Texte, Bilder und Medien. Öffne Office-Dokumente mit der installierten Anwendung oder arbeite im Dateimanager weiter. | Durchsuche Musik, Bilder und Videos. Lege Wiedergabelisten oder Alben an, spiele unterstützte Dateien ab, springe zu einer anderen Stelle und setze später dort fort. Für die native Wiedergabe steht bei vorhandener Installation VLC bereit. |
| **Ausprobieren:** Lege das Handbuch deines Radios und eine Haushaltscheckliste auf der Datenplatte ab. Finde und öffne sie anschließend bei getrennter Netzwerkverbindung. | **Ausprobieren:** Stelle eine Wiedergabeliste für eine lange Fahrt zusammen oder halte Familienvideos ohne Streaming-Abonnement bereit. |
| [Dateien finden und öffnen](docs/FILES.de.md) | [Mediensammlung aufbauen und nutzen](docs/MEDIA.de.md) |

Deine Originale bleiben auf der Datenplatte. Wiedergabelisten und Alben verweisen auf diese Dateien und erzeugen keine weitere Kopie. Die Browserwiedergabe hängt von Dateiformat und Codec ab. Eine Dateinamensuche ist keine Volltextsuche über sämtliche Dokumente.

### Wissen und Karten

| **Wissen** | **Karten** |
| --- | --- |
| ![Wissen-App mit lokalen Archivfunktionen und dem tatsächlichen Zustand noch nicht installierter Archive](docs/images/apps/knowledge.de.png) | ![Karten-App mit Weltarchivfunktionen und dem tatsächlichen lokalen Verfügbarkeitszustand](docs/images/apps/maps.de.png) |
| Wähle Wissensarchive wie eine Wikipedia-Ausgabe, prüfe ihren lokalen Zustand und öffne heruntergeladene ZIM-Archive in Kiwix. Behalte eigene Notizen zu deinem Lesestoff. | Plane und lade das vollständige Weltarchiv des gewählten CoMaps-Manifests. Öffne CoMaps für Offline-Ortssuche, Routenplanung und vorhandene topografische Informationen; halte deine eigenen Tournotizen fest. |
| **Ausprobieren:** Lade vor einer Reise eine passende Enzyklopädie-Ausgabe herunter und schlage später einen Artikel ohne Verbindung in Kiwix nach. | **Ausprobieren:** Bereite deinen Kartenbestand zu Hause vor und plane anschließend in CoMaps ohne öffentliches Internet die Route zu deinem nächsten Halt. |
| [Wissensquellen auswählen](catalogs/README.de.md) | [Weltarchiv vorbereiten](docs/WORLD_MAPS.de.md) · [CoMaps verwenden](docs/COMAPS.de.md) |

Die Aufnahmen zeigen die Sammlungsverwaltung, keine bereits heruntergeladene Wikipedia oder laufende Navigation. Der enthaltene Browserbetrachter öffnet außerdem passende Rasterkarten, berechnet aber keine Routen. Für eine laufende Standortanzeige brauchst du einen geeigneten funktionierenden GPS-/GNSS-Empfänger. Gespeicherte Karten bestätigen weder aktuellen Verkehr und Sperrungen noch jeden Weg oder jede Adresse.

### Cloud2OfflineWerk und Fotoimporte

| **Cloud2OfflineWerk** | **Fotoimporte** |
| --- | --- |
| ![Cloud2OfflineWerk mit Anbietereinrichtung und einer Beispielverbindung](docs/images/apps/cloud.de.png) | ![Fotoimporte mit einem bereitgestellten synthetischen Fotoexportarchiv](docs/images/apps/imports.de.png) |
| Richte ausgewählte Ordner aus Google Drive/Docs, Microsoft OneDrive, Synology oder anderen unterstützten Diensten ein. Führe einen Erstimport aus, plane Folgeimporte und prüfe Aufgaben, Abdeckungsausnahmen und Konflikte mit lokalen Änderungen. | Stelle Google-Takeout-Archivteile bereit, prüfe den angegebenen Exportumfang und importiere Fotos mit ihren zugehörigen JSON-Metadaten. Behalte Folgeexporte und erkenne fehlende Teile oder ungeklärte Abdeckung. |
| **Ausprobieren:** Halte lokale Kopien ausgewählter Dokumente aus Drive oder einem NAS bereit, damit du sie bei einem Internetausfall öffnen kannst. | **Ausprobieren:** Fordere selbst einen Fotoexport an, lade sämtliche Teile herunter und importiere ihn in deinen Offline-Bestand. |
| [Cloud-Konten verbinden](docs/CLOUD_CONNECTIONS.de.md) · [Weitere Cloud- und NAS-Dienste](docs/NAS_PROVIDERS.de.md) | [Google-Photos-Exporte importieren](docs/PHOTO_IMPORT.de.md) |

Unterstützt werden auch Nextcloud, WebDAV, Dropbox, S3-kompatibler Speicher, SMB und SFTP. Cloud-Importe kopieren **vom Anbieter nach OfflineWerk**; lokale Bearbeitungen werden nicht hochgeladen. Unterstützte Google-Dokumente erhalten bearbeitbare und PDF-Kopien. Zugangsdaten liegen im verschlüsselten Tresor, den du vor zugangsdatenabhängigen Aufgaben manuell entsperrst. Ein erreichbares NAS im LAN kann ohne öffentliches Internet funktionieren.

Eine neue OAuth-Anmeldung verwendet einen zweiten vertrauenswürdigen Rechner mit Browser und rclone. Fotoimporte nutzen die von dir bereitgestellten Archive: OfflineWerk fordert keine Takeout-Exporte an und bietet keinen Google-Photos-Liveabgleich. Die Beispielverbindung ist kein autorisiertes persönliches Konto.

### Vorsorge und Draußen

| **Vorsorge** | **Draußen** |
| --- | --- |
| ![Vorsorge-App mit interaktiver Haushaltsanleitung und beispielhaftem Übungsfortschritt](docs/images/apps/preparedness.de.png) | ![Draußen-App mit einer interaktiven Ausrüstungsanleitung](docs/images/apps/outdoors.de.png) |
| Bearbeite einen Haushaltsplan für Ausfälle, Kontaktkarten und Treffpunkte oder eine Übung zur Vorratsrotation. Nutze Materiallisten, Schritt-Checklisten, Kontrollfragen und persönliche Notizen. | Übe die Auswahl eines erlaubten Lagerplatzes, den Aufbau von Zelt oder niedrigem Tarp, einen einfachen Knoten am Tisch und die Schritte für ein kleines Lagerfeuer, wo es ausdrücklich erlaubt ist. Ausgewählte Lektionen bieten optionale 3D-Abbildungen. |
| **Ausprobieren:** Vereinbare, wo sich dein Haushalt bei einer Störung trifft, und halte eure eigenen Absprachen beim Durchgehen der Anleitung fest. | **Ausprobieren:** Gehe vor einer Tour deine eigene Zeltausrüstung durch, markiere geübte Schritte und notiere, was du noch einpacken musst. |
| [Anleitungen lesen und üben](docs/INSTRUCTIONS.de.md) | [Outdoor-Lektionen und Abbildungen nutzen](docs/INSTRUCTIONS.de.md) |

Wähle in Vorsorge, Draußen oder Reparatur und Energie **Mitgelieferte Übungsanleitungen installieren**. Damit werden die **drei enthaltenen Pakete mit zehn zweisprachigen Lektionen und 44 Schritten** ohne Download auf deiner Datenplatte eingerichtet. Du kannst innerhalb der aktuellen App suchen, Fragen beantworten, Fortschritt speichern und Notizen aus früheren Ausgaben erneut öffnen.

Die enthaltenen Lektionen sind eigene Entwürfe; eine unabhängige Fachprüfung steht aus. Eine gespeicherte Checkliste hält deine Übung fest. Sie bestätigt keine sichere Konstruktion und erlaubt kein Feuer. Die Anleitung zur Vorratsrotation hilft dir, deine eigenen Kontrollen und Notizen zu organisieren.

### Reparatur und Energie sowie Erste Hilfe

| **Reparatur und Energie** | **Erste Hilfe** |
| --- | --- |
| ![App Reparatur und Energie mit einer praktischen Geräte- oder Energielektion](docs/images/apps/repair.de.png) | ![Erste-Hilfe-App mit dem tatsächlichen Freigabestatus ihrer Inhalte](docs/images/apps/firstaid.de.png) |
| Lies Anleitungen zu Licht und Wärme, zur äußeren Geräteprüfung und zur Abschätzung eines Energiebudgets für kleine Geräte. Halte Gerätenotizen und Verweise auf die unter Dateien abgelegten Handbücher fest. | Öffne getrennte Lern- und Notfallinformationsansichten, sieh den allgemeinen Notrufhinweis und prüfe den Freigabestatus medizinischer Inhalte. Zum Lernen steht eine schematische Körperorientierung zur Verfügung. |
| **Ausprobieren:** Gehe die Checkliste für Taschenlampen oder kleine Akkugeräte durch und notiere eigene Messwerte und Serviceunterlagen. | **Aktueller Umfang:** Erkunde die Oberfläche und die Bezeichnungen der Körperbereiche. Ein unabhängig freigegebenes medizinisches Paket oder Behandlungsabläufe sind nicht enthalten. |
| [Geräte- und Energieübungen](docs/INSTRUCTIONS.de.md) | [Erste-Hilfe-Inhalte und ihre aktuellen Grenzen](docs/INSTRUCTIONS.de.md) |

Reparatur und Energie erklärt die Berechnungen und Prüfungen als Lernübungen; du hältst deine eigenen Ergebnisse fest. Die Erste-Hilfe-Oberfläche und das Körperschema ersetzen weder eine qualifizierte Erste-Hilfe-Ausbildung noch eine freigegebene medizinische Anleitung.

### Lokale 3D-Abbildungen

![OfflineWerk-3D-Beispiele mit einem tatsächlich lokal gerenderten Körperschema und zugehöriger Steuerung](docs/images/apps/three.de.png)

Drehe, vergrößere und fokussiere ausgewählte Teile der **Körper-, Unterkunfts- und Knotenschemata** oder betrachte ein unterstütztes lokales 360°-Foto. Three.js und die erforderlichen Ressourcen sind lokal enthalten. Vollständiger Text und 2D-Alternativen bleiben verfügbar, wenn du 3D ausschaltest oder dein Grafiksystem es nicht bereitstellen kann.

**Ausprobieren:** Fokussiere die Abdeckung oder Stützen einer Unterkunftsabbildung, während du den zugehörigen Übungsschritt liest. Die Modelle erklären ausgewählte Teile. Sie beurteilen kein echtes Material, keine Tragfähigkeit und keine Erkrankung. Siehe [3D-Steuerung und zugängliche Alternativen](docs/3D_GUIDES.de.md).

### Deine Datenplatte und Updates

| **Datenplatte** | **Updates** |
| --- | --- |
| ![Datenplattenansicht mit dem Beispielarbeitsbereich und Einrichtungsfunktionen](docs/images/apps/storage.de.png) | ![Updateansicht mit Kanaleinstellungen und dem tatsächlichen Zustand des Herausgebervertrauens](docs/images/apps/updates.de.png) |
| Ordne eine passende Platte zu, bereite die gemeinsame Ordnerstruktur und die App-Datenbanken vor, verwalte den Zugangsdaten-Tresor und öffne Sicherungs- oder Wiederherstellungsaktionen. Vorhandene Platten lassen sich ohne Formatieren übernehmen. | Prüfe kompatible App- und Inhaltsupdates, lade sie herunter und installiere sie über die Oberfläche. Debian-Wartung und die Installation festgelegter CoMaps-/Runtime-Versionen besitzen eigene Schaltflächen im selben Bereich. |
| **Ausprobieren:** Sammle die benötigten Dateien auf der externen Platte und erstelle dann eine zusätzliche Sicherung auf einem zweiten Gerät. Falls Formatieren erforderlich ist, bleibt es eine eigene Aktion mit gerätegebundener Bestätigung. | **Ausprobieren:** Erlaube automatische Updateprüfungen bei bestehender Verbindung, installiere anschließend ein kompatibles App-Update und nutze deinen bisherigen Bestand weiter. |
| [Datenplatte vorbereiten, sichern und wiederherstellen](docs/STORAGE_LIFECYCLE.de.md) | [Installiertes System aktuell halten](docs/MAINTENANCE.de.md) |

Kompatible App- und Inhaltsupdates erhalten deine persönlichen Daten und **benötigen keine Neuinstallation des Betriebssystems**. Automatische Prüfung, optionale Downloads und die Aktivierung freigegebener Inhalte sind von der Installation ausführbaren Codes getrennt. Diese verlangt deine Aktion und Administrator-Authentifizierung. Der Image-Herausgeber muss den signierten Updatekanal zunächst einrichten; ein nicht eingerichteter Kanal bleibt sichtbar uneingerichtet.

## Dein erster Offline-Bestand

Sobald ein passendes, freigegebenes Installationsabbild verfügbar ist:

1. **Die richtige Ausgabe installieren.** Prüfe Geräteliste und Prüfsumme der Veröffentlichung. Der PC verwendet eine ISO, ein unterstützter Raspberry Pi sein eigenes Datenträgerabbild. Sichere das gewählte Systemmedium vor dem Überschreiben.
2. **Datenplatte verbinden.** Verwende eine separate, beschreibbare ext4-HDD oder -SSD. Entsperre verschlüsselte Platten zuerst, registriere sie anschließend im Assistenten und bereite die Anwendungsdaten vor.
3. **Einen nützlichen Anfangsbestand wählen.** Ergänze wichtige Dokumente, ein Wissensarchiv, deine benötigten Karten und einige Medien. Installiere die mitgelieferten Übungsanleitungen und richte nur die tatsächlich gewünschten Cloud-Ordner ein.
4. **Den Abschluss abwarten.** Prüfe den tatsächlichen Archiv- und Importzustand, freien Speicher und noch ungeklärte Ausnahmen.
5. **Offline ausprobieren.** Trenne die Netzwerkverbindung, starte neu und öffne einen Artikel, ein Handbuch und eine Mediendatei. Probiere eine Route in CoMaps und prüfe deine eigenen Notizen.

Die [Anleitung zu Installation und erster Nutzung](docs/INSTALL.de.md) führt durch den Ablauf. Ein Repository-ZIP oder ein Download mit der Bezeichnung „Source code“ ist kein Installationsmedium. Der [aktuelle Prüfstand](docs/VALIDATION.de.md) hält fest, welche Teile tatsächlich geprüft wurden.

## Geeignete Geräte und Speicher

| Gerät | Vorgesehenes System | Ausgangspunkt |
| --- | --- | --- |
| 64-Bit-PC oder Laptop mit Intel-/AMD-Prozessor | PC-ISO auf Debian-13-Basis | 8 GB RAM und 128 GB Systemlaufwerk |
| Raspberry Pi 4 Model B oder Raspberry Pi 5 | Eigenes 64-Bit-Datenträgerabbild auf Raspberry-Pi-OS-13-Basis | Mindestens 4 GB RAM und 32 GB microSD; empfohlen 8 GB RAM und 64 GB microSD |

Beide benötigen eine getrennte Datenplatte. **2 TB sind ein Beispiel für einen größeren Bestand, keine Zusage, dass jedes gewünschte Archiv darauf passt.** Plane Platz für neue und aufbewahrte frühere Ausgaben, Importe, Medien und Sicherungen ein. Der Weltkartenplan zeigt vor dem Download die aktuelle Dateizahl und Größe. Frühere verwaltete Archivfassungen werden nicht automatisch entfernt.

Das sind vorgesehene Konfigurationen, keine Hardwarefreigaben. Andere Pi-Modelle, beliebige ARM-Geräte und Apple-Silicon-Macs sind nicht abgedeckt. Ein Pi benötigt außerdem ein passendes Netzteil sowie Bildschirm, Tastatur und Maus.

## Halte deinen Offline-Bestand nutzbar

- **Prüfe, was wirklich lokal liegt.** Eine eingerichtete Quelle oder ein verbundenes Konto belegt keinen vollständigen Download. Öffne wichtige Dateien bei getrennter Netzwerkverbindung.
- **Plane, wann Updates laufen können.** Der Rechner muss eingeschaltet, eine Desktopsitzung angemeldet und die registrierte Datenplatte verfügbar sein. Cloud-Aufgaben benötigen zusätzlich den manuell entsperrten Tresor und eine erreichbare Quelle.
- **Bewahre eine zweite Sicherung auf.** Eine einzelne externe Platte ist keine weitere Kopie unersetzlicher Dateien. Schließe Anwendungen und wirf die Platte vor dem Abziehen sauber aus.

## Lizenz und Quellen

OfflineWerk selbst steht unter der [MIT-Lizenz](LICENSE). Mitgelieferte Programme, Karten, Wissensarchive und andere Inhalte behalten ihre eigenen Lizenzen und Quellenangaben. Diese Hinweise gelten auch bei einer Weitergabe des Systems oder seiner Inhalte.
