# App- und Datenupdates veröffentlichen

[English](PUBLISHING.md) | Deutsch

Ein installiertes OfflineWerk kann signierte App-, Engine- und Datenausgaben
erhalten, ohne sein Betriebssystemabbild neu zu bauen. Eine frische Installation
verwendet ein neu gebautes Image. Bestehende Installationen verwenden einen
kumulativen Updatekanal und behalten ihre persönlichen Datenbanken. Die
[Updateanleitung](../COMPONENT_UPDATES.de.md) beschreibt die Laptopoberfläche und
die Optionen für automatische Prüfung und Inhaltsupdates.

Diese Befehle veröffentlichen **Komponentenreleases**, kein freigegebenes
Betriebssystemrelease oder klinisches Curriculum. Der Publisher erzeugt keine
Prüferfreigabe, qualifiziert keine Hardware und bescheinigt keine inhaltliche
Vollständigkeit korrespondierender Quellen oder Lizenzen.

## Publisher einmalig einrichten

Verwende einen vertrauenswürdigen Wartungsrechner mit Debian-Paketwerkzeugen,
Python 3, `python3-cryptography` und GitHub CLI `gh`. Melde `gh` für
`mauricehuschke/OfflineWerk` mit Contents-Schreibrecht an. Bewahre den privaten
Schlüssel außerhalb von Checkout, Datenplatte und Downloadbundle auf.

```bash
python3 scripts/component-release.py keygen \
  --private /secure/offlinewerk-update-key.pem \
  --public /secure/offlinewerk-update-public.json
```

Das Werkzeug fragt nach einer Passphrase und schreibt einen verschlüsselten
Ed25519-Schlüssel. Sichere den verschlüsselten Schlüssel und schütze die Passphrase
gesondert. Beschaffe/prüfe den angezeigten öffentlichen Fingerabdruck unabhängig.
Setze diesen geprüften Wert unten ein:

```bash
python3 scripts/component-release.py trust-policy \
  --public /secure/offlinewerk-update-public.json \
  --fingerprint "$VERIFIED_FINGERPRINT" \
  --role code --role content --component '*' \
  --output /secure/offlinewerk-update-trust.json
```

Dieses Beispiel autorisiert bewusst einen Schlüssel für sämtlichen Code und alle
Inhalte. Getrennte Schlüssel/Geltungsbereiche sind möglich: Ergänze einen weiteren
unabhängig geprüften öffentlichen Schlüssel mit `--existing POLICY` und einer
neuen Ausgabedatei; signiere jedes Release anschließend mit allen erforderlichen
Rollen. Ein vorhandener Schlüssel kann seine Rechte nicht still erweitern. Eine
Richtlinie enthält ausschließlich öffentliche Schlüssel, Fingerabdrücke, Rollen,
Geltungsbereiche und widerrufene Schlüsselfingerabdrücke.

Übergib diese öffentliche Richtlinie dem Imagebuilder mit `--update-trust`.
Private Schlüssel und Passphrasen gehören nicht hinein. Die Installation dieses
Images richtet das Vertrauen für gewöhnliche Folgeupdates ein; Nutzer müssen
nicht für jedes Update einen neuen Schlüssel eintragen. Siehe
[Imagebau](BUILD.de.md) und [Docker-Bau](DOCKER_BUILD.de.md).

## Geänderte Komponenten versionieren

Erhöhe die ausgewählten Einträge in `profiles/component-packages.json`. Eine
Kernversion ändert auch `src/offlinewerk/__init__.py`. Deklariere API-, Abhängigkeits-
und Zustandsbereiche korrekt. Die aktuellen Codepakete haben Architektur `all`
und werden für amd64 und arm64 geprüft; damit werden keine beliebigen nativen
Binärpakete gebaut.

Geänderte Bytes benötigen eine neue Version. Der Publisher lehnt geänderte
Artefakte mit gleicher Version und Downgrades ab. Neu gebaute Pakete enthalten
genaue Quellenbelege; auch eine unveränderte App kann bei verändertem Quellsnapshot
andere Paketbytes haben. Wähle die tatsächlich zu veröffentlichenden Pakete mit
wiederholtem `--component`, oder erhöhe für einen vollständigen Satz jede
geänderte Paketversion.

Zustandsschema 1 bleibt unterstützt. Beliebige spätere Schemasprünge werden nicht
still akzeptiert. Der paketierte Updater kann eine konkret geprüfte additive
Migration unterstützen; heruntergeladene SQL-Dateien/Skripte sind niemals der
Migrationsweg für Inhalte. Prüfe und teste eine paketierte Migration, bevor ihr
Name und ihr Kompatibilitätsbereich deklariert werden.

Baue den vollständigen Eingabesatz in ein neues oder leeres Ausgabeverzeichnis:

```bash
bash scripts/build-deb.sh /srv/offlinewerk/packages
```

## Bearbeitbare Datenausgaben vorbereiten

Praktische Anleitungen lassen sich unabhängig von ihrer Lese-App veröffentlichen:

```bash
python3 scripts/component-content.py \
  --guide catalogs/instructions/preparedness-basics.json \
  --revision "$REVIEWED_SOURCE_COMMIT" \
  --output /srv/offlinewerk/preparedness-content
```

Das Werkzeug verwendet die genauen Anleitungsbytes, erstellt ein reproduzierbares
ZIP und erfasst Hash/Länge. Ändere die Anleitungsversion, wenn sich ihre Bytes
ändern. Vorhandene Checklisten/Notizen bleiben ausgabegebundene persönliche
Einträge; ein Inhaltsupdate ersetzt ihre Datenbank nicht. Eine klinische Anleitung
benötigt zusätzlich `--approvals` und `--review-trust` mit tatsächlichen unabhängig
geprüften Aussagen. Das Werkzeug erzeugt diese nicht, und gewöhnliche
Publishersignaturen ersetzen sie nicht.

Für andere Datenpakete verwende `--manifest metadata.json --files DATA_DIRECTORY`
anstelle von `--guide`. Das Manifest enthält genau `id`, `app_id`, `version` und
`source`; `source` deklariert `license`, `url` und die passende `revision`. Wähle
eine Inhalts-ID, die sich von ausführbaren Komponenten unterscheidet, sowie eine
vorhandene zuständige App. Diese App benötigt weiterhin einen Leser für das
Datenformat. Generisches Packen macht aus beliebigen Dateien keine interaktive
Anleitung oder Datenbankanbindung. Ausführbare Dateien, Links und unsichere Archive
werden abgelehnt. Jedes ZIP ist höchstens 2 GiB groß und hat höchstens 8 GiB entpackten
Inhalt; Weltkarten/große ZIM-Sammlungen verwenden weiterhin ihre eigenen Downloadwege.

## Kumulatives Release vorbereiten

Lade den aktuellen signierten Kanal samt allen referenzierten Artefakten/Quellen.
Dadurch bleiben Updates auch für Laptops erhalten, die mehrere Releases auslassen:

```bash
python3 scripts/component-publish.py fetch \
  --channel stable --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/previous
```

Nur für das erste Release verwende `--allow-missing`; bei fehlendem Kanal wird
dann kein Ausgabeverzeichnis angelegt. Ein abgelaufener Katalog darf als
signaturgeprüfte historische Grundlage dienen, aber keine neue Installation
autorisieren. Aktuelle Schlüsselwiderrufe gelten weiterhin. Wähle eine neue
positive Sequenz oberhalb der bisherigen Kanalsequenz.

```bash
python3 scripts/component-publish.py prepare \
  --packages /srv/offlinewerk/packages \
  --component library --component media \
  --content /srv/offlinewerk/preparedness-content \
  --previous /srv/offlinewerk/previous \
  --channel stable --sequence 2 --valid-days 90 \
  --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/update-2
```

Lass `--previous` beim ersten Release weg. Dessen Katalog braucht sämtliche
Abhängigkeiten; lass deshalb gewöhnlich auch `--component` weg, um alle Codepakete
einzubeziehen. Für eine reine Datenausgabe entfallen `--packages` und `--component`.
Wiederhole `--content` für mehrere Datenverzeichnisse. Das Ergebnis erhält
unveränderte Komponenten und ihre unveränderlichen URLs, ordnet Abhängigkeiten,
kopiert alle erforderlichen Bytes für USB-Nutzung und enthält genaue
korrespondierende Quellarchive. Es ist weiterhin unsigniert.

Um die Kataloggültigkeit ohne Änderung installierter Komponenten zu erneuern,
übergib nur `--previous`, Kanal, eine höhere Sequenz, Vertrauen und Ausgabe.
Signiere und veröffentliche diesen neuen Katalog gewöhnlich; erhaltene
Artefaktbytes und Versionen ändern sich nicht.

Ziehe konkrete unsichere Versionen mit `--revocations withdrawals.json` zurück,
einer JSON-Liste mit `{id, type, version}`-Einträgen. Veröffentliche erforderlichen
Ersatz im selben Katalog. Widerrufe sammeln sich an; das nächste Release löscht
sie nicht.

## Signieren, prüfen und veröffentlichen

```bash
python3 scripts/component-release.py sign \
  --catalog /srv/offlinewerk/update-2/catalog.unsigned.json \
  --private /secure/offlinewerk-update-key.pem \
  --output /srv/offlinewerk/update-2/catalog.json

python3 scripts/component-publish.py verify \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json

python3 scripts/component-publish.py publish --dry-run \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json
```

Die Signierung fragt nach der Passphrase. Für kontrollierte Automatisierung liest
`--passphrase-file` eine reguläre, nur für ihren Besitzer zugängliche Datei
(0600 oder strenger); Passphrasen gehören niemals in Argumente oder das Repository.
Für eine weitere Signatur signiere die erste Hülle in eine neue Datei und verwende
diese vollständig signierte Hülle anschließend als endgültige `catalog.json`.

Führe vor einer lokalen Veröffentlichung den echten Debian-Lebenszyklus mit einem
unabhängig ausgewählten älteren vollständigen Paketbau und dem signierten
Kandidaten aus:

```bash
docker build --tag offlinewerk-acceptance:local --file docker/acceptance/Dockerfile .
python3 scripts/acceptance-docker.py \
  --baseline /srv/offlinewerk/baseline-packages \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/update-2-acceptance
```

Dies muss echte Installation, signiertes Upgrade, frischen Prozess, Erhalt
persönlicher Daten und Entfernung erfolgreich melden. Der eigene Container hat
während dieses Ablaufs kein Netz. Das ist keine physische Datenträger- oder
Desktop-/polkit-Prüfung. Verwende eine Grundlage unterhalb der Kern-, App- und
Engineversionen des Kandidaten und füge signierte nichtklinische Daten hinzu.
Ein unvollständiger/fehlgeschlagener Lauf ist keine Release-Abnahme.

Nach Prüfung der Artefakte und bestandener Schranke führe den Publish-Befehl ohne
`--dry-run` aus. Der einzelne Publisher prüft Artefakte, startet aber selbst kein
Docker; der unten beschriebene Workflow verlangt diesen Lebenszyklus als Pflicht.
Der Publisher prüft Signaturen, Rollen, Quellen-/Artefakthashes, Debian-Paketidentität,
Abhängigkeitsreihenfolge und beide Architekturen vor einem GitHub-Schreibvorgang.
Anschließend:

1. Erwirbt er `refs/tags/offlinewerk-publish-lock-stable` atomar und prüft erneut
   die Kanalgrundlage. Ein anderer Publisher oder neuerer Stand stoppt den Versuch.
2. Lädt und prüft er `updates-stable-2` als Entwurf. Vorhandene unveränderliche
   Artefakte werden geprüft und niemals überschrieben. Erst das vollständige
   Release wird öffentlich.
3. Ersetzt er `catalog-amd64.json` und `catalog-arm64.json` in `updates-stable`,
   danach die kanonische `catalog.json`. Jeder Alias enthält einen vollständigen
   signierten Katalog.
4. Prüft er alle Aliase und entfernt ausschließlich seine eigene Sperre.

Die Oberfläche findet Updates unter diesen festen URLs:

```text
https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable/catalog-amd64.json
https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable/catalog-arm64.json
```

GitHub bietet keinen atomaren Austausch aller drei Assets. Ein kurzzeitig fehlender
Alias ist ein wiederholbarer Verfügbarkeitsfehler; kein unvollständiger Katalog
wird vertrauenswürdig. Nach einem Uploadfehler bleibt der vorherige Kanal oder
eine fortsetzbare Teilveröffentlichung. Wiederhole dasselbe geprüfte Bundle. Hat
ein anderes Release den Kanal weitergeschaltet, lade dessen Stand und bereite eine
höhere Sequenz vor. Bleibt nach einem Publisherabsturz eine Sperre zurück, prüfe
den Lauf und stelle sicher, dass kein Publisher aktiv ist, bevor ein Administrator
diesen konkreten Sperr-Ref löscht; brich fremde Sperren nie automatisch auf.

Das vollständige geprüfte Verzeichnis kann auch per USB übertragen werden.
Veröffentlichen installiert nichts auf einem Laptop. Codeinstallation behält ihre
Administratorautorisierung; automatische Datenupdates folgen der Nutzerrichtlinie.

## Optionaler GitHub-Actions-Workflow

Der manuelle Workflow `Publish signed OfflineWerk components` verwendet dieselben
Werkzeuge. Richte einmalig die Umgebung `offlinewerk-publishing` mit einem Prüfer
und folgenden Werten ein:

| Einstellung | Inhalt |
|---|---|
| Variable `OFFLINEWERK_UPDATE_TRUST_JSON` | Dieselbe unabhängig geprüfte öffentliche Richtlinie wie beim Imagebau |
| Secret `OFFLINEWERK_SIGNING_KEY_PEM` | Verschlüsselter privater PEM-Schlüssel; niemals der öffentliche Datensatz |
| Secret `OFFLINEWERK_SIGNING_PASSPHRASE` | Dessen Passphrase |

Starte nur geprüfte Repository-Stände. Wähle Kanal, nächste Sequenz, ausgewählte
Komponenten-IDs (`all`, eine ausdrückliche Liste oder `none` für reine Datenupdates)
und ob enthaltene nichtklinische Anleitungsausgaben einbezogen werden.
`baseline_commit` ist ein genauer unabhängig geprüfter älterer Quellcommit;
standardmäßig gilt die vollständige M9-/0.2.0-Grundlage. Sie wird gesondert gebaut,
und der echte Offline-Debian-Paketlebenszyklus muss vor jedem Release-Schreibvorgang
bestehen. Der erste Kandidat muss Kern, eine App und eine Engine aktualisieren
und Daten enthalten; spätere kumulative Kandidaten erhalten diese Upgrades auch
bei Änderung nur einer Datenausgabe. Eine Änderung der ältesten unterstützten
Grundlage ist eine ausdrückliche Kompatibilitätsentscheidung.

`first_release` muss ausdrücklich gesetzt werden; `dry_run` ist standardmäßig true.
Ein Probelauf baut/signiert/prüft, führt die Lebenszyklus-Pflichtprüfung aus und
sichert Artefakte, veröffentlicht aber kein GitHub Release. Fehlendes Docker oder
ein fehlerhafter Lebenszyklus sperren beide Modi; daraus wird kein erfolgreich
übersprungener Test. Ein gewöhnlicher Lauf verwendet begrenztes
Contents-Schreibrecht sowie Workflow-Parallelitätsschutz und
Repository-Sperre. Kein Workflow startet bei Push oder PR.

Private Schlüsseldateien liegen ausschließlich in einem privaten temporären
Verzeichnis und werden nach dem Schritt entfernt. Die Signierumgebung wird vor
git-/gh-Unterprozessen entfernt; privates Material gelangt nicht ins Artefakt.
Fehlende Secrets oder Vertrauen führen ausdrücklich zum Fehler. Wer verschlüsselten
Schlüssel und Passphrase in derselben CI-Umgebung hält, vertraut dieser Umgebung
Signierrechte an; verwende den lokalen Offline-Signierweg, wenn das nicht deiner
Publisher-Richtlinie entspricht.

## Schlüssel ohne Neuinstallation wechseln oder widerrufen

Gewöhnliche Releases verwenden vorhandenes Vertrauen. Ein neuer Vertrauensanker
wird niemals aus einem ungeprüften/selbstsignierten Feed übernommen. Erzeuge und
prüfe bei Rotation den neuen öffentlichen Schlüssel unabhängig und trage ihn auf
bestehenden Hosts mit dem Administratorbefehl `component-release.py enroll` aus
der [Komponentenintegration](COMPONENT_UPDATES.de.md) ein. Liefere neue Images mit
der überlappenden Richtlinie aus und signiere Übergangskataloge mit beiden
autorisierten Schlüsseln. Widerrufe den alten Schlüssel erst nach der
Übergangsphase auf Hosts und in der Publisher-/Imagerichtlinie. Ein Host, der die
Eintragung verpasst hat, benötigt den geprüften öffentlichen Datensatz und die
Administratoreintragung (USB genügt), keine Betriebssystemneuinstallation.
Unbeaufsichtigte entfernte Vertrauensankerrotation ist nicht implementiert.

## Prüfumfang

Die Publikationstests verwenden echte verschlüsselte Ed25519-Signaturen, kleine
echte Debian-Pakete und bearbeitbare ZIP-Daten. Sie prüfen das Nachholen verpasster
Releases, Ablehnung gleicher Version mit anderen Bytes/Downgrades, fehlende oder
veränderte Quellen, Geheimnisdateirechte, Kanalrennen, exklusive Sperren,
unterbrochene Uploads und Wiederholung. GitHub-Schreibvorgänge verwenden ein
ausdrückliches API-Testdouble; ein produktives Release/ein produktiver Schlüssel
oder ein tatsächlich ausgeführter Workflow wird nicht behauptet. Die Docker-Schranke
ist ausführbar, wurde durch das Einchecken des Workflows aber noch nicht ausgeführt.
Physische Hardware und vollständige Imageinstallation haben eigene Abnahmen.

Primäre API-Referenzen: [GitHub Releases](https://docs.github.com/en/rest/releases/releases),
[Release-Assets](https://docs.github.com/en/rest/releases/assets) und
[Git-Referenzen](https://docs.github.com/en/rest/git/refs).
