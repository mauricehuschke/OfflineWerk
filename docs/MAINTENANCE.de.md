# Eine installierte OfflineWerk-Umgebung aktuell halten

[English](MAINTENANCE.md) | Deutsch

Öffne **Updates** im OfflineWerk-Dashboard. Kompatible Anwendungs-, Engine- und
Inhaltsupdates benötigen keine Neuinstallation des Betriebssystems. Deine
persönlichen Einträge bleiben auf der registrierten Datenplatte. Neue
Installationsabbilder werden gesondert für neue Rechner gebaut.

## Anwendungen und Inhalte von GitHub

Der Image-Herausgeber gibt beim Abbildbau eine unabhängig geprüfte öffentliche
Signierrichtlinie mit. Eine leere Richtlinie wird als nicht eingerichtet
angezeigt; ein Download von GitHub allein macht eine Datei nicht zu einem
freigegebenen Update. Der private Signierschlüssel gehört ausschließlich zum
Herausgeber. Bei normalen Updates muss der öffentliche Schlüssel nicht auf jedem
Rechner erneut eingetragen werden.

Verbinde die registrierte Datenplatte und öffne Updates:

1. Wähle den stabilen Kanal oder den Vorschaukanal. Neue Konfigurationen prüfen
   nach der Desktopanmeldung alle 24 Stunden den stabilen Kanal, solange die
   Datenplatte verbunden ist.
2. Wähle **Nach Updates suchen** für eine sofortige Prüfung. Die Ansicht zeigt
   neuere kompatible Komponenten und die Gründe für gesperrte Komponenten.
3. Verwende **Updates herunterladen** oder erlaube den automatischen Download
   in den Updateeinstellungen.
4. Wähle **Verfügbare Updates installieren**. Softwareänderungen verlangen
   Administrator-Authentifizierung. Freigegebene Inhalte können bei Auswahl
   dieses Modus auch automatisch aktiviert werden.
5. Verwende bei entsprechender Aufforderung **Oberfläche neu starten**. Dadurch
   startet die neue Programmversion; das System wird nicht neu installiert und
   deine Anwendungsdatenbanken bleiben erhalten.

Der Updater prüft Herausgebersignaturen, Artefakthashes und -längen, Architektur,
Abhängigkeiten, unterstützte Datenformate und Katalogsequenz. Der kumulative
Kanal enthält erforderliche frühere Updates für Rechner, die Veröffentlichungen
übersprungen haben. Inkompatible Versionen oder Rückstufungen werden nicht
stillschweigend installiert. Bei Netzausfall bleiben vorhandene Offline-Inhalte
nutzbar; die Zeitsteuerung versucht es später erneut. Download und Installation
sind getrennte sichtbare Schritte.

Während ausführbare Dateien ersetzt werden, pausieren andere App-Aktionen und
der Zugangsdaten-Tresor wird gesperrt. Lass den Rechner mit Strom versorgt und
die Datenplatte angeschlossen. Der privilegierte Paketvorgang läuft getrennt vom
Dashboardprozess. Prüfe nach einer Unterbrechung den angezeigten
Wiederherstellungszustand, bevor du erneut installierst. Signaturen schützen die
Herkunft; sie belegen weder Fehlerfreiheit noch die fachliche Freigabe von
Anleitungsinhalten.

Die [Komponentenupdates](COMPONENT_UPDATES.de.md) beschreiben USB-Updates,
Wiederherstellung und Grenzen der Datenschemakompatibilität. Eine zukünftige
inkompatible Hauptversion benötigt eine ausdrücklich unterstützte Migration;
unbekannte Migrationen weist der Updater zurück.

## Debian-Programme und CoMaps

Dieselbe Updateansicht enthält **System und native Anwendungen**. Dieser Bereich
umfasst Programme aus Debian, darunter VLC, Kiwix, Browser und rclone, sowie die
gesondert installierte CoMaps-Anwendung mit ihren Flatpak-Runtimes.

Wähle **System und CoMaps prüfen** und authentifiziere dich als Administrator.
Die Prüfung aktualisiert signierte Debian-Paketindizes und erstellt einen Plan,
der nach einer Stunde abläuft. Prüfe die aufgeführten Paketversionen und wähle
anschließend die passende Installationsschaltfläche. Jeder Plan wird einmal
verwendet; prüfe vor einem weiteren nativen Vorgang erneut.

Die Debian-Wartung bleibt innerhalb der konfigurierten Debian-13-Version und
ihrer Sicherheits-/Updatezweige. Sie entfernt keine Pakete, wechselt nicht die
Debian-Hauptversion und ersetzt OfflineWerk-Pakete nicht über den Debian-Kanal.
Nach der Installation werden die tatsächlich installierten Versionen geprüft.
CoMaps verwendet die genauen signierten App-/Runtime-Commits aus einer
installierten Kartenkomponente; es folgt keiner beliebigen neuesten
Flatpak-Version. Prüfe nach Installation einer neuen OfflineWerk-Kartenkomponente
die nativen Anwendungen, um deren neue festgelegte Runtime einzuspielen.

Native Vorgänge laufen in einem administratorverwalteten Systemdienst, damit das
Schließen der Desktopsitzung keine Paketinstallation beendet. Die Ansicht zeigt
Fehler und einen vom Betriebssystem angeforderten Rechnerneustart an. Sichere
deine Arbeit und starte den Rechner bei Bedarf über den Desktop neu. Es gibt
keinen automatischen Rechnerneustart. Eine unvollständige dpkg-Transaktion
verlangt Administrator-Wiederherstellung vor einem weiteren nativen Update; ein
erfolgreicher Prozess-Exit allein gilt nicht als Beleg, dass alle geplanten
Versionen installiert wurden.

## Was über welchen Weg aktualisiert wird

| Bestandteil | Updateweg | Persönliche Daten |
| --- | --- | --- |
| OfflineWerk-Kern, Dashboard, Apps und Engines | Signierter kumulativer GitHub-Komponentenkanal | Bestehender HDD-Zustand bleibt erhalten; unterstützte Migrationen verwenden Sicherungen |
| Versionierte Anleitungs-/Inhaltspakete | Signierte Inhaltsartefakte mit eigenen Versionen | Notizen und Fortschritt bleiben ihren Ausgaben zugeordnet |
| Große Karten- und Wissensarchive | Sammlungsverwaltung und geprüfte Quellkataloge | Download auf die Datenplatte |
| Cloud- und NAS-Dateien | Eingerichtete Anbieterjobs nach manuellem Entsperren des Tresors | Lokale Änderungen, Verlauf und Abdeckungsausnahmen bleiben sichtbar |
| Debian-Programme und Basispakete | Signierte Debian-13-Wartung | Keine Formatierung oder Ersetzung der Datenplatte |
| CoMaps und Flatpak-Runtimes | Genaues mitgeliefertes Kartenprofil über die native Wartung | Kartensammlungen bleiben auf der Datenplatte |

## Ein installiertes System prüfen

Die [Anleitung zur Installationsabnahme](maintainers/ACCEPTANCE.de.md) enthält
einen nur lesenden Bericht und einen gesonderten wegwerfbaren Paketupdatetest.
Sie unterscheidet fehlgeschlagene, nicht verfügbare und nicht ausgeführte
Prüfungen. Das PC-Installationsabbild ist eine ISO; das Raspberry-Pi-Abbild ist
eine `.img.xz`-Datei. Hardware, echte Kontoimporte und unabhängige klinische/
Quellenfreigaben lassen sich nicht aus Pakettests ableiten.

Wähle unter Updates **Diese Installation prüfen → Installationsbericht erstellen**,
um die lokalen Beobachtungen auszuführen und den JSON-Bericht herunterzuladen.
Kein Bericht wird hochgeladen; prüfe Hardware- und Versionsangaben vor einer
Weitergabe.

Die zugehörige [Herausgeberanleitung](maintainers/PUBLISHING.de.md) erklärt die
einmalige Signiereinrichtung und den durch Prüfungen abgesicherten
Veröffentlichungsablauf. Das Repository liefert keinen produktiven privaten
Schlüssel mit und behauptet keinen bereits betriebsbereiten öffentlichen
Updatekanal, bevor der Herausgeber ihn eingerichtet hat.
