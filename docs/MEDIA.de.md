# Deine Musik, Bilder und Videos offline

[English](MEDIA.md) | Deutsch

Öffne **Medien** im OfflineWerk-Dashboard, um deine lokale Sammlung zu durchsuchen,
kompatible Audio-/Videodateien abzuspielen, Bildvorschauen anzusehen sowie
Wiedergabelisten, Alben und Wiedergabepositionen zu speichern. Originaldateien,
Sammlungseinträge und erzeugte Vorschauen bleiben auf der registrierten Datenplatte.

## Dateien hinzufügen

1. Schließe deine OfflineWerk-Datenplatte an und führe unter **Datenplatte** bei
   Bedarf **Anwendungsdaten vorbereiten** aus.
2. Kopiere Dateien nach `offlinewerk/library/music/`, `pictures/` oder `videos/`
   auf dieser Platte. Die letzten beiden Namen teilen sich das Elternverzeichnis
   `offlinewerk/library/`. [Dateien](FILES.de.md) erklärt weitere öffentliche
   Sammlungsordner.
3. Öffne **Medien**, wähle einen Ordner und **Dateien erfassen**. Die Erfassung
   speichert Dateimetadaten; sie verdoppelt keine Aufnahmen und lädt keine Cover.
4. Läuft die Erfassung noch, wähle **Erfassung fortsetzen**. Jede Anfrage bearbeitet
   einen begrenzten Abschnitt; der Fortschritt bleibt beim Schließen der Seite
   oder Neustart des Managers erhalten. **Erfassung abbrechen** erhält Dateien
   und bestehende Indexeinträge.

Eine unvollständige Erfassung ist keine vollständige Bibliotheksprüfung. Sehr
große Ordner, unlesbare Dateien und nicht unterstützte Verknüpfungen werden nicht
unbemerkt als geprüft gemeldet. Anzeigen und Erfassung sind auf 50.000 Einträge
je Ordner begrenzt; verwende bei Überschreiten kleinere Ordner oder den nativen
Dateimanager. Versteckte Dateien, symbolische Links und hart verlinkte Dateien
werden von der verwalteten Erfassung ausgeschlossen. Erfasse den Ordner erneut,
wenn du Dateien außerhalb von OfflineWerk verändert hast.

## Anhören und ansehen

Wähle bei einem Eintrag **Öffnen**. Audio-/Videosteuerungen bieten Wiedergabe,
Springen, Lautstärke und Geschwindigkeit. Wiedergabepositionen werden ungefähr
alle 15 Sekunden und beim Pausieren auf der Datenplatte gespeichert. Erneutes
Öffnen setzt in der Nähe dieser Position fort. Beim Ersetzen einer Datei wird
die angebotene Position zurückgesetzt, statt eine alte Zeit auf andere Inhalte
anzuwenden.

Der Browser liest Medien in begrenzten Abschnitten und kann einen bestimmten
Bytebereich anfordern; er lädt nicht zunächst das vollständige Video in den
Arbeitsspeicher. Die Codec-Unterstützung hängt weiterhin vom installierten Browser
ab. Lässt sich eine Datei nicht abspielen, wähle **In VLC öffnen**. VLC ist eine
separate native Anwendung mit Profil und Cache auf der HDD. Der verwaltete
Starter deaktiviert die Metadatensuche im Netz und akzeptiert nur die ausgewählte
lokale Mediendatei. Schließe VLC vor dem sicheren Entfernen der Platte.

Untertitel können als UTF-8-SRT oder WebVTT neben dem Video liegen, beispielsweise
`film.srt` oder `film.en.vtt` neben `film.mp4`. Erfasse den Ordner, öffne das Video
und wähle die Untertiteldatei. Text und Zeitangaben bleiben erhalten; eingebettete
Auszeichnung, Stile und Positionierung werden entfernt. Eine Untertiteldatei ist
auf 1 MiB begrenzt.

## Bild- und Videovorschauen

**Vorschau erstellen** erzeugt ein kleines lokales Vorschaubild. Beim Öffnen eines
Bildes wird seine Vorschau ebenfalls bei Bedarf erzeugt. Ein Online-Coverdienst
ist nicht erforderlich. Bildvorschauen akzeptieren JPEG, PNG, GIF und WebP bis
32 Megapixel und 64 MiB Eingabegröße. Videovorschauen verwenden einen zeitlich und
im Speicher begrenzten lokalen Decoder; nicht unterstützte oder beschädigte
Inhalte können scheitern, ohne die Originaldatei zu verändern.

Ist eine Vorschau nicht verfügbar, verwende **Enthaltenden Ordner öffnen**, um
das Original mit einer nativen Anwendung zu öffnen oder zu kopieren. Die
Vorschaugrenzen sind keine Löschregeln.

## Wiedergabelisten und Alben

Wähle Einträge aus, gib einen Sammlungsnamen ein, wähle **Wiedergabeliste** oder
**Album** und anschließend **Ausgewählte Dateien speichern**. Wiedergabelisten
akzeptieren Audio/Video, Alben Bilder/Video. Sammlungen enthalten Verweise auf
Dateien, keine weitere Kopie. Jede Sammlung akzeptiert bis zu 500 Einträge unter
Beachtung der Größenbegrenzung eines Datensatzes.

Mit **Auswahl bearbeiten** änderst du eine bestehende Sammlung. Ihre aktuelle
Auswahl wird separat aufgelistet, damit auch fehlende oder umbenannte Einträge
entfernt werden können. **Sammlung entfernen** entfernt nur den Sammlungseintrag.
Die Originaldateien bleiben auf der Platte. Hat eine andere Ansicht die Sammlung
bereits verändert, lade sie vor dem Speichern neu, damit neuere Änderungen
erhalten bleiben.

**Sammlung öffnen** bietet Zurück-/Weiter-Steuerungen. Eine Wiedergabeliste wechselt
am Wiedergabeende zum nächsten Eintrag. Umbenennen oder Verschieben einer Datei
ändert ihren Verweis; bearbeite betroffene Sammlungen und wähle den neuen Eintrag.
Die Anbindung derselben Platte an einen anderen unterstützten OfflineWerk-Host
erhält Verweise, weil das Einhängeverzeichnis nicht Teil der gespeicherten Kennung
ist.

## Downloads und Verfügbarkeit

**Temporäre Kopie herunterladen (bis 32 MiB)** ist für kleine Browserdownloads
gedacht. Behandle diese Kopie als vorübergehend, bis du sie ausdrücklich auf
dem gewünschten Datenträger sicherst. Bei großen Dateien wähle **Enthaltenden
Ordner öffnen** und kopiere mit dem nativen Dateimanager. Die Wiedergabe selbst
ist nicht auf 32 MiB begrenzt.

Fehlt die Datenplatte, wurde sie ersetzt oder ist sie voll/nicht verfügbar,
blockiert OfflineWerk die betroffene Aktion. Es legt keine persönliche
Ersatzbibliothek auf der Systemplatte an. Laufende native Leser können die Platte
belegen; schließe sie vor dem Entfernen. Ein Index erfasst beobachtete Dateien,
keine zeitgleiche Momentaufnahme der gesamten Platte und keinen Beweis, dass
jeder Codec oder jedes Ausgabegerät funktioniert.

## Wissen und Karten

**Wissen** zeigt eingerichtete Archive und installierte Versionen. **Lokales Kiwix
öffnen** öffnet bewusst den separaten lokalen Leser; keine entfernte Webseite
wird eingebettet. Quellenauswahl und Archivaktualisierungen bleiben in der
Sammlungsverwaltung verfügbar.

**Karten** zeigt den lokalen Weltarchivzustand und bietet den nativen
CoMaps-Navigationsstarter, Weltaktualisierungen sowie die lokale Rasterkartenansicht.
Siehe [Weltkarten](WORLD_MAPS.de.md) für Einzelheiten zu
Abdeckung und Aktualisierung.

Diese Entwicklungsversion hat Quellcode-, Dateisystem-, HTTP- und Decoderprüfungen.
Native VLC-/Browser-Codecs, Audioausgabe und kalte Offline-Nutzung müssen weiterhin
auf dem tatsächlichen Ziel-Laptop oder Pi abgenommen werden; ein erfolgreicher
Index belegt sie nicht.
