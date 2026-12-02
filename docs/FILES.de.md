# Dateien finden, ansehen und ordnen

[English](FILES.md) | Deutsch

Öffne **Dateien** im OfflineWerk-Dashboard, nachdem du deine registrierte
Datenplatte angeschlossen und deren Anwendungsdaten vorbereitet hast. Dateien
bleiben gewöhnliche Dateien auf dieser Platte und sind damit auch mit nativen
Anwendungen oder an einem anderen kompatiblen OfflineWerk-Host nutzbar.

## Ablageorte

Alle folgenden Pfade beginnen im Verzeichnis `offlinewerk/` der Datenplatte.

| Ordner | Vorgesehene Nutzung |
|---|---|
| `library/documents/` | Persönliche Dokumente und Handbücher |
| `library/music/` | Musik und weitere Audiodateien |
| `library/pictures/` | Fotos und Bilder |
| `library/videos/` | Videos |
| `library/recordings/` | Eigene Aufnahmen |
| `work/` | Bestehende persönliche Arbeitsdateien |
| `knowledge/` | Verwaltete Wissensarchive |
| `maps/` | Verwaltete Kartensammlungen |
| `cloud/` | Bestehende Cloud-Importdateien und aufbewahrte Versionen |
| `apps/cloud/instances/<id>/files/` | Öffentliche Dateien eines einzelnen Konnektors |

Konfiguration, Datenbankzustand, Zugangsdaten und Wiederherstellungsmaterial
werden nicht als Bibliotheksdateien angeboten. Auch die Kontodatenbank neben dem
Ordner `files/` eines Konnektors bleibt intern. Bearbeite verwaltete Karten- oder
Archivgenerationen nicht mit dem Dateimanager; verwende die jeweilige
Sammlungsverwaltung.

## Durchsuchen und finden

Wähle einen Bibliotheksordner und danach **Ordner öffnen** oder **Übergeordneter
Ordner**. Ordnerseiten enthalten höchstens 100 angezeigte Einträge.
**Aktualisieren** liest den Ordner erneut, ohne seine Inhalte zu kopieren.
Versteckte Dateien und symbolische Links werden nicht angezeigt; verwaltete
Dateizugriffe lehnen auch harte Links ab.

**Erfasste Dateinamen in diesem Ordner finden** durchsucht den Medienindex über
dessen öffentliche Schnittstelle. Taucht eine neue Datei nicht auf, wähle
**Diesen Ordner erfassen** und setze eine verbleibende Erfassung unter **Medien**
fort. Die Erfassung hat ausdrückliche Grenzen: Ein unvollständiger Scan kann
Dateien aus der Suche auslassen, obwohl der native Dateimanager sie sieht.

## Öffnen und exportieren

**Öffnen** zeigt, soweit unterstützt, eine begrenzte Textvorschau, eine Bildvorschau
oder Audio-/Videosteuerung. Textvorschauen enden nach 128 KiB und zeigen Text
wörtlich; HTML in einem Dokument wird nicht ausgeführt. Andere Dateitypen bieten
die passende native Anwendung oder den enthaltenden Ordner an.

**Dokument öffnen** startet das installierte LibreOffice für unterstützte
Dokumentformate. **Enthaltenden Ordner öffnen** startet den nativen Dateimanager
mit Profil auf der HDD. Schließe native Leser vor dem sicheren Entfernen der
Platte; ungespeicherte Dokumente müssen in der jeweiligen Anwendung gespeichert
oder bewusst verworfen werden.

Kleine Browserdownloads verwenden **Temporäre Kopie herunterladen (bis 32 MiB)**.
Speichere die Kopie ausdrücklich auf dem gewünschten Datenträger, wenn du sie
behalten möchtest. Öffne für größere Exporte den enthaltenden Ordner und kopiere
mit dem nativen Dateimanager auf das gewünschte Ziel. Die Bibliothek puffert kein
vollständiges großes Video im Arbeitsspeicher für einen Browserdownload.

## Umbenennen und Sammlungsverweise

Wähle **Umbenennen**, gib einen einzelnen Dateinamen ein und beachte den Hinweis
zu bestehenden Mediensammlungen. Die Umbenennung bleibt im selben Ordner und
lehnt das Ersetzen eines bestehenden Ziels ab. Eine umbenannte Datei erhält
einen neuen pfadbezogenen Verweis. Vorhandene Wiedergabelisten/Alben behalten den
alten Verweis, statt unbemerkt eine andere Datei auszuwählen. Bearbeite die
betroffene Sammlung unter **Medien** und wähle den neuen Eintrag.

Ändert sich eine Datei während des Lesens oder verschwindet die Platte, stoppt
der Zugriff. Ein veralteter Indexeintrag muss aktualisiert werden, bevor die
geänderte Datei gestreamt wird. Fehlende Dateien werden nicht durch leere Inhalte
ersetzt; private Anwendungspfade lassen sich nicht über Datei- oder
Medienendpunkte öffnen.

Siehe [Medien](MEDIA.de.md) für Wiedergabelisten, Alben, Untertitel und
Wiedergabepositionen sowie [Installation](INSTALL.de.md) für die erste
Datenträgereinrichtung.
