# Inhalte für deine OfflineWerk-Bibliothek

[English](README.md) | Deutsch

In **„Wissen & Karten“** wählst du aus, was auf deiner Datenplatte verfügbar sein soll. Eine neu eingerichtete Bibliothek enthält noch keine heruntergeladenen Wissens- oder Kartenarchive. Erst nach einem erfolgreichen Download und der Prüfung erscheint ein Inhalt als **„Offline verfügbar“**.

Für die Einrichtung deiner Datenplatte und die ersten Downloads gibt es die [Installations- und Bedienungsanleitung](../docs/INSTALL.de.md).

## Wissensarchive auswählen

Die vorbereitete Auswahl umfasst deutschsprachige Wikipedia-Archive, darunter eine umfangreiche Ausgabe, eine Ausgabe ohne Bilder und eine kleinere Computer-Auswahl. Anfangs ist keine dieser Quellen zum Download ausgewählt. Du entscheidest, welche du brauchst und wie viel Speicher du dafür verwenden möchtest.

1. Öffne **„Wissen & Karten“** und wähle die gewünschten Quellen aus.
2. Starte **„Ausgewählte aktualisieren“** oder **„Jetzt laden“** an einer Quelle.
3. Lass die Datenplatte angeschlossen und warte auf den abgeschlossenen, erfolgreichen Lauf.
4. Öffne **„Wissen öffnen“** und suche nach einigen Artikeln, die dir wichtig sind.

Die vorbereiteten Kiwix-Quellen können neue veröffentlichte Ausgaben finden. Ein fehlgeschlagener oder unvollständiger Download ersetzt keine bisher geprüfte Fassung. Eine als vorhanden angezeigte Datei solltest du dennoch einmal im Leser öffnen: Die Downloadprüfung bewertet nicht die fachliche Richtigkeit ihres Inhalts.

## Weltkarten mit CoMaps

Das Weltarchiv ist ein eigener Bereich oberhalb der einzelnen Quellen. Es umfasst alle angebotenen Regionen der gewählten CoMaps-Ausgabe einschließlich ihrer Weltbasis. Du musst dafür keine einzelnen Länder auswählen.

**„Plan prüfen“** zeigt die Ausgabe, die Anzahl der Dateien und den geplanten Gesamtumfang. **„Weltarchiv laden“** übernimmt anschließend diesen Bestand. Der Download kann lange dauern und braucht genügend Platz für die neue Fassung neben einer gegebenenfalls bereits vorhandenen Ausgabe.

Der aktive Bestand und bereits vorbereitete Dateien der nächsten Ausgabe werden getrennt angezeigt. **„Weltarchiv bereit“** erscheint erst, wenn der vollständige Bestand und die passende CoMaps-Version bestätigt sind. Erst dann ist **„CoMaps öffnen“** freigegeben. Die passende CoMaps-App gehört zum OfflineWerk-Abbild; für die gewöhnliche Ersteinrichtung musst du sie nicht selbst über die Kommandozeile installieren.

Prüfe vor einer Reise die gewünschten Regionen, Ortsnamen und Routen ohne Netzwerk. Gespeicherte Daten enthalten keine aktuellen Verkehrsmeldungen. Die Abdeckung und die verfügbaren topografischen Informationen können regional unterschiedlich sein.

## Eigene Downloadquellen ergänzen

Über **„Eigene geprüfte Quelle hinzufügen“** kannst du einen direkten Download ergänzen. Du benötigst:

- eine eindeutige Kennung und einen Anzeigenamen;
- den richtigen Inhaltstyp: Wissensarchiv, Rasterkarte oder Datei;
- eine HTTPS-Downloadadresse eines unterstützten Anbieters;
- den zu dieser konkreten Datei gehörenden **SHA-256-Prüfwert** aus einer vertrauenswürdigen Quelle;
- ein angemessenes Limit für die Dateigröße.

SHA-256 ist ein langer Prüfwert, mit dem OfflineWerk erkennt, ob die erhaltene Datei dem erwarteten Inhalt entspricht. Ersetze einen fehlenden Prüfwert nicht durch eine Vermutung. Wenn der Anbieter nicht zugelassen ist oder das Format nicht passt, zeigt die Oberfläche den Grund an.

Eigene direkte Quellen folgen nicht automatisch jeder neuen Ausgabe. Für eine neue Fassung verwendest du **„Quelle bearbeiten“** und aktualisierst Downloadadresse und Prüfwert gemeinsam. Die bisherige Fassung bleibt aktiv, bis der neue Download erfolgreich geprüft wurde.

## Zusätzliche Rasterkarten und lokale Importe

Neben CoMaps kannst du passende **Raster-MBTiles** im Browser anzeigen. Diese Karten enthalten bereits fertige Bildkacheln. Sie sind eine Ergänzung für besondere Regionen oder Darstellungen; der Rasterbetrachter bietet keine Adresssuche und berechnet keine Routen.

Vektor-MBTiles, PMTiles und Garmin-Karten können nicht einfach als Rasterkarte geöffnet werden. Prüfe beim Anbieter das Format und die enthaltenen Zoomstufen. Ein Regionalarchiv ist keine zusätzliche vollständige Weltkarte.

Bereits auf der Datenplatte übernommene und geprüfte Archive erscheinen als **„Lokaler Import“**. Sie erhalten keine automatischen Online-Updates. Eine neue Ausgabe muss erneut geprüft importiert werden. Ein grafischer Dateiimport-Assistent gehört noch nicht zu dieser Vorabversion; die Downloadquellen und das CoMaps-Weltarchiv lassen sich über die Oberfläche verwalten.

## Vorversionen und Speicherplatz

Bei verwalteten Wissens- und Kartenarchiven bleibt eine vorherige geprüfte Ausgabe erhalten. Mit **„Vorversion“** an einer Quelle beziehungsweise **„Vorversion aktivieren“** beim Weltarchiv kannst du zu ihr zurückkehren. Beim Weltarchiv kann die erneute Prüfung lange dauern.

Frühere Ausgaben belegen weiterhin Speicher und werden nicht automatisch bereinigt. Wenn der Platz knapp wird, starte zunächst keine weiteren großen Downloads. Lösche verwaltete Dateien nicht während eines laufenden Auftrags. Bewahre außerdem eine unabhängige Sicherung wichtiger persönlicher Dateien auf.

## Deine Cloud-Dateien

Cloud-Abzüge richtest du im eigenen Bereich **„Cloud-Abzüge“** ein. **„Cloudzugang einrichten“** öffnet einen textgeführten Anmeldeassistenten. Danach legst du fest, welche Ordner vom Anbieter auf die Datenplatte kopiert werden.

Cloud-Löschungen werden nicht automatisch auf die lokale Kopie übertragen; überschriebene lokale Fassungen werden aufbewahrt. Ein unterbrochener Lauf kann bereits einzelne Dateien aktualisiert haben. Die Anzeige des letzten erfolgreichen Laufs und das tatsächliche Öffnen deiner wichtigen Dokumente helfen dir, den Stand zu beurteilen.

Ein Dateiabzug bildet nicht automatisch alle Funktionen eines Cloud-Dienstes ab. Besondere Dokumentformate, Notizen und Fotosammlungen müssen gegebenenfalls zusätzlich exportiert werden.

## Quellenangaben beachten

Die Lizenzen und Quellenhinweise der Anbieter gelten auch für offline gespeicherte Inhalte. Beachte sie insbesondere, wenn du eine Datenplatte weitergibst oder Inhalte erneut veröffentlichst. Verwende dafür vorgesehene Downloadarchive; lade keine öffentlichen Online-Kachelserver massenhaft herunter.
