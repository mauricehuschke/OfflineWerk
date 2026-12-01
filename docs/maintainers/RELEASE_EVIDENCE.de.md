# Nachweise zur Release-Prüfung verifizieren

[English](RELEASE_EVIDENCE.md) | Deutsch

`scripts/release-evidence.py` prüft Signaturen von Prüfern, deren aktuelle
Berechtigung, erforderliche Prüffälle und die Unversehrtheit unterstützender
Dateien für ein genau bestimmtes Release-Bundle. Es führt **keine** Hardwaretests
aus, beweist nicht deren Durchführung, bestätigt keine Quellenvollständigkeit,
gibt keine medizinischen Inhalte frei und veröffentlicht kein Release.

`profiles/release-trust.json` im Repository enthält absichtlich keine
vertrauenswürdigen Prüfschlüssel. Eine Verifikation mit dieser Richtlinie schlägt
fehl. Trage dort keine Testschlüssel ein und leite aus einem
Komponenten-Veröffentlichungsschlüssel keine Berechtigung zur Release-Prüfung ab.

## Ein abgeschlossenes, unverändertes Bundle vorbereiten

Führe die folgenden Befehle in einem unabhängig vertrauenswürdigen
OfflineWerk-Checkout unter Linux mit Python 3 und dem Debian-Paket
`python3-cryptography` aus. Verifier und Hardwarekriterien müssen aus diesem
vertrauenswürdigen Checkout stammen, nicht aus einem ungeprüften Download,
dessen Vertrauenswürdigkeit du gerade untersuchst.

Schließe zuerst den [Distributionsbuild](BUILD.de.md) ab. Sein Bundle muss
Folgendes enthalten:

- `release.json`, das darin deklarierte Image und alle deklarierten Quellartefakte;
- englische/deutsche Downloadseiten und Installationsseiten an den angegebenen Pfaden;
- `metadata/hardware-targets.json`, bytegenau passend zum unabhängig geprüften Profil;
- `metadata/source-inputs.json`, `packages.tsv`, `components.json`,
  `source-closure.json` und `memory-policy.json`, jeweils unter `metadata/`.

Der Marker für einen laufenden Build darf nicht mehr vorhanden sein. Symbolische
Links, Hardlinks und Spezialdateien werden abgelehnt. Halte das Bundle während
Prüfung und Verifikation unverändert. Der Verifier hasht sämtliche Dateien,
einschließlich nicht eigens aufgelisteter Metadaten, Dokumentation, Prüfsummen
und Signaturen. Eine zusätzliche Datei oder andere JSON-Leerzeichen ändern die
Bundle-Identität. Verzeichnisinhalt und Dateiidentitäten werden erneut geprüft,
um Änderungen während der Verifikation zu erkennen.

Bewahre Nachweise und Berichte außerhalb des Bundles auf. Nachweis- und
Bundle-Verzeichnis dürfen nicht ineinander liegen. Verwende direkte Pfade ohne
symbolische Links in übergeordneten Verzeichnissen und ohne `..`. Bereite zum
Beispiel nach Eingabe des echten Bundle-Pfads einen Prüfbereich vor:

```bash
read -r -p "Absoluter Pfad zum abgeschlossenen Bundle: " BUNDLE
REVIEW_BASE="$HOME/offlinewerk-release-review"
umask 077
mkdir -p "$REVIEW_BASE/records/proofs" "$REVIEW_BASE/reports" "$REVIEW_BASE/keys"
```

Dieser Verzeichnisname ist ein Beispiel und kein vorgeschriebener Speicherort
für private Schlüssel. Signaturschlüssel gehören auf den geschützten
Signierrechner des verantwortlichen Prüfers. Das Werkzeug ändert das Bundle
nicht und erstellt keine fehlenden Ausgabeverzeichnisse. Es veröffentlicht
vollständiges JSON atomar und exklusiv: Eine vorhandene Datei oder ein Link ist
ein Fehler. Verwende für jeden Ersatzbericht einen neuen Ausgabenamen.

## Echte Prüfschlüssel und eine ausdrückliche Vertrauensrichtlinie erstellen

Verwende den vorhandenen Signaturschlüssel-Generator. Er erstellt einen echten,
mit einer Passphrase verschlüsselten Ed25519-Schlüssel; er trägt keine
Release-Berechtigung ein:

```bash
python3 -I scripts/component-release.py keygen \
  --private "$REVIEW_BASE/keys/hardware-reviewer.pem" \
  --public "$REVIEW_BASE/keys/hardware-reviewer.public.json"
```

Der Release-Prüfer führt denselben Befehl auf seinem eigenen Signierrechner mit
`release-reviewer.pem` und `release-reviewer.public.json` aus. Übertrage nur die
öffentlichen Einträge auf den Verifikationsrechner. Wenn eine Person ausdrücklich
für beide Rollen berechtigt ist, belegen getrennte Schlüssel trotzdem keine
unabhängige Prüfung durch mehrere Personen. Halte private Schlüssel ausschließlich
für ihren Eigentümer zugänglich und außerhalb von Quellarchiven, Bundles und
Prüfprotokollen.

Prüfe jeden öffentlichen Fingerabdruck über einen unabhängig vertrauenswürdigen
Kanal. Der Fingerabdruck ist der SHA-256 des rohen öffentlichen 32-Byte-Schlüssels,
nicht seiner JSON-Datei. Das folgende Erstellungsbeispiel liest die echten
öffentlichen Einträge, prüft die von dir angegebenen Fingerabdrücke und schreibt
eine neue Richtlinie. Es berechtigt den Hardwareschlüssel nur für `thinkpad-x270`,
den Release-Schlüssel nur für `release` und lässt beide nach 30 Tagen ablaufen.
Berechtige bei einem Pi-Bundle `raspberry-pi-4b` und `raspberry-pi-5` ausdrücklich
nur dann, wenn diese Geltungsbereiche freigegeben wurden. Erweitere sie nicht
automatisch.

```bash
read -r -p "Unabhängig geprüfter Fingerabdruck des Hardwareprüfers: " HW_FINGERPRINT
read -r -p "Unabhängig geprüfter Fingerabdruck des Release-Prüfers: " RELEASE_FINGERPRINT
python3 -I - "$REVIEW_BASE/keys/hardware-reviewer.public.json" "$HW_FINGERPRINT" \
  "$REVIEW_BASE/keys/release-reviewer.public.json" "$RELEASE_FINGERPRINT" \
  "$REVIEW_BASE/reviewer-trust.json" <<'PY'
import importlib.util
import time
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("evidence", "scripts/release-evidence.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
keys = []
for path, expected, role, targets in (
    (sys.argv[1], sys.argv[2], "hardware", ["thinkpad-x270"]),
    (sys.argv[3], sys.argv[4], "release", ["release"]),
):
    public = helper.read(path)
    if set(public) != {"id", "public_key"} or public["id"] != expected:
        raise SystemExit("Der unabhängig geprüfte Fingerabdruck stimmt nicht überein")
    keys.append({**public, "roles": [role], "targets": targets,
                 "expires_at": int(time.time()) + 30 * 86400})
policy = {"schema_version": 1, "repository": helper.REPOSITORY,
          "keys": keys, "revoked_key_ids": []}
known = {row["id"] for row in helper.read("profiles/hardware-targets.json")["targets"]}
helper.validate_trust(policy, known)
helper.write_new(Path(sys.argv[5]), policy)
print("Neue Richtlinie zur unabhängigen Prüfung geschrieben; Repository-Vertrauen blieb unverändert.")
PY
```

Prüfe die erzeugte Richtlinie, bevor du sie mit `--trust` auswählst. Dieser Befehl
ändert weder die Repository-Richtlinie noch das Update-Vertrauen eines
installierten Systems. Geltungsbereichslisten müssen nicht leer, eindeutig und
ausdrücklich sein; Platzhalter und unbekannte Ziele werden abgelehnt. Rollen
sind `hardware` und `release`. Das Ablaufdatum ist ein ganzzahliger Unix-Zeitstempel.
Der öffentliche Schlüssel muss zu seinem Fingerabdruck passen. Fehlerhafte
Einträge an beliebiger Stelle machen die Richtlinie ungültig, auch wenn ein
anderer Schlüssel sonst verifizieren würde.

Zum Widerruf eines Prüfers trägst du dessen exakten Fingerabdruck in
`revoked_key_ids` einer neuen, geprüften Richtlinienfassung ein und verwendest
diese bei weiteren Verifikationen. Behalte Widerrufe beim Entfernen alter
Schlüsseleinträge bei. Abgelaufene und widerrufene Schlüssel können alte
Bestätigungen unter der aktuellen Richtlinie nicht qualifizieren. Dies ist eine
Schranke nach aktuellem Vertrauen, kein Archivvalidierungsdienst. Prüfe Änderungen
an Ablaufdaten und Geltungsbereichen bewusst.

## Bestätigungen vorbereiten und vervollständigen

Erzeuge unsignierte Vorlagen. Jeder Fall beginnt mit `not-run`; Prüfer und
Prüfzeit bleiben leer, und es wird kein beobachtetes Gerät erfunden:

```bash
python3 -I scripts/release-evidence.py template --bundle "$BUNDLE" \
  --kind hardware --target thinkpad-x270 \
  --output "$REVIEW_BASE/records/thinkpad-x270-draft.json"
python3 -I scripts/release-evidence.py template --bundle "$BUNDLE" \
  --kind release --output "$REVIEW_BASE/records/release-draft.json"
```

Erzeuge für `raspberrypi-arm64` je eine Hardwarevorlage für `raspberry-pi-4b`
und `raspberry-pi-5` sowie eine Release-Vorlage. Kandidaten-IDs müssen exakt zum
geprüften Hardwareprofil für die Bundle-Architektur passen. Ein fehlender Kandidat
blockiert; Nachweise für ein anderes Modell ersetzen ihn nicht.
`--profiles /absoluter/pfad/zum/geprueften-profil.json` kann ein unabhängig
geprüftes Profil auswählen; dessen Bytes müssen exakt der mitgelieferten Kopie
entsprechen.

Führe die [Hardware-Abnahmefälle](HARDWARE_ACCEPTANCE.de.md) und die zusätzlichen
Fälle jeder Vorlage durch. Erfasse tatsächlich beobachtetes Modell, Speicher,
Systemmedium, Datenmedium, Firmware, Grafik und USB-Gehäuse ohne private
Seriennummern. Zusätzliche Fälle betreffen Codecs/VLC, ersten und inkrementellen
Cloud-Abgleich, die Freigabesperre für Erste Hilfe, den Lebenszyklus von
Zugangsdaten, Paketinstallation/-aktualisierung/-entfernung, Three.js mit WebGL 2
und 2D-Alternative, Hashes installierter Komponentenmanifeste sowie die
Speicherrichtlinie. Prüfe bei der Speicherrichtlinie persistenten Swap,
Ruhezustand und Speicherabbilder auf dem installierten Zielgerät, einschließlich
`LimitCORE=0`; ein Nachweis der Image-Konfiguration belegt das Laufzeitverhalten
nicht ausreichend.

Die Release-Prüfung behandelt gesondert Quellenvollständigkeit und
Quellnachweise, Lizenzen/Namensnennungen, Komponenten-/Versionskonsistenz,
Wiederherstellungsmedien, beide Sprachen, Signaturen/Prüfsummen und die
Speicherrichtlinie. Vergleiche die tatsächlich installierten Komponentenmanifeste
mit `metadata/components.json` und untersuche Quellen- und
Speicherrichtliniennachweise. Ihre bloße Existenz ist keine abgeschlossene Prüfung.

Bearbeite jeden Entwurf anhand der tatsächlichen Beobachtungen:

- Setze `reviewer` auf den tatsächlich verantwortlichen Prüfer und `checked_at`
  auf den wirklichen Prüfzeitpunkt als ganzzahlige Unix-Sekunden. Er darf nicht
  vor dem Build oder mehr als fünf Minuten nach der aktuellen Uhrzeit des
  Verifiers liegen.
- Verwende `physical-hardware` für Hardwareeinträge und `release-review` für
  Release-Einträge. Fixture-, Simulator-, VM- und `not-run`-Umgebungen werden
  abgelehnt.
- Setze einen erforderlichen Fall erst nach Durchführung und Prüfung auf
  `passed`. Füge mindestens eine nicht leere Nachweisdatei mit einem Pfad relativ
  zu `records/` und ihrem exakten SHA-256 in Kleinbuchstaben hinzu. Verwende
  `sha256sum` auf diesen echten Dateien.
- Halte Einschränkungen offen fest. Der Verifier bewahrt den Text auf, kann aber
  nicht beurteilen, ob eine öffentliche Aussage dadurch unangemessen wird. Ein
  fehlender oder gescheiterter Pflichtfall lässt sich nicht durch eine
  Einschränkung erlassen oder aus der Vorlage entfernen.

Kein mitgelieferter Befehl setzt Fälle gesammelt auf `passed`. Eine
Vorlagenerstellung ist keine Testdurchführung. Der Signierbefehl lehnt
unvollständige Angaben ab und kann keine bestandene Release-Prüfung signieren,
solange der unveränderliche Quellenvollständigkeitsnachweis blockiert ist.

## Die abgeschlossenen Angaben signieren

Jeder Prüfer signiert seine abgeschlossenen Angaben auf seinem eigenen
Signierrechner, nachdem er Bundle und unterstützende Nachweise geprüft hat. Der
Schlüssel muss verschlüsseltes PKCS8-Ed25519 sein, dem aktuellen Benutzer gehören
und ohne Gruppen-/Fremdrechte vorliegen. Die Passphrase wird interaktiv abgefragt;
schreibe sie nicht in ein Befehlsargument oder Protokoll.

```bash
python3 -I scripts/release-evidence.py sign --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --attestation "$REVIEW_BASE/records/thinkpad-x270-draft.json" \
  --private "$REVIEW_BASE/keys/hardware-reviewer.pem" \
  --output "$REVIEW_BASE/records/thinkpad-x270.json"
python3 -I scripts/release-evidence.py sign --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --attestation "$REVIEW_BASE/records/release-draft.json" \
  --private "$REVIEW_BASE/keys/release-reviewer.pem" \
  --output "$REVIEW_BASE/records/release.json"
```

Dateinamen der signierten Hardwarehüllen bestehen aus der exakten Kandidaten-ID
plus `.json`; die Release-Prüfung heißt `release.json` im Nachweisverzeichnis.
Halte beide vom `release.json`-Manifest des Bundles getrennt. Der Signierer prüft
Bundle-Identität, Profil, Pflichtfälle und Nachweishashes erneut, bevor er eine
signierte Hülle veröffentlicht. Eine Signatur verleiht für sich kein Vertrauen;
die ausgewählte unabhängige Richtlinie entscheidet, welche Rolle und welches
Ziel der Schlüssel vertreten darf.

## Den Bericht verifizieren und auswerten

```bash
python3 -I scripts/release-evidence.py verify --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --trust "$REVIEW_BASE/reviewer-trust.json" \
  --output "$REVIEW_BASE/reports/verification-1.json"
```

Exitstatus 0 bedeutet, dass die Bestätigungs-/Integritätsschranke ohne
ausgewiesenen Quellenblocker bestanden wurde. Exitstatus 2 bedeutet blockiert
oder ungültige Eingabe. Ein vollständiger Lauf mit fehlenden oder ungültigen
Bestätigungen schreibt einen blockierten Bericht. Fehlerhafte Eingaben, eine
leere/ungültige Vertrauensrichtlinie, geänderte Bundle-Dateien oder unsichere
Ausgabepfade können vor dem Schreiben eines Berichts abbrechen; lies die
Standardfehlerausgabe. Vorhandene Ausgaben werden nie überschrieben. Bewahre
Berichte außerhalb des Bundles auf und wiederhole die Verifikation nach jeder
Vertrauensänderung.

Der Bericht unterscheidet `attestation_gate_passed` von `release_gate_passed`.
Letzteres erfordert zusätzlich vollständige Quellen, leere Quellenblocker und
vollständige Statuswerte der eigenen/APT-/Drittanbieter-Quellnachweise. Eine
Signatur kann ein ausdrücklich fehlendes Flatpak-Quellbundle nicht übergehen.
Alle erforderlichen Ziele und die Release-Prüfung benötigen mindestens eine
gültige, aktuell berechtigte Signatur für ihre exakte Rolle und ihr exaktes Ziel.
Weitere unbekannte Signaturen verleihen keine Berechtigung; fehlerhafte oder
doppelte Signaturen werden abgelehnt.

Der Bericht erfasst Hashes von Release-Manifest, vollständigem Bundle,
Hardwareprofil, Vertrauensrichtlinie und jeder akzeptierten Bestätigung.
Unterstützende Dateien werden erneut gehasht, Eingabeidentitäten vor Abschluss
noch einmal geprüft. Die Verifikation friert das Dateisystem danach nicht ein;
bewahre die geprüften Dateien unverändert auf oder prüfe eine Kopie vor ihrer
Verwendung erneut. Signaturen verwenden die sortierte, kompakte
UTF-8-JSON-Serialisierung des `signed`-Objekts durch das Skript, nicht die
Darstellungsleerzeichen seiner Hülle. Release-Manifest und Bundle-Dateien werden
anhand ihrer exakten Bytes gebunden.

`hardware_execution_verified`, `public_release_approved` und `promotion_performed`
bleiben false. Das Werkzeug kann nicht feststellen, wer einen Schlüssel
kontrollierte, ob ein Protokoll wahrheitsgemäß ist, ob Hardware tatsächlich
getestet wurde, ob Übersetzungen inhaltlich stimmen, ob medizinische Freigaben,
Quellen-/Lizenzvollständigkeit oder ausreichende reale Leistung gegeben sind.
Dafür ist eine verantwortliche Prüfung nötig. Eine erfolgreiche Verifikation
ändert weder Image-Metadaten noch Hardwarequalifikation, Downloadseiten oder ein
GitHub-Release.

## Prüfung dieses Werkzeugs

Führe die gezielten Tests so aus:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p test_release_evidence.py -v
```

Die Tests erzeugen echte vorübergehende Ed25519-Schlüssel und führen
Schlüsselerstellung, Signierung und Verifikation über die CLI aus. Sie prüfen
Manipulation, Geltungsbereiche, Widerruf, fehlende Hardware, Fixture-/VM-Ablehnung,
zweisprachige Einstiegspunkte, Quellenblocker, gleichzeitige Dateiänderungen und
exklusive Ausgabeveröffentlichung. Alle Geräteeinträge, Prüferbezeichnungen und
nicht bootfähigen Image-Bytes dieser Tests sind ausdrücklich als synthetische
Testdaten gekennzeichnet. Sie werden anschließend gelöscht und gehen nie in das
produktive Vertrauen ein. Diese Tests belegen keine physische Hardware- oder
Release-Abnahme.

Die kryptografischen Operationen folgen der
[Ed25519-API des Originalprojekts](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ed25519/)
und der [Serialisierung verschlüsselter Schlüssel](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/serialization/).
Die Dateibehandlung verwendet Pythons
[Operationen mit Verzeichnisdeskriptoren und Synchronisierung](https://docs.python.org/3/library/os.html).
[Komponenten-Updates](COMPONENT_UPDATES.de.md) beschreiben die gesonderte
Vertrauensgrenze für Code- und Inhaltsupdates.
