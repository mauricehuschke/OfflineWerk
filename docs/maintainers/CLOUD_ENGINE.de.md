# Einbindung der Cloud-Engine

[English](CLOUD_ENGINE.md) | Deutsch

Die [Benutzeranleitung](../CLOUD_CONNECTIONS.de.md) beschreibt Einrichtung und
tatsächliche Abdeckungsgrenzen. Dieses Dokument erklärt für Paketierung und
Einbindung die Grenze zwischen festem SSD-Programm und HDD-Zustand.

## Laufzeit und Einstiegspunkte

Installiere `connectors.py`, `jobs.py`, `cloud_http.py`, `cloud_setup.py` und die
Cloud-Ansicht als geschützte Paketdateien. Verwende Debians `/usr/bin/rclone`,
Python 3 und das Xfce-Terminal. Der Tresor benötigt Debians `python3-cryptography`;
Zugangsdaten sind niemals eine zur App-Laufzeit heruntergeladene Abhängigkeit.

Erzeuge `ConnectorManager(storage, manager.vault())` mit dem einzelnen
Manager-Tresor für die geprüfte gebundene Platte. Erzeuge nicht je HTTP-Anfrage
einen neuen gesperrten Tresor. Der Dienst bietet:

| Methode | Zweck |
| --- | --- |
| `providers(language)` / `connections()` | Lokalisierte Anbieterhilfe und bereinigter Verbindungsstatus |
| `save_connection(record)` | Metadaten anlegen oder revisionsgeprüft ändern; Bereichswechsel benötigen eine neue ID |
| `import_config(id, text)` / `configure(id)` | Ausdrücklich gewählte Konfiguration verschlüsseln oder feste Einrichtung starten |
| `enqueue(id)` / `run_pending(limit=10)` | Dauerhafte Aufgaben und begrenzter sequenzieller Worker |
| `reconcile(on_login=False)` | Fällige Aufgaben einplanen und nach manuellem Entsperren freigeben |
| `conflicts(id)` / `resolve_conflict(id, key, choice)` | Aufbewahrte Konflikte und journalisierte Auflösung |

`cloud_http.get(handler, path, query)` und `.post(handler, path, body)` geben
zurück, ob sie eine Route bearbeitet haben. Rufe sie erst nach den vorhandenen
Loopback-Host-/Origin-/Tokenprüfungen auf. Blockierende Einrichtung, Importarbeit
und Konfliktauflösung nutzen `Manager.start_action`; das Callback-Ergebnis ist
das tatsächliche Aufgabenergebnis.

`static/cloud-view.js` exportiert `registerCloud(kit)`. Lade dieses lokale Modul
im Dashboard und registriere es mit dem gemeinsamen Kit. Es importiert nicht
das Dashboard-Einstiegsmodul. Konfigurationstext wird nach dem Absenden geleert
und nie im Browser-Speicher abgelegt. Die vorhandene Größenbegrenzung für
HTTP-Anfragen gilt auch für Konfigurationsimporte.

## Anmeldung, Zeitplanung und Ausschluss

Der dauerhafte Benutzertimer muss den authentifizierten laufenden Manager
aufrufen, der den entsperrten Tresor hält. Ein separater Timerprozess kann keine
entschlüsselten Schlüssel übernehmen. Prüfe beim Managerstart und nach
ausdrücklichem Entsperren; verschiebe die Arbeit während einer anderen festen
Manager-Aktion. Der Startabgleich löst keine Kontoanmeldung aus.

`JobQueue.worker_lease()` hält über die gesamte Worker-Laufzeit eine exklusive
Prozesssperre per flock und einen offenen Deskriptor des Datenstammverzeichnisses.
Nur innerhalb dieser Sperre wandelt `recover_running()` verlassene laufende Zeilen
in unterbrochene um. Konfigurationsimport, Einrichtung und Konfliktauflösung
verwenden dieselbe Sperre. So überschreibt eine Token-Erneuerung eines älteren
Workers keine neu eingegebenen Zugangsdaten. Storage-Schreibsperren umfassen kurze
Übernahmen und werden nie mit AppState- oder Tresorschreibvorgängen verschachtelt.

Die Warteschlange nutzt SQLite-Rollback-Journale und den Synchronmodus EXTRA.
Ein überholter laufender Kontrollpunkt oder Erfolg überschreibt keinen pausierten
Zustand. Wiederholungen bei nicht erreichbarer Quelle haben begrenzte Wartezeiten
und enden nach drei automatischen Versuchen. Fatale Fehler warten auf das
konfigurierte Intervall oder eine ausdrückliche Wiederholung. Der Worker prüft
die tatsächliche Quelle; ein NAS im LAN funktioniert auch ohne öffentliches Internet.

## Grenze der manuellen Autorisierung

Der einzige interaktive Start verwendet den festen Befehl:

```text
/usr/bin/xfce4-terminal --disable-server --title=OfflineWerk cloud setup --execute /usr/bin/python3 -I -m offlinewerk.cloud_setup ...
```

Seine XDG-Verzeichnisse für Konfiguration, Daten, Zustand und Cache sind private
Unterverzeichnisse der aktiven tmpfs-Zugangsdatenfreigabe. Der isolierte Python-Modus
verhindert einen Assistenten aus einer beschreibbaren HDD oder `PYTHONPATH`.
Der Assistent verwendet rclones Protokoll `config update --non-interactive --all`,
übergibt immer `config_is_local=false` und beantwortet die Frage nach einem lokalen
Browser automatisch mit `false`. Tokens werden verdeckt eingegeben. Antworten
und Fortsetzungszustand nutzen die dokumentierten Kindprozess-Umgebungsvariablen
`RCLONE_RESULT` / `RCLONE_STATE`, niemals argv; alle anderen geerbten `RCLONE_*`-Werte
werden entfernt. Debug-Protokollierung ist verboten, da rclone dort Werte von
Umgebungsoptionen ausgeben kann. Die Einrichtung verwirft Kindprozess-stderr;
Übertragungen reduzieren es auf bereinigte Fehlerklassen.

Der Assistent startet weder Browser noch RC-Listener. Eine neue OAuth-Autorisierung
verwendet den angezeigten Befehl auf einem zweiten vertrauenswürdigen Rechner.
Abbruch erhält die vorher gespeicherte Konfiguration. Konfigurationsantworten,
Fragenanzahl und Laufzeit sind ausdrücklich begrenzt. Tatsächliches rclone 1.60.1
erreichte im Test die manuelle Tokenfrage, ohne ein Konto anzumelden. Siehe
[Konfigurationsprotokoll](https://rclone.org/commands/rclone_config_create/) und
[rclone-Zuordnung von Umgebungsoptionen](https://rclone.org/docs/#environment-variables).

Geprüftes tmpfs allein belegt keinen Schutz vor dauerhaftem Swap oder Ruhezustand.
Für eine datenschutzqualifizierte Freigabe müssen Images zusätzlich die Speicher-
und Swap-Regeln der Distribution sowie die Hardwarenachweise erfüllen. Diese
Tests belegen diese Freigabebedingung nicht.

## Datenzuständigkeit und Wiederherstellung

Die gemeinsame Cloud-AppState-Datenbank enthält nur Verbindungsmetadaten. Jede
gewöhnliche Verbindung besitzt `apps/cloud/instances/<id>/state.sqlite`,
Application-ID `0x4F574331`, Schema 1. Die Warteschlange besitzt
`system/jobs/jobs.sqlite`, Application-ID `0x4F574A31`, Schema 1. Jede
Verbindungsdatenbank hält ihre eigene ID; inkompatible, falsch zugeordnete,
WAL-basierte, beschädigte oder fehlende etablierte Datenbanken werden abgewiesen.
IDs mit `photos-*` bleiben reserviert und werden beim Auflisten von Verbindungen
übersprungen. Das getrennte Schema des Fotoimporters wird deshalb nie als
Cloud-Verbindung behandelt.

Der öffentliche Teilbaum ist `files/`; Datenbank sowie die benachbarten Ordner
`staging/`, `versions/` und `exports/` sind privat. Aus diesen Bereichen werden
niemals ausführbare Pakete oder Plugins geladen. SFTPs `known_hosts_file` wird
in einen zum verwalteten Stamm relativen Pfad umgewandelt; rclones festes
Arbeitsverzeichnis ist dieser Stamm. Dadurch bleibt die Referenz nach Bindung
an einen anderen Host gültig. Externe SSH-Schlüssel, SSH-Agenten sowie eigene
Shell-/Hash-Befehle werden abgewiesen.

Übertragungen kopieren zunächst in privates Staging, prüfen Bytes oder unterstützte
Exportstrukturen, führen fsync aus und speichern danach einen dauerhaften
Übernahmeeintrag. Bisherige Bytes werden vor Aktivierung des Ziels in den Verlauf
verschoben. Ein Neustart spielt den Eintrag erneut ab, auch wenn das Umbenennen
vor Abschluss der Datenbanktransaktion fertig war. Lokale Änderungen lenken die
entfernte Version in einen Konflikt um. Das Annehmen eines Konflikts nutzt dasselbe
Übernahmejournal und erhält die bearbeitete Version. Kein Befehl lädt entfernt
hoch oder löscht entfernt. Aufbewahrter Verlauf wird nicht automatisch bereinigt.

Inventarantworten sind auf 64 MiB/100.000 Objekte begrenzt; ausführliche
Fehlerberichte werden auf 32 KiB gekürzt und behalten ihre Zähler. Native
Google-Exporte besitzen getrennte Inventare für bearbeitbare/PDF-Kopien und eine
ID-Zuordnung. Die Option zum Anzeigen aller Google-Objekte wird nur für Listen,
nie für Downloads verwendet. Eine vollständige Quellenbeobachtung vor und nach
dem Lauf ist nötig; sie bleibt nicht atomar und ist kein Konto-Snapshot.

## Prüfung

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p test_jobs.py -v
PYTHONPATH=src python3 -m unittest discover -s tests -p test_connectors.py -v
node --input-type=module --check < src/offlinewerk/static/cloud-view.js
```

Tests verwenden tatsächliches SQLite, flock, AEAD-Zugangsdaten, lokale rclone-Erst-
und Folgeimporte, Löschvermerke, Änderungen, Konfliktauflösung, Unterbrechung nach
Umbenennen, gespeicherte Token-Erneuerungen, bereinigte Ausgaben, erzwungene
Headless-Autorisierung und begrenzte Anbietertestdaten. Lokale rclone-Tests werden
bei fehlendem Debian-Programm übersprungen; das ist keine Abnahme. Tatsächliche
Cloud-Kontobereiche, NAS-Server, Lebenszyklus des Desktop-Terminals, Pi-Leistung,
Speicherregeln und Wiederherstellung nach kaltem Offline-Start brauchen weiterhin
Nachweise am Zielgerät.
