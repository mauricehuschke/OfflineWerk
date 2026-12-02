# Komponentenformat und Administration von Updates

[English](COMPONENT_UPDATES.md) | Deutsch

## Umgesetzte Grenze

Der Updater implementiert unabhängige signierte Komponentenkataloge, lokale/USB-
Pakete, fortsetzbare GitHub-Release-Downloads, Kompatibilitätsprüfungen,
SQLite-Sicherungen, unveränderliche Inhaltsausgaben, Schutz gegen wiederholte
ältere Metadaten und Wiederaufnahme unterbrochener Transaktionen. Die
[Benutzeranleitung](../COMPONENT_UPDATES.de.md) enthält Betriebsbefehle.

Code bleibt als Paket auf der Systemplatte. Inhalte und persönliche Daten bleiben
auf dem registrierten externen Datenträger. Inhaltsarchive dürfen kein Python,
JavaScript, Shellskripte, HTML, native Programme oder beliebige Migrations-Hooks
installieren. `migration: none` erhält die Datenbank. Der geprüfte, nur für Code
zugelassene Selektor `app-state-index-v1` ergänzt einen Index ohne Änderung von
Schema 1. Unbekannte Selektoren und inkompatible Schemaänderungen werden abgelehnt.
Die Wiederaufnahme setzt Aktivierung fort; sie
stellt nie automatisch eine alte persönliche Datenbank zurück.

Die [Komponentenpaketierung](COMPONENT_PACKAGES.de.md) erzeugt 17 unabhängige
Debian-Pakete mit eindeutiger Dateizuordnung. Der [Publisher](PUBLISHING.de.md)
bereitet kumulative App-/Engine-/Inhaltskataloge vor, signiert sie mit ausdrücklich
eingerichteten Schlüsseln und veröffentlicht unveränderliche GitHub-Artefakte
sowie feste Kanalaliase. Allein die Installation dieser Software erzeugt keinen
produktiven Signierschlüssel und kein Release.

## Einbindung in Pakete

Der laufende Manager benötigt Debians `python3-cryptography`; die Autorisierung
ausführbarer Updates benötigt `pkexec` und den systemd-Benutzermanager.
Installiere diese root-eigenen Ressourcen mit dem Paket:

| Repository-Pfad | Installierter Pfad | Modus |
|---|---|---|
| `packaging/bin/offlinewerk-components` | `/usr/bin/offlinewerk-components` | `0755` |
| `packaging/helpers/offlinewerk-component-install` | `/usr/lib/offlinewerk/offlinewerk-component-install` | `0755` |
| `packaging/polkit/org.offlinewerk.components.policy` | `/usr/share/polkit-1/actions/org.offlinewerk.components.policy` | `0644` |
| `profiles/components-trust.json` | `/etc/offlinewerk/components-trust.json` | `0644`, erhaltene Konfigurationsdatei |
| `scripts/component-release.py` | `/usr/share/offlinewerk/scripts/component-release.py` | `0644` |

Ersetze hinterlegte Vertrauensschlüssel bei einem Upgrade nie durch die leere
Vorlage. Kein Testschlüssel gehört in die ausgelieferte Vertrauensdatei. Der
privilegierte Helfer erhält genau einen Positionsparameter: den absoluten
Paketverzeichnispfad. Ein ausgewähltes Update bindet außerdem
`--catalog-sha256` und `--components` an den vollständigen signierten Katalog;
beides kann weder signierte Metadaten ändern noch ein nicht deklariertes Paket
auswählen. Er bietet keine Überschreibung von Befehl, Vertrauenspfad,
Zustandspfad oder Staging-Pfad.

Der gehärtete Webdienst behält `NoNewPrivileges=true`. Er ruft einen festen
`systemd-run --user --wait --pipe --collect --quiet`-Befehl auf, der den
Benutzermanager mit `pkexec` und dem festen Helfer beauftragt. Der Helfer prüft
root-eigene Vertrauens- und Wiederholungsschutzdaten unabhängig, kopiert
Nutzdateien in geschütztes SSD-Staging, prüft Hashes erneut, kontrolliert
Debian-Control-Felder, simuliert Abhängigkeitsauflösung, installiert mit
`apt-get --no-download --no-remove` und prüft die genau konfigurierte Version
über `dpkg-query`. Eine aktive Desktopsitzung braucht `auth_admin`.
Eine allgemeine root-Shell wird nicht bereitgestellt.

## Signiertes Format

Ein Paketverzeichnis enthält `catalog.json` und die benannten regulären
Artefaktdateien. Ein äußeres Archiv muss nicht entpackt werden. Der Umschlag hat
genau `signed` und `signatures`. Jede Signatur besitzt `key_id` und eine
Base64-`signature`. Die Ed25519-Schlüssel-ID ist der kleingeschriebene SHA-256 der
32 rohen öffentlichen Schlüsselbytes.

Signiert werden genau die UTF-8-Bytes von Pythons
`json.dumps(signed, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
allow_nan=False)`. Doppelte JSON-Schlüssel und nicht unterstützte Katalogfelder
werden abgelehnt. Das Kataloglimit beträgt 2 MiB. Das `signed`-Objekt enthält:

| Feld | Vertrag |
|---|---|
| `schema_version` | Ganzzahl `1` |
| `repository` | Genau `mauricehuschke/OfflineWerk` |
| `channel` | Stabile kleingeschriebene Kennung; jeder Kanal hat eine eigene steigende Sequenz |
| `sequence` | Positive Ganzzahl; gleiche Sequenz nur bei bytegleicher kanonischer signierter Metadatenrepräsentation |
| `issued_at`, `expires_at` | UTC-Unixsekunden; Ausgabe höchstens fünf Minuten nach lokaler Zeit; maximale Gültigkeit 366 Tage |
| `components` | Geordnete Installationsliste mit höchstens 256 Einträgen; Abhängigkeitsreihenfolge ist relevant |
| `revoked` | Liste von `{id, type, version}`-Rücknahmen mit höchstens 1.024 Einträgen |

Jede Komponente deklariert:

| Feld | Vertrag |
|---|---|
| `id`, `app_id` | Gültige stabile Kennungen; app_id wählt das zugehörige Datenbank-/Paketverzeichnis |
| `type` | `core`, `application`, `connector` oder `content` |
| `version` | Begrenzter dateinamensicherer Versionstext, verglichen nach Debian-Versionssemantik |
| `architectures` | Nichtleere Teilmenge von `amd64`, `arm64`, `all` |
| `base` | `debian-13` |
| `core_api`, `data_layout` | Inklusive `[minimum, maximum]`-Bereiche; umgesetzte Basis ist Core-API 1, Struktur 2 |
| `state_schema` | Bereiche `read`, `write` sowie `after`; aktuelle Anwendungsbasis ist 1 ohne automatische Schemaänderung |
| `content_schema` | Für Inhaltscontainer erforderliche Ganzzahl `1`; App-Leser prüfen zusätzlich ihre eigenen Lektions-/Datenbankformate |
| `dependencies` | Geordnete Voraussetzungen `{id, minimum, maximum?}`; fehlende/inkompatible Abhängigkeiten verhindern Aktivierung |
| `requires_capabilities` | Optionale Teilmenge von `sqlite-app-state-v1`, `data-layout-v2`, `ed25519-components-v1`, `local-http-v1` |
| `migration` | `none` oder ausgelassen, oder das geprüfte, nur für Code erlaubte `app-state-index-v1`; beliebiger Code, durch Inhalte ausgelöste Migrationen und unbekannte Selektoren werden abgelehnt |
| `artifact` | Eindeutiger Basisdateiname `file`, genaue `bytes`, kleingeschriebener SHA-256 `sha256`, optionale GitHub-Release-HTTPS-`url` |
| `source` | Nichtleere `license`, `url` und genaue `revision`; Herausgeberdeklaration, keine automatische rechtliche/Lizenzfreigabe |
| `package` | Für ausführbare Komponenten erforderliche genaue Debian-Identität |

Die Paketzuordnung ist fest:

| Komponente | Debian-Paket |
|---|---|
| `type: core` | `offlinewerk` |
| `type: application`, `id: media` | `offlinewerk-app-media` |
| `type: connector`, `id: onedrive` | `offlinewerk-connector-onedrive` |
| `type: content` | Kein Debian-Paket; geprüftes `.zip` auf der HDD |

Bei ausführbaren Artefakten müssen die Control-Felder `Package`, `Version` und
`Architecture` den signierten Metadaten entsprechen. Unabhängige
Softwareversionen sind keine Abbildversionen. Eine Paketabhängigkeit von Inhalten
lässt sich nicht allein aus root-eigenem Codezustand ableiten; halte die
Abhängigkeitsauflösung ausführbarer Komponenten in Debian-/Codepaketen und prüfe
die Inhaltsbereitschaft innerhalb der App.

Ein Artefakt ist kleiner als 2 GiB. Die ZIP-Erweiterung ist auf 8 GiB und ein
begrenztes Dateiinventar beschränkt; symbolische Links, Pfadausbrüche, doppelte
Namen, nicht unterstützte Endungen und ausführbare Einträge werden abgelehnt.
Dieser Transport macht ein Weltkartenarchiv nicht zu einem kleinen Artefakt:
Der bestehende Weltkartenbezug bleibt getrennt. Größere Komponentensammlungen
brauchen mehrere geprüfte Pakete oder ein späteres signiertes Teilformat.

## Schlüssel und ausdrückliche Vertrauenskonfiguration

Nutze das Signierwerkzeug auf einem getrennten Herausgeberrechner. Es erzeugt
einen verschlüsselten privaten Ed25519-Schlüssel; keine Passphrase wird als
Befehlsargument übergeben:

```bash
python3 scripts/component-release.py keygen --private "$SIGNING_KEY_PATH" --public release-public.json
```

Setze `SIGNING_KEY_PATH` auf einen privaten absoluten Pfad außerhalb des
Repositorys. Bewahre den privaten Schlüssel offline und gesichert auf. Übertrage nur den
öffentlichen Datensatz auf Hosts. Beziehe seinen Fingerabdruck über einen
unabhängig vertrauenswürdigen Weg. Ein Administrator hinterlegt nur die
benötigte Rolle und den Komponentenbereich:

```bash
sudo python3 /usr/share/offlinewerk/scripts/component-release.py enroll --public /media/you/TRANSFER/release-public.json --fingerprint "$VERIFIED_FINGERPRINT" --role content --component preparedness
```

Verwende für Software einen getrennten Schlüssel und `--role code`.
`--component '*'` erteilt eine Rolle für alle Komponenten-IDs und sollte eine
bewusste Administratorentscheidung sein. Ein bereits hinterlegter Schlüssel
bekommt keine zusätzlichen Rollen ohne Hinweis. Widerruf:

```bash
sudo python3 /usr/share/offlinewerk/scripts/component-release.py revoke --fingerprint "$VERIFIED_FINGERPRINT"
```

Ein Herausgeber signiert den vorbereiteten Katalog erst, wenn alle referenzierten
Artefakte sowie Quellen-/Lizenzangaben endgültig sind:

```bash
python3 scripts/component-release.py sign --catalog unsigned-catalog.json --private "$SIGNING_KEY_PATH" --output catalog.json
```

Für die zweite Rollensignatur übergib den ersten Umschlag als `--catalog` und
verwende einen anderen Ausgabedateinamen. Veröffentliche den fertigen Umschlag
zusammen mit seinen genauen Artefakten. Erfundene Artefakthashes oder Release-URLs
sind nicht zulässig. Vertrauensdaten liegen root-eigen unter
`/etc/offlinewerk/components-trust.json`; ein beschreibbarer HDD-Katalog kann sie
nicht verändern. Widerrufene Schlüssel dürfen keine neuen Updates autorisieren.

## Zustand und Wiederaufnahme

Der HDD-Zustand liegt in `system/updates/components.json`, das dauerhafte Journal
in `system/updates/transaction.json`. Unveränderliche Ausgaben liegen unter
`apps/<app-id>/packs/<component-id>/<version>/`, mit getrenntem `active.json`-
Zeiger und Nachweis je Datei. App-Leser verwenden
`ComponentUpdater.active_content(component_id)`, um zurückgezogene Ausgaben
abzulehnen. Allein der Ablauf von Updatemetadaten entfernt keine installierten
Inhalte.

Vor Aktivierung sichert die SQLite-Backup-API die Hauptdatenbank der Anwendung
und ihre Konnektorinstanz-Datenbanken unter
`recovery/components/<transaction>/<app-id>/`. Sicherungen bestehen
Integritätsprüfungen und werden atomar fertiggestellt. Wiederholte Wiederaufnahme
erhält die ursprüngliche Sicherung, auch wenn der Nutzer inzwischen neue
persönliche Daten ergänzt hat. Es gibt keine automatische Sicherungsbereinigung.

Der root-Helfer speichert unter `/var/lib/offlinewerk/component-updates/` nur
minimale Software-Nachweise und Daten gegen die Wiederholung älterer Metadaten.
Nutzerbeschreibbarer HDD-Zustand kann diese Untergrenze für Codeupdates nicht
senken. APT arbeitet über beliebige Paketwartungsskripte hinweg nicht
transaktional; unterbrochene Installationen können ausdrückliche Paketreparatur
benötigen. Der Helfer meldet Erfolg erst nach genauen Paketzustandsprüfungen.

Wiederaufnahme prüft das ursprüngliche Paket erneut. Ein abgelaufenes Paket darf
keine neuen Schritte aktivieren. Ausdrücklicher Abbruch mit Transaktions-ID
erhält angewendete Änderungen, gleicht geprüfte aktive Inhalte ab und erlaubt
einen neuen freigegebenen Katalog. Er installiert keinen alten Code und setzt
keine persönlichen Datenbanken zurück. Alte Inhaltsausgaben und Sicherungen
benötigen eine bewusste Aufbewahrungsentscheidung; der Updater löscht sie niemals,
um Platzmangel zu verschleiern.

## Prüfung und verbleibende Abnahme

Die gezielte Suite prüft echte Ed25519-Verifikation, SQLite-Sicherung, begrenzte
ZIP-Extraktion, Unterbrechung der Aktivierung, Erhalt späterer Nutzeränderungen,
Wiederholungen, Signierrollen, Ablauf, inkompatible Schemata/Abhängigkeiten,
Rücknahme, Ablehnung bei voller Platte und Prüfung fortgesetzter Bytes. Der Test
der privilegierten Transaktion baut ein echtes Debian-Paket und prüft seine
Control-Daten, ersetzt aber APT, Privileg- und Host-Basisprüfungen innerhalb
privater temporärer Verzeichnisse. Er installiert keine Software auf dem
Prüfrechner.

Unabhängige Paketdateizuständigkeit wird durch tatsächlichen Paketbau und
Extraktion geprüft. Die Veröffentlichung verwendet echte signierte Artefakte
mit einem kontrollierten GitHub-API-Testdouble; eine tatsächliche
Projektveröffentlichung und polkit-Desktopabfragen benötigen weiterhin ihre
eigene Abnahme. Reale Debian-Installation und PC-/Pi-Hardwarebelege sind von
diesen Prüfungen getrennt. Fehlendes produktives Vertrauen ist sichtbar und
blockiert Komponentenupdates; Tests begründen keine Veröffentlichungsidentität.

Primärquellen:

- [Ed25519-Verifikation und Serialisierung](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ed25519/)
- [Optionen von apt-get in Debian trixie](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)
- [SQLite Online Backup API](https://www.sqlite.org/backup.html)
- [pkexec-Autorisierung](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html)
