# Anwendungszustand und Migration der Ordnerstruktur

[English](APP_PLATFORM.md) | Deutsch

Das M1-Backend führt ein mitgeliefertes Anwendungsregister und getrennte
SQLite-Zustände je Anwendung ein. Es läuft im bisherigen unprivilegierten
Manager und verwendet die registrierte externe ext4-Platte. Es qualifiziert
keine Hardware, installiert keine Anleitungsinhalte und macht nicht jede
registrierte Anwendung zu einer fertigen Funktion. Der umfassendere
[Plattformvertrag](PLATFORM_CONTRACT.de.md) enthält Anforderungen an spätere
Fähigkeiten; der [aktive Vertrag](../CONTRACT.de.md) beschreibt die aktuelle
Integrationsgrenze.

## Register und Bereitschaft

`registry(language="en")` funktioniert ohne Datenträger. Unterstützte Sprachen
sind `en` und `de`. Die festen mitgelieferten Einträge umfassen Zentrale, Dateien,
Wissen, Karten, Medien, Cloud, Erste Hilfe, Vorsorge, Draußen und Reparatur.
Ausführbare Registrierungen werden nicht von der beschreibbaren Datenplatte
gelesen.

Anwendungsrouten verwenden `/dashboard#app=<app-id>`. Das gemeinsame Dashboard
liegt unter `/dashboard`; `/classic` erhält den bisherigen Assistenten während
der Übernahme seiner Betriebsabläufe. Das Register eröffnet keine weiteren
Webserver.

Jeder Eintrag liefert seine feste Kennung, übersetzten Titel/Beschreibung, Route,
Komponentenversion, Datenbankzuständigkeit, Schemabereich und Fähigkeiten.
`implemented` beschreibt vorhandenes Anwendungsverhalten, keine verfügbaren
Inhalte. Medien und die praktischen Lernanwendungen bleiben in dieser Grundlage
unimplementiert, bis ihr eigener Code hinzukommt. Die bestehende Cloud- und
Kartenanbindung belegt keine vollständige Sicherung oder Navigationsabdeckung.

`AppPlatform(storage).status()` und `.apps(language)` lesen ausschließlich.
`AppPlatform(None)` meldet fehlende Verfügbarkeit und stellt weiterhin die
Navigation bereit. Eine bestehende Platte ohne `layout.json` entspricht Layout 1
und meldet `migration_required`. Eine fehlende, beschädigte oder inkompatible
Datenbank ist ein Fehler; beim Lesen wird niemals eine leere Ersatzdatenbank
erzeugt.

Anwendungs- und Inhaltsbereitschaft bleiben getrennt. Eine funktionierende
Zustandsdatenbank prüft weder installiertes Wissen noch Medien oder klinische
Freigaben.

## Ausdrücklicher Übergang zu Layout 2

`AppPlatform(storage).migrate()` belegt die bisherige exklusive Datenträgersperre
und:

1. Prüft die Dateisystemidentität und erfasst die begrenzten bekannten
   Bestands-JSON-Dateien für Inhalte, Cloud, Karten und letzte Aufgabenmeldungen.
2. Schreibt ein dauerhaftes Journal nach `state/layout-v2-migration.json` und
   bewahrt die genauen JSON-Bytes samt SHA-256-/Größen-/Anzahlinventar unter
   `recovery/layout-v2/<migration-id>/` auf.
3. Erzeugt Datenbank und Zustandsverzeichnisse jeder Anwendung. Eine private
   Tabelle `migration_references` erfasst Quellzuständigkeit und geprüfte Anzahlen.
4. Prüft unveränderte Bestandsquellen und schreibt anschließend `layout.json`
   atomar als Zuständigkeitsumschaltung für den neuen Anwendungszustand.
5. Markiert das Migrationsjournal als abgeschlossen. Ein erneuter Versuch gleicht
   eine Unterbrechung zwischen Layoutumschaltung und letztem Journalschreiben ab.

Das Layout enthält `apps/<app-id>/state`, `packs`, `cache`, `profiles`, `exports`
und `logs`; `library/documents`, `music`, `pictures`, `videos` und `recordings`;
`system/catalog`, `updates`, `jobs` und `health`; sowie `security/vault`.
Die Namen nach dem ersten Pfad einer Gruppe teilen sich dessen Elternverzeichnis.

Große Dateien und bestehende Verzeichnisse `knowledge/`, `maps/`, `cloud/` und
`work/` bleiben an Ort und Stelle. Die bisherigen Inhalts-/Cloud-/Weltkartenmanager
behalten ihre JSON-Zuständigkeit. Die neuen Datenbanken speichern
Migrationsreferenzen, keine konkurrierenden aktuellen Einstellungskopien. Eine
spätere Migration muss die jeweilige Zuständigkeit ausdrücklich umstellen.
Dieser Übergang verdoppelt keine großen Sammlungen und liest die
rclone-Zugangsdaten nicht in Anwendungseinträge ein.

Ein gewöhnlicher Wiederholungsversuch setzt die erfasste Migration fort. Haben
sich Bestands-JSON-Dateien während einer Unterbrechung geändert, verlangt
`migration_source_changed` ausdrücklich `migrate(restart=True)`. Ein Neustart
bewahrt die bisherige Wiederherstellungskopie auf und sichert bereits
vorbereitete Datenbanken, bevor deren Migrationsreferenzen neu aufgebaut werden.
Noch nicht übernommene Datenbanken mit persönlichen Einträgen werden niemals
unbemerkt überschrieben. Wiederholte Migration auf einem aktiven Layout erhält
nachträgliche Änderungen.

## Zustands-API und Kompatibilität

`AppState(storage, app_id)` ist für
`apps/<app-id>/state/state.sqlite` zuständig. Anwendungskennungen müssen im
mitgelieferten Register stehen. Die Datenbank bezeichnet Eigentümer,
Anwendungsformat und Schema. Schema 1 ist in dieser Implementierung die einzige
unterstützte Lese-/Schreibversion. Unerwartete Eigentümer, zukünftige Versionen,
WAL-Modus, symbolische Links, hart verlinkte Datenbankdateien und unerwartete
Trigger/Views werden abgelehnt.

Die öffentlichen Methoden sind:

- `list_records(kind, limit=200, offset=0)` liefert eine begrenzte Seite mit
  höchstens 1.000 Einträgen.
- `get_record(kind, record_id)` liest einen Eintrag oder meldet `not_found`.
- `put_record(kind, record_id, payload, expected_revision=None)` schreibt ein
  JSON-Objekt mit höchstens 64 KiB. `expected_revision=0` bedeutet nur anlegen;
  die aktuelle Revision verhindert verlorene Änderungen beim Aktualisieren.
- `delete_record(kind, record_id, expected_revision=None)` unterstützt dieselbe
  Konfliktprüfung. Datenbankweite Revisionen verhindern, dass eine alte Revision
  nach Löschen und erneutem Anlegen wiederverwendet wird.
- `search(query, limit=20)` führt eine begrenzte wörtliche Textsuche aus. Die
  globale `AppPlatform.search(query, language)` verwendet die Leseschnittstelle
  jeder Anwendung und liefert höchstens 100 Treffer mit Anwendung und Route.
- `backup(destination)` erzeugt eine geprüfte SQLite-Kopie unter `recovery/`
  oder `exports/` auf der registrierten Platte. Bestehende Ziele werden abgelehnt.

Einträge liefern `kind`, `id`, `data`, `revision` und `updated_at`. Erzwungen
werden endliche JSON-Werte, geprüfte Kennungen, gebundene SQL-Parameter sowie
Parser-/Ergebnisgrenzen. Jede Anwendung hat eine Obergrenze von 100.000 Einträgen.
Die getrennten Datenbanken sind Zuständigkeitsgrenzen, keine Prozess-Sandbox
gegenüber demselben Betriebssystembenutzer.

Verbindungen sind kurzlebig. Schreiber verwenden die gemeinsame
Datenträgersperre, rücknehmbare Transaktionen, `journal_mode=DELETE`,
`synchronous=EXTRA` und temporäre Tabellen nur im Arbeitsspeicher. Die Platte
wird vor Zugriff und Commit geprüft. Bei fehlender Platte wird weder eine
Verbindung noch ein Ersatzverzeichnis auf der SSD geöffnet.

## Sicherung, Wiederherstellung und Prüfgrenzen

Sicherungen verwenden die [SQLite-Backup-API](https://www.sqlite.org/backup.html),
bereitgestellt durch [Pythons SQLite-Verbindung](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup),
gefolgt von `integrity_check`, fsync und atomarer Bereitstellung. Das Kopieren der
Hauptdatei einer aktiven Datenbank ist nicht das Sicherungsverfahren. Der
Synchronisationsmodus folgt der [SQLite-Dokumentation zu synchronous](https://www.sqlite.org/pragma.html#pragma_synchronous).
Die lokale Kopie dient der Vorbereitung/Wiederherstellung auf derselben Platte;
eine unabhängige Sicherung auf einem zweiten Gerät gehört zum
Datenträgerlebenszyklus.

Die gezielten Tests führen echte SQLite-Transaktionen, Schemaprüfungen, Sperren,
konsistente Sicherungen, Migrationsneustarts und Bestandsdateiprüfungen aus.
Datenträgeridentität und Freiplatz werden für wegwerfbare Testverzeichnisse
eingespeist. Diese Tests belegen keine Haltbarkeit bei USB-Stromausfall, physische
Geräteanbindung an einen anderen Host, Start-, Installations- oder
Hardwarefreigabe. Diese bleiben zielbezogene Abnahmearbeit gemäß
[Hardwareabnahme](HARDWARE_ACCEPTANCE.de.md).
