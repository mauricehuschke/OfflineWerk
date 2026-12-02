# Dein OfflineWerk-Dashboard

[English](DASHBOARD.md) | Deutsch

Öffne **OfflineWerk** aus dem Anwendungsmenü. Das Dashboard läuft lokal;
zum Öffnen brauchst du keine Internetverbindung. Über **Sprache** oben
wechselst du zwischen Englisch und Deutsch.

## Erste Verwendung

1. Schließe deine externe Datenplatte an und öffne **Datenplatte**.
2. Wähle **Datenträger suchen**, prüfe Einhängepunkt und Dateisystem-UUID und dann
   **Diese Platte verwenden** für deine vorhandene beschreibbare ext4-USB-Platte.
3. Wähle **Anwendungsdaten vorbereiten**. Das erstellt Anwendungsdatenbanken
   und Ordnerstruktur auf dieser Platte, mit einem Wiederherstellungsnachweis
   der bisherigen Struktur. Bestehende Karten, Wissensarchive, Cloud-Kopien und
   Arbeitsdateien bleiben an ihrem Ort.
4. Kehre zur **Übersicht** zurück und öffne eine Anwendung.

Das Lesen des Status startet diese Vorbereitung niemals automatisch. Ein neueres
unbekanntes Layout oder eine andere Platte blockiert den Datenzugriff. Nach einer
Unterbrechung wiederholst du die Vorbereitung mit derselben Platte; der erfasste
Versuch wird fortgesetzt. Wenn sich bestehende JSON-Konfigurationen inzwischen
geändert haben, bewahre den alten Wiederherstellungsstand auf und starte die
Migration ausdrücklich über die dokumentierte Wartungs-API neu.

## Plattenvorbereitung, Tresor und Wiederherstellung

**Datenplatte** bietet außerdem **Physische Datenträger prüfen**, eine
gerätegebundene Löschvorschau, geprüfte Verzeichnisimporte, den portablen
Zugangstresor, unabhängige Sicherung/Wiederherstellung und sicheres Aushängen.
Vorschau und Abbruch formatieren keine Platte. Lies vor Löschen oder
Wiederherstellen [Datenträgereinrichtung und Wiederherstellung](STORAGE_LIFECYCLE.de.md).
Eine neue Sicherung benötigt eine zweite physische ext4-USB-Platte.

Das Browserprofil des Dashboards und kleine Browserdownloads sind temporäre
RAM-Dateien. Sie verschwinden beim Schließen dieses Browsers. Speichere bleibende
Dateien mit den verwalteten Dateiwerkzeugen auf der Datenplatte. Dadurch kann das
Dashboard geöffnet bleiben, während du diese Platte sicher aushängst.

## Bereitschaft und persönliche Einträge

Eine Anwendungskarte zeigt ihre aktuelle Bereitschaft. Ein installiertes Programm
bedeutet nicht, dass seine Sammlungen heruntergeladen sind. **Nicht installiert**,
**Unvollständig** und **Nicht verfügbar** brauchen unterschiedliche Schritte:
Anwendung installieren, ausgewählte Sammlung vervollständigen oder die erwartete
Platte wieder anschließen/entsperren.

Wissen und Karten bieten persönliche Einträge. Gib Titel und Text ein und wähle
**Speichern**. Die Einträge liegen auf deiner registrierten Platte. Die Suche der
Übersicht findet sie über die Suchschnittstelle der jeweiligen Anwendung. Das
ist keine Volltextsuche über sämtliche ZIMs, Videos oder Cloud-Konten; Kiwix und
native Karten behalten ihre eigenen Suchfunktionen.

## Praktische Anleitungen

Zum praktischen Lernen öffnest du **Vorsorge**, **Draußen** oder **Reparatur und
Energie** und wählst **Mitgelieferte Übungsanleitungen installieren**. Lies die
Schritte, führe Checklisten und speichere deine Notizen vor dem Ansichtswechsel.
Das funktioniert ohne 3D. Siehe [interaktive Anleitungen](INSTRUCTIONS.de.md).
**Erste Hilfe** trennt Lernen und Notfallinformationen und zeigt ausdrücklich,
dass kein freigegebenes medizinisches Paket vorhanden ist.

**3D-Beispiele** öffnet die lokale Schemaansicht. Passende Anleitungen können
denselben Betrachter einbetten; ein lokales Panorama öffnest du über
**Medien → Panorama öffnen**. Bei fehlendem WebGL 2 bleiben Text und 2D
verfügbar. Siehe [3D-Abbildungen](3D_GUIDES.de.md).

## Unabhängige Updates

Prüfe unter **Updates → Komponentenversionen anzeigen** die Software dieses
Rechners, auch bei fehlender Datenplatte. Fehlende oder inkompatible Pakete werden
gesondert aufgeführt. Ein Quellstand ist ausdrücklich gekennzeichnet; er belegt
keine als Debian-Pakete installierten Versionen. Das Entfernen einer Anwendung
löscht ihre persönlichen Einträge auf der Datenplatte nicht.

Öffne **Updates**, um signierte lokale Pakete zu prüfen, eine freigegebene
Veröffentlichung zu laden, kompatible Komponenten anzuwenden oder einen
unterbrochenen Vorgang fortzusetzen. Vor der ersten Veröffentlichung muss ein
Administrator einen geprüften Herausgeberschlüssel eintragen.
[Anwendungen und Inhalte aktualisieren](COMPONENT_UPDATES.de.md) erklärt den Ablauf.

## Vorhandene Sammlungen

**Cloud2OfflineWerk** führt durch unterstützte Cloud- und NAS-Verbindungen,
Erstimporte, geplante Prüfungen und Konflikte. Entsperre den portablen Tresor
vor Einrichtung oder Importen. Die [Cloud-Anleitung](CLOUD_CONNECTIONS.de.md)
erklärt manuelle Autorisierung, Google-Dokumentexporte und Abdeckungsgrenzen.
Aufgaben überstehen Neustarts; der Tresor muss weiterhin manuell entsperrt werden.
Bestehende alte Cloud-Aufgaben und ihre Klartextkonfiguration werden nicht
automatisch migriert oder verschlüsselt.

**Fotoimporte** öffnet den [Google-Photos-Archivimporter](PHOTO_IMPORT.de.md).
Gib heruntergeladene Takeout-Teile und ihren deklarierten Umfang an, prüfe die
Abdeckung und erhalte Originale zusammen mit ihren Metadaten.
[Weitere Cloud- und NAS-Dienste](NAS_PROVIDERS.de.md) nutzen den gemeinsamen
geführten Verbindungsablauf.

**Dateien**, **Wissen**, **Karten** und **Medien** haben jetzt gemeinsame
Dashboard-Ansichten. Verwende [Dateien](FILES.de.md) zum Durchsuchen und Ansehen
deiner Sammlungen und [Medien](MEDIA.de.md) für Wiedergabe, Untertitel,
Wiedergabelisten und Alben. Wissen öffnet das lokale Kiwix; Karten öffnet CoMaps
oder deine lokalen Rasterkarten. Persönliche Wissens-/Karteneinträge bleiben
unter den Sammlungssteuerungen erhalten.

Der Link **Sammlungen und Quellen einrichten** öffnet die bisherige
Sammlungsverwaltung, derzeit auf Deutsch. Dort bleiben erweiterte
Quellenkonfiguration, Weltkartenverwaltung, bisherige Cloud-Kopien und der
zusätzliche Rasterkartenbetrachter verfügbar. Deine lokale Sitzung wird übernommen.

## Fehlende Platte oder Verbindung

**Offline-Hilfe** öffnet die englischen oder deutschen HTML-Anleitungen aus dem
Kernpaket. Zum Lesen sind weder Datenplatte noch Internet nötig. Ist der private
Browser oder Zugangstresor gesperrt, folge [Speicherschutz](MEMORY_POLICY.de.md)
und führe `offlinewerk memory-policy` aus, um die fehlgeschlagenen Prüfungen zu sehen.

Dashboard und Hilfe bleiben bei fehlender Platte erreichbar. Persönliche
Einträge und Sammlungen bleiben bis zur Rückkehr der richtigen Platte nicht
verfügbar. OfflineWerk speichert keine persönlichen Ersatzdateien auf der SSD.

Vorhandene lokale Sammlungen lassen sich ohne Internet nutzen. Downloads und
Anbieteranmeldung brauchen die passende Netzwerkverbindung. Ein lokaler
Bereitschaftsstatus ersetzt keinen Offline-Test deiner tatsächlichen Hardware.

[Installation und Verwendung](INSTALL.de.md) beschreibt die bisherigen Werkzeuge
und den Ablauf für Sammlungen.
