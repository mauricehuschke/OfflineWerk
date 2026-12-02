# OfflineWerk-Anwendungen und Inhalte aktualisieren

[English](COMPONENT_UPDATES.md) | Deutsch

Bestehende OfflineWerk-Installationen können kompatible Anwendungs-, Engine-,
Kern- und Inhaltsupdates erhalten, ohne das Betriebssystem neu zu installieren.
Neue Installationsabbilder werden gesondert gebaut. Persönliche Einträge,
Sammlungen und Update-Zwischenspeicher bleiben auf der registrierten Datenplatte;
Software wird auf der Systemplatte installiert.

## Die Updates-Seite verwenden

Verbinde deine registrierte Datenplatte und öffne **Updates** im Dashboard.
OfflineWerk prüft installierte Paketversionen und zeigt die freigegebenen
Herausgeberschlüssel. Der normale Online-Ablauf benötigt weder Katalogadresse
noch Paketverzeichnispfad oder Terminalbefehl:

1. Wähle **Nach Updates suchen**. OfflineWerk liest den signierten Katalog des
   stabilen Kanals für die Rechnerarchitektur aus dem OfflineWerk-GitHub-Projekt.
2. Prüfe verfügbare Komponentenversionen und etwaige Kompatibilitätssperren.
   **Updates herunterladen** lädt und prüft benötigte Dateien auf der HDD.
3. Wähle **Verfügbare Updates installieren**. Dabei werden noch fehlende
   benötigte Dateien ebenfalls heruntergeladen. Softwareinstallation öffnet den
   Administrator-Dialog des Desktops; reine Inhaltsupdates benötigen kein root.
4. Nach Softwareaktivierung pausiert OfflineWerk andere Anwendungsanfragen.
   Wähle auf der Updateseite **Oberfläche neu starten**, um den neuen Kern und
   Engines zu laden. Der Browser verbindet sich erneut mit der lokalen Sitzung;
   dein Tresor bleibt bis zum erneuten Entsperren gesperrt. Eine vollständige
   Betriebssystem-Neuinstallation ist nicht erforderlich.

Bereits aktuelle oder neuere installierte Versionen bleiben erhalten. Der
Kanalkatalog ist kumulativ: Das Überspringen einer Veröffentlichung versteckt
kein früheres unabhängiges App-Update. Nur benötigte Artefakte werden geladen;
die vollständige Katalogsignatur bleibt erhalten. Eine veröffentlichte Version
mit anderen Bytes wird abgewiesen, wenn ein früherer angenommener Nachweis diese
Version identifiziert.

Ein Entwicklungsbuild kann ohne eingetragenen Herausgeberschlüssel oder
veröffentlichten Kanal vorliegen. Die Seite meldet dann das fehlende Vertrauen
bzw. Release und verweigert die Installation. Sie erfindet keine verfügbare
Version. Ein Administrator muss beim Bau oder bei der Einrichtung des Systems
die unabhängig geprüfte öffentliche Herausgeberrichtlinie bereitstellen.

## Automatisches Verhalten wählen

Standard ist **Automatisch prüfen** alle 24 Stunden. Der angemeldete Manager
prüft fällige Arbeit nach dem Start und während seines Betriebs; der Zeitplan
überlebt Neustarts auf der Datenplatte. Geänderte Einstellungen gelten beim
nächsten freien Prüfzyklus.

| Einstellung | Automatische Aktion |
|---|---|
| **Nur wenn ich prüfe** | Keine zeitgesteuerten Netzwerkanfragen; bediene die Schaltflächen selbst. |
| **Automatisch prüfen** | Fällige Katalogmetadaten laden und prüfen; verfügbare Updates anzeigen. |
| **Prüfen und herunterladen** | Zusätzlich benötigte Software-/Inhaltsartefakte laden und prüfen. Die Installation bleibt deine Aktion. |
| **Freigegebene Inhalte automatisch aktualisieren** | Kompatible signierte Inhaltsausgaben prüfen und aktivieren. Softwareänderungen bleiben für deine ausdrückliche Installation verfügbar. |

Wähle ein Intervall zwischen 1 und 168 Stunden. **Stabil** ist der normale Kanal;
**Vorschau** dient dem bewussten Test von Vorschauversionen. Ein Kanalwechsel
erlaubt keine Rückstufung einer bereits installierten Komponente.

Automatische Inhaltsupdates erzwingen weiterhin Quellen-/Lizenzangaben,
Signierrollen, Kompatibilität und gegebenenfalls erforderliche klinische
Prüfungen. Eine gewöhnliche Herausgebersignatur ersetzt keine medizinische
Freigabe. Kein Automatikmodus gibt ein Administratorpasswort ein, umgeht polkit
oder installiert stillschweigend ausführbaren Code.

Ohne Netzwerk bleiben installierte Sammlungen verfügbar. Fehlgeschlagene
Prüfungen/Downloads behalten ihren Zustand und wiederholen sich nach begrenzter
Wartezeit: zunächst fünf Minuten, höchstens sechs Stunden. Eine fehlende/falsche
Datenplatte führt zum Warten, nicht zu Ersatzschreibvorgängen auf der SSD.
Unterbrochene Artefaktdownloads werden fortgesetzt und müssen vor Aktivierung
ihre vollständige signierte Länge und Prüfsumme erfüllen. Bei anderen laufenden
Manageraufgaben wartet die Arbeit. Eine unterbrochene Aktivierung verlangt die
unten beschriebene ausdrückliche Wiederaufnahme.

## Einträge erhalten und neue Software laden

Vor Aktivierung erstellt OfflineWerk konsistente Sicherungen des betroffenen
SQLite-App-Zustands einschließlich Konnektorinstanzen. Inhalte verwenden
unveränderliche Ausgaben; ältere Ausgaben und persönliche Notizen/Fortschritte
bleiben erhalten. Softwarepakete werden nach geschütztem Kopieren durch einen
festen privilegierten Helfer erneut geprüft. Ein Systemdienst besitzt den
APT-Vorgang, sodass dieser unabhängig vom Dashboardprozess und angemeldeten
Benutzerdienst ist. Lass den Rechner eingeschaltet und die Datenplatte verbunden.

Meldest du dich wieder an, während diese Systemaufgabe noch läuft, öffnet
OfflineWerk den Wartungsbildschirm und sperrt App-Aktionen sowie den
Oberflächenneustart. Es prüft den festen Systemdienst und seinen administrativ
geschützten Beleg, nicht nur die Aufgabenliste des neuen Dashboardprozesses.
Eine nach Stromausfall liegen gebliebene Aufgabe erscheint als
Wiederherstellungsbedarf: Setze die geprüfte Komponententransaktion fort oder
prüfe native/Systemsoftware erneut. Ein unlesbarer geschützter Bericht bleibt
gesperrt und erfordert eine lokale Prüfung durch den Administrator; er wird
niemals als erfolgreiche Installation gemeldet.

Administrative Vertrauensdateien bleiben als Debian-Konfigurationsdateien
erhalten. Der Komponenteninstaller lehnt Paketentfernungen und nicht verfügbare
Abhängigkeiten ab; er verwendet freigegebene, bereits installierte oder im
lokalen APT-Cache vorhandene Pakete, statt stillschweigend Systempaketquellen zu
ändern. Native/System-Wartung ist ein gesonderter Vorgang unter Updates.

Updates unterstützen die deklarierten Debian-13-, Kern-API-, Datenstruktur- und
App-Zustandsschemata. Das derzeitige allgemeine SQLite-Schema hält App-Daten in
JSON-Einträgen, sodass viele Funktionserweiterungen keine Schemaänderung
benötigen. Die optionale paketierte Migration `app-state-index-v1` ergänzt in
einer Transaktion einen Index für Einträge je Art; Schema 1 und vorhandene
Einträge bleiben erhalten. Sie lässt sich nach Unterbrechung sicher fortsetzen.
Unbekannte Migrationsnamen und nicht unterstützte Schemasprünge werden
abgewiesen. Aus einem beschreibbaren Inhaltsarchiv wird weder SQL noch ein
Migrationsprogramm ausgeführt. Künftige inkompatible Schemaänderungen benötigen
einen ausdrücklich unterstützten Paket-/Migrationsweg; eine höhere
Versionsnummer allein macht sie nicht sicher.

Der Oberflächenneustart schließt den Zugangsdaten-Tresor. Das lokale
Browsersitzungstoken kann Dienstneustarts innerhalb desselben Systemstarts in
einer geschützten Laufzeitdatei überleben; nach Rechnerneustart wird es ersetzt.
Softwareaktivierung sperrt andere App-API-Anfragen, bis ein neuer Prozess den
installierten Code lädt. Gesondert gestartete native Programme solltest du
schließen, bevor ihre Pakete aktualisiert werden.

## Ein Offline-Bundle installieren

Beschaffe das vollständige Bundle aus einer freigegebenen OfflineWerk-
Veröffentlichung. Halte `catalog.json` und alle darin genannten Nutzdateien auf
USB- oder Datenplatte zusammen. Unter **Offline-Update von USB** trägst du das
Verzeichnis ein, wählst **Ohne Installation prüfen** und anschließend
**Geprüftes Paket anwenden**. Die Prüfung allein installiert nichts.

Die entsprechenden Befehle führst du als Desktopbenutzer aus:

```bash
offlinewerk-components inspect /media/you/TRANSFER/offlinewerk-bundle
offlinewerk-components apply /media/you/TRANSFER/offlinewerk-bundle
```

Schließe betroffene Anwendungen vor einem Softwareupdate per Kommandozeile und
starte danach die OfflineWerk-Oberfläche neu. Der Dashboardweg koordiniert
seinen eigenen Wartungsbildschirm. Jeder Weg prüft Signaturen, Schlüsselrollen,
Ablaufzeit, genaue Bytes, Architektur, Abhängigkeiten und Datenkompatibilität.

Der erweiterte Bereich **Bestimmte signierte Veröffentlichung laden** akzeptiert
weiterhin eine freigegebene Katalogadresse für ein bestimmtes Release. Der
entsprechende Befehl lautet:

```bash
offlinewerk-components fetch "$CATALOG_URL"
```

Setze `CATALOG_URL` auf die tatsächliche HTTPS-Katalogadresse unter den GitHub-
Releases dieses Projekts. Der Befehl meldet ein vollständig vorbereitetes Bundle
zur Prüfung und Anwendung. Die gewöhnlichen Kanalschaltflächen brauchen diesen
manuellen Schritt nicht.

## Ein unterbrochenes Update wiederaufnehmen

Verbinde dieselbe Platte erneut und halte das ursprüngliche Bundle verfügbar.
Die Updates-Seite zeigt den unfertigen Vorgang; wähle **Geprüften Vorgang
fortsetzen**. Die Wiederaufnahme prüft Signatur, Ablaufzeit, Bytes und
Kompatibilität erneut. Sie erhält die ursprüngliche Sicherung und überschreibt
spätere persönliche Änderungen niemals mit alten Daten.

```bash
offlinewerk-components recover
```

Fehlende Platte, ungültige Signatur, zurückgezogene Version oder abgelaufener
Katalog stoppen weitere Aktivierung. Wenn das ursprüngliche Bundle nicht mehr
nutzbar ist, gib die genaue Vorgangskennung auf der Updates-Seite ein und wähle
**Verbleibende Schritte abbrechen**, oder verwende:

```bash
offlinewerk-components cancel --transaction "$TRANSACTION_ID"
```

Bereits angewendete Änderungen bleiben erhalten. Diese Aktion deinstalliert
weder Software noch stellt sie eine alte Datenbank wieder her. Beschaffe danach
ein neues freigegebenes Bundle. Ein fehlgeschlagener Systempaketvorgang kann
weiterhin eine administrative APT-/dpkg-Reparatur erfordern; OfflineWerk meldet
diesen Zustand niemals als erfolgreiches Update.

## Ablehnungen verstehen

| Zustand | Vorgehen |
|---|---|
| `trust_unconfigured` | Trage die unabhängig geprüfte öffentliche Herausgeberrichtlinie ein. |
| `invalid_signature`, `artifact_integrity` | Beschaffe das freigegebene Release erneut; deaktiviere die Prüfung nicht. |
| `catalog_expired`, `clock_invalid` | Prüfe Datum/Uhrzeit und beschaffe aktuelle Metadaten. Vorhandene Inhalte werden nicht gelöscht. |
| `catalog_replay`, `unsafe_rollback` | Nutze ein neueres kompatibles Release oder einen unterstützten Wiederherstellungsweg. |
| `version_conflict` | Der Herausgeber hat eine Version für andere Bytes wiederverwendet; beschaffe ein korrekt versioniertes Release. |
| `schema_incompatible`, `migration_unsupported` | Behalte Daten/Sicherungen und nutze einen unterstützten Paket-/Migrationsweg. |
| `dependency_missing` | Installiere die benötigte kompatible Engine/das Paket über den vorgesehenen Updateweg. |
| `insufficient_space` | Schaffe Platz für aktive Ausgabe, Kandidat, Sicherungen und Reserve. |
| `component_revoked` | Nutze die zurückgezogene Ausgabe nicht weiter und beschaffe freigegebenen Ersatz. |
| `update_pending` | Setze den unfertigen Vorgang fort oder brich seine verbleibenden Schritte ausdrücklich ab. |
| `restart_required` | Beende den Vorgang und wähle **Oberfläche neu starten**. |

Die Implementierung hat Prüfungen signierter Inhalte, dauerhaften Zustands,
kontrollierter Fehler und echter lokaler HTTP-Anfragen. Desktop-Administrator-Dialog,
Systemd-Worker und tatsächliche Aktualisierung eines installierten Hosts müssen
auf der gebauten Distribution geprüft werden. Eine externe Platte ist nicht
ihre eigene Sicherung; bewahre eine unabhängige Kopie persönlicher Daten und
Wiederherstellungsmittel auf.

Administrator-/Herausgeberdetails stehen in der
[Wartungsanleitung für Komponentenupdates](maintainers/COMPONENT_UPDATES.de.md).
