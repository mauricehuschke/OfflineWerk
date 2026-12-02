# OfflineWerk – gemeinsamer Implementierungsvertrag

[English](CONTRACT.md) | Deutsch

Status: development preview 0.2.0; keine behauptete Hardware- oder ISO-Abnahme.

Ziele: Debian 13 (trixie) amd64 und das eigene Raspberry-Pi-OS-13-Abbild für Pi 4 B/Pi 5 mit arm64, Xfce. Programme auf interner SSD; alle dauerhaften Inhaltsdaten auf registrierter externer ext4-HDD. Die Registrierung vorhandener Volumes formatiert nie. Die Vorbereitung einer anderen Platte erfordert eine frische gerätegebundene Löschbestätigung und UDisks-/polkit-Autorisierung. Keine automatische Formatierung oder unkontrollierten selbstaktualisierenden Plugins. Debian Stable/Security; CoMaps als ausdrückliche, signierte und commitgebundene Flathub-Ausnahme. Inhaltsupdates separat.

Python-Standardbibliothek einschließlich SQLite und Debian-Pakete python3-cryptography/python3-gi; keine pip/npm-Installation für den laufenden Manager. Paket `src/offlinewerk`. Das gemeinsame Dashboard bietet englische/deutsche Bedienung; die erhaltene Sammlungsverwaltung unter `/classic` verwendet die bisherige deutsche Oberfläche.

Dieser Vertrag beschreibt die Implementierungsgrenzen. Die Architektur- und
Abnahmeunterlagen dokumentieren zusätzlich den tatsächlich geprüften Stand.

Der [Nachfolgevertrag der Plattform](maintainers/PLATFORM_CONTRACT.de.md) wird in ausdrücklichen Schritten umgesetzt. Aktives Anwendungsregister, zweisprachiges Dashboard und Layout-v2/SQLite-Zustand je Anwendung beschreibt die [Anwendungsplattform](maintainers/APP_PLATFORM.de.md). Bestehender JSON-Inhalts-/Cloud-Zustand und Hostbindung bleiben erhalten. Die bestätigte Plattenvorbereitung, der verschlüsselte Tresor sowie Sicherung/Wiederherstellung sind in [Datenträgereinrichtung](STORAGE_LIFECYCLE.de.md) beschrieben. Signierte Komponentenpakete und unabhängige Aktivierung/Wiederaufnahme sind implementiert; siehe [Komponentenupdates](COMPONENT_UPDATES.de.md). Siebzehn getrennt versionierte Debian-Pakete haben nun feste Zuständigkeits- und Abhängigkeitsdeklarationen. Produktions-Signieridentität und Veröffentlichung benötigen weiterhin die Veröffentlichungseinrichtung. Die [Hardwareabnahme](maintainers/HARDWARE_ACCEPTANCE.de.md) benötigt weiterhin Nachweise je Zielgerät.

## Betriebsmodell

Unprivilegierter lokaler Benutzer, systemd USER units. Manager 127.0.0.1:8090, Kiwix separat 127.0.0.1:8091. GUI öffnet lokalen Browser mit Bootstrap-Token im URL-Fragment; Token liegt nur in lokalem /run/user/UID (oder temporärem Fallback), nicht in HDD-Manifest. API verlangt `X-Offlinewerk-Token` und Origin/Host-Prüfung. Keine Root-Weboberfläche. Automatik startet nach Anmeldung und verfügbarer HDD. Für Betrieb vor Anmeldung gesonderte spätere Abnahme.

Hostkonfiguration auf SSD: `$XDG_CONFIG_HOME/offlinewerk/host.json` (default ~/.config/offlinewerk/host.json), enthält ausschließlich mount_path, filesystem_uuid, volume_id und schema_version. Konfigurierbarer CLI-Parameter `--config`.

HDD: `<mount>/offlinewerk/` mit `.identity.json`, `config/`, `state/`, `knowledge/`, `maps/`, `cloud/`, `work/`, `recovery/`, `staging/`. Freie Platzreserve 20 GiB; keine automatische Löschung. Verzeichnisse IDs streng `[a-z0-9][a-z0-9_-]{0,63}`. Externe Root muss echter Mountpoint sein; UUID wird via findmnt abgeglichen. Zusätzliche volume_id aus `.identity.json`. Kein Fallback in leeres internes Mountverzeichnis. Symlink-Traversal und gefährliche Zielpfade ablehnen. Storage.validate() bei jeder Mutation; lock serialisiert alle Datenmutationen. Test-Doubles dürfen Mount-Inspektion injizieren, kein unsicherer Produktionsflag.

## Root API für Content-Agent

`Storage(mount_path: str|Path, filesystem_uuid: str, volume_id: str)`
- `.root: Path` zeigt auf `<mount>/offlinewerk`
- `.validate() -> None`, wirft `OfflineError` (aus errors.py)
- `.lock()` ContextManager: exklusives flock, validiert Mount davor/danach, nicht verschachteln
- `.ensure_space(required_bytes: int, reserve_bytes: int=20*1024**3)`
- `.atomic_json(path: Path, value: object)` sichere fsync+replace, validate vor Commit
- `.safe_path(relative: str) -> Path` unterhalb root, keine `..`, keine existierenden Symlinks im Pfad

Root stellt errors.py bereit: `OfflineError(message, code='error')`.

## Content API

`ContentManager(storage, catalog_path=None)`
- `catalog() -> list[dict]` Katalog inkl installierter Quellen/Status
- `save_source(source: dict) -> dict` validiert, speichert lokale deklarative Quellen; keine Shellbefehle
- `update(source_ids: list[str] | None = None) -> dict` synchron, durch Storage.lock serialisiert
- `rollback(source_id: str) -> dict` atomar vorige geprüfte Version aktivieren
- `inventory() -> dict` Wissens-/Kartenbestand, Versionen, Zeiten, Größe

`CloudManager(storage)`
- `list_profiles() -> list[dict]` keine Geheimnisse
- `save_profile(profile: dict) -> dict`: id, label, remote (rclone remote:path), enabled bool
- `run(profile_ids: list[str] | None = None) -> dict` rclone COPY nur remote->lokal; --backup-dir je Lauf; config auf HDD `config/rclone.conf`; keine bidirektionale Synchronisation; config existence + exec preflight

Katalogquellen haben id, title, kind (`zim`, `map`, `file`), enabled, URL/Digest oder ausdrücklich deklarativen Provider (`kiwix`, `https`). Nur HTTPS trusted domains, Größenlimits, keine ausführbaren Plugin-Dateien. Keine Fremd-Daten als Code ausführen. Echte Integritätprüfung und veröffentlichter Status dürfen nicht vorgetäuscht werden. Direkte Quellen SHA256 Pflicht; keine erfundenen Katalog-Digests.

## HTTP API für UI

- GET `/api/status` => `{version,configured,storage:{available,mount_path,filesystem_uuid,total_bytes,free_bytes,error},job:{running,kind,started_at,result,error},tools:[{id,name,available}],last_update}`
- GET `/api/volumes` => `{volumes:[{mount_path,filesystem_uuid,fstype,size_bytes,free_bytes,label,writable,eligible,reason}]}`
- POST `/api/setup` `{mount_path,filesystem_uuid}` => `{ok:true,...}` bindet bereits gemountete beschreibbare externe ext4 Partition, formatiert nichts.
- GET `/api/catalog` => `{sources:[...]}`
- POST `/api/sources` deklarative Quelle speichern (Schema wie oben); voreingestellte Quellen können über `{id,enabled}` geändert werden.
- POST `/api/update` `{ids?:[...]}` => 202 `{accepted:true}` Hintergrundjob; 409 wenn belegt.
- POST `/api/rollback` `{id}` => Ergebnis
- GET `/api/inventory` => Inventar
- GET `/api/cloud` => `{profiles:[...],config_present:boolean}`
- POST `/api/cloud` => Profil speichern
- POST `/api/cloud/run` `{ids?:[...]}` => 202 Hintergrundjob
- GET `/api/files?path=work/` => `{path,entries:[{name,path,is_dir,size_bytes}]}`; nur knowledge/maps/cloud/work freigeben, nie config/recovery/state.
- GET `/files/<safe relative path>` => Dateidownload aus erlaubten Bereichen, Authentifizierung erforderlich; UI fetch+blob (kein Token in URL).
- GET `/api/health` => Readinessbericht, fehlende Inhalte nicht als bereit markieren.
- GET `/api/world` => aktive vollständige CoMaps-Generation, separater Downloadplan, Fehlbestand, Runtime-Kompatibilität.
- POST `/api/world/plan`, `/api/world/update`, `/api/world/rollback` => 202 Hintergrundjob; Rollback prüft die ganze Vorgängergeneration.
- POST `/api/navigation/open` => 202 Start des unprivilegierten CoMaps-Starters, nur mit vollständigem kompatiblem Archiv.

Weltkarten sind alle eindeutigen Dateien des signierten Regionsmanifests, inklusive
World/WorldCoasts. Atomare Aktivierung erfolgt pro vollständiger Generation.
`offlinewerk world refresh` aktualisiert monatlich nur einen bereits begonnenen
Bestand; die Erstbefüllung startet über Oberfläche oder CLI. Die Anwendung selbst
wird dabei nicht aktualisiert. `navigation.py` prüft die tatsächlich deployten
Flatpak-Commits und trennt das beschreibbare HDD-Profil vom im Sandbox-Mount
schreibgeschützten Snapshot.

Jede Fehlerantwort `{error: str, code: str}`. UI darf keine erfundenen Demo-Inhalte als vorhanden darstellen; leerer Erststart zeigt Setup und konkrete nächste Schritte. Keine externen Fonts/CDNs/Telemetry. CSP self, externe Links nur bewusst geöffnet. Keine Shell-Kommandos aus dem Browser.

Build-Skripte dürfen im aktuellen Container nichts installieren/formatieren. Erstellen reproduzierbare Konfiguration, .deb und Anweisungen. ISO-Build benötigt Debian 13, root, live-build/debootstrap + Netzwerk oder lokalen APT-Spiegel. Keine Behauptung byteidentischer Builds ohne Snapshot+Locknachweis. Buildcontainer/VM empfohlen, interne SSD hat nur128GB; vollständiger ISO-Build auf anderem Rechner.

## Endpunkte der Anwendungsplattform

Das authentifizierte Dashboard verwendet `GET /api/platform/status`, `GET /api/apps?lang=en|de`, `GET /api/search?q=...&lang=en|de` und ausdrücklich `POST /api/platform/migrate` mit optionalem booleschem `restart`. Einträge verwenden `GET/POST /api/apps/<id>/records` und `POST /api/apps/<id>/records/delete`; Schreibvorgänge enthalten `kind`, `id`, `data` und `expected_revision`. Lesezugriffe erstellen keinen Anwendungszustand. Unbekannte/neuere Schemata blockieren Schreibzugriffe.

## Installierte Komponenten, Speicherrichtlinie und lokale Hilfe

Die Paketaufteilung steht in [Komponentenpakete](../profiles/component-packages.json). Der Kern startet ohne optionale Engines. `GET /api/components/runtime` meldet geschützte installierte Manifeste, geprüft gegen die tatsächlich konfigurierten dpkg-Versionen; `GET /api/frontend` listet kompatible mitgelieferte Ansichten. Ein Quellstand ist ausdrücklich gekennzeichnet und zählt niemals als installierte Debian-Abhängigkeit. Eine fehlende Komponente deaktiviert abhängige Ansichten, ohne Ersatzdaten anzulegen. Historische Update-Belege verhindern weiterhin Versionsrückschritte nach Paketentfernung. Inhalts- und ausführbare Komponenten müssen unterschiedliche IDs verwenden.

`offlinewerk memory-policy` und `GET /api/status` melden die Swap-, Ruhezustands- und Speicherabbildregeln des laufenden Rechners. Tresoranlage, Entsperrung und Klartext-Leihdateien, der verwaltete private Browser sowie native Anwendungsstarts setzen diese Regeln voraus. Der verschlüsselte Tresor bleibt auf der registrierten HDD. Herausgebervertrauen und Belege gegen wiederholte alte Updates sind getrennte administratorgeschützte Daten unter `/etc/offlinewerk/` und `/var/lib/offlinewerk/component-updates/`; sie enthalten keinen Tresor-Entsperrschlüssel. Siehe [Speicherschutz](MEMORY_POLICY.de.md).

`GET /api/help/index` listet die mitgelieferte HTML-Hilfe. `/guide/<name>.html` liefert ausschließlich mitgelieferte schreibgeschützte Hilfe mit deaktivierten Skripten. Beliebige Quelldateien oder persönliche HDD-Inhalte werden nicht freigegeben. Das [Release-Nachweisverfahren](maintainers/RELEASE_EVIDENCE.de.md) bindet Freigaben an ein genaues Abbild und Paket; eine Vorlage oder erfolgreiche Quellprüfung erteilt keine Veröffentlichungsgenehmigung.
