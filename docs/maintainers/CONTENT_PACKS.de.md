# Anleitungspakete pflegen

[English](CONTENT_PACKS.md) | Deutsch

Die Anleitungsengine liefert zweisprachige Datenpakete aus geprüften
Inhaltsgenerationen auf der registrierten HDD. Sie verwendet bei jedem Öffnen
`ComponentUpdater.active_content()`, prüft Identität und Dateihashes der
Generation und anschließend bei medizinischen Inhalten die aktuelle
unabhängige Freigaberichtlinie. Sie importiert weder Code noch beliebige
3D-Modelle oder öffentliche Schlüssel aus einem Inhaltspaket.

Der Anwenderablauf steht in der [Anleitung](../INSTRUCTIONS.de.md). Die
mitgelieferten Originale enthalten vier Pakete, dreizehn praktische Anleitungen mit 78 Schritten und zwölf Artensteckbriefe. Es sind keine unabhängig zertifizierten Fachinhalte.
Weder medizinische Pakete noch produktive Prüfschlüssel werden mitgeliefert.

Die sieben klinischen Entwürfe mit 42 Schritten stehen unter `docs/maintainers/review-inputs/first-aid-field.json`. Sie gehören nicht zum Satz installierbarer Übungspakete. Erzeuge die 32 Studien vom Repository-Stamm mit Blender 5 und `blender -b --factory-startup --python-exit-code 5 --python scripts/blender-field-guides.py`. Prüfe vor Veröffentlichung Original, GLB und Renderbild gegen Quellen und Fachfreigabe. Die Quellenhinweise stehen im [Feldbuch](../FIELD_GUIDES.de.md).

## Inhaltsschema und unveränderliche Ausgaben

Verwende eine Inhaltskomponenten-ID mit `guide-` am Anfang, einen der Werte
`preparedness`, `outdoors`, `repair`, `nature` oder `first-aid` als `app_id` und eine neue
Version, sobald irgendein Byte einer veröffentlichten Ausgabe geändert wird.
Lege `pack.json` in die Komponenten-ZIP. IDs und Version müssen zum signierten
Komponentenkatalog passen. Jedes Paket enthält:

- englische und deutsche Titel, Zusammenfassungen, Sicherheitstexte und
  praktische Schritte;
- Materialliste, feste Schritt-/Checklisten-/Fragekennungen und
  Antworterklärungen;
- Referenzen mit HTTPS-URLs und Prüfdaten, Urheberschaft, vollständigen
  Lizenzhinweis und Prüffrist;
- `safety_class`, mit zwingendem `clinical` für `first-aid` und `nonclinical`
  für die anderen vier Anwendungen;
- `mode: learning` oder nur bei authentifiziert freigegebenen medizinischen
  Paketen `mode: emergency`;
- optionale freigegebene Werte für `scene_id`, `scene_step` und `illustration_id`;
- bei medizinischen Paketen die zweisprachigen Felder von `clinical_context`:
  `audience`, `jurisdiction`, `population` einschließlich Ausschlüssen und
  `source_edition`.

Das vollständige Maschinenschema wird von `validate_pack()` in
`src/offlinewerk/instructions.py` erzwungen. Unbekannte Felder, nicht
unterstützte Sprachen, beliebige Szenenkennungen und ausführbare Felder werden
abgewiesen. Texte werden als Text und nicht als HTML dargestellt. Im
Notfallmodus verbirgt kein Quiz einen Schritt.

Anleitungs-ZIPs sind auf 8 MiB, 32 Einträge und 2 MiB je Datei begrenzt.
Gespeicherte, Deflate- und Bzip2-ZIP-Einträge werden angenommen; verschlüsselte
Einträge, Links, Spezialdateien und andere Kompressionsverfahren werden
abgewiesen. Diese Schicht dient Text und Metadaten. Feste Abbildungen liefert
der getrennt installierte Renderer.

Jede Komponentenversion ist unveränderlich. Fortschrittskennungen enthalten
Komponenten-ID, Version, genauen Paket-SHA-256 und Anleitungskennung. AppState
speichert Notizen und Übungseinträge getrennt unter
`apps/<app>/state/state.sqlite`. Updates dürfen diese Einträge nicht
zurücksetzen. Notizen früherer Versionen bleiben im Verlauf.

## Eigene Übungspakete erstmals bereitstellen

`catalogs/instructions/` enthält die ursprünglichen JSON-Dateien, die in das
Debian-Paket kopiert werden. `BUNDLED` in `instructions.py` legt ihren genauen
SHA-256, Dateinamen, App und Version fest. Die ausdrückliche Aktion
`install_bundled()` akzeptiert nur diese Bytes, eigene Urheberschaft und
nichtmedizinische Einordnung. Sie schreibt deterministische temporäre ZIPs auf
die HDD und verwendet die bestehende unveränderliche Komponentenaktivierung.
Sie registriert keine Releaseschlüssel, nimmt keinen beliebigen Quellpfad aus
der API an und verändert keine Katalogsequenz-Untergrenzen.

Ein vorhandenes neueres Paket bleibt erhalten. Eine bekannte Rücknahme sperrt
die erneute Installation. Nach einem Absturz hinter der Generationserstellung
kann mit genau dieser Generation fortgesetzt werden; vorhandene persönliche
Notizen werden nicht aus einer früheren Sicherung zurückgespielt. Normale
unabhängige Inhaltsupdates verwenden den signierten Komponentenprozess aus der
[Komponentenpflege](COMPONENT_UPDATES.de.md).

Prüfe nach einer Originaländerung beide Sprachen, wähle eine neue Version und
aktualisiere den festgelegten Paket-Hash bewusst. Behebe keinen Unterschied,
indem veränderte Bytes zur selben unveränderlichen Version erklärt werden.
Festgelegte alte Ausgaben werden auch beim Lesen geprüft. Das Umschreiben einer
beschreibbaren HDD-Quittung kann das mitgelieferte Original nicht still ändern.

## Erforderliche Aktivierungseinbindung

Der allgemeine Komponentenupdater muss Folgendes aufrufen:

```python
validate_instruction_payload(
    item, payload,
    review_trust="/etc/offlinewerk/instruction-trust.json",
    trust_owner=0,
    now=current_time_or_none,
    validate=storage.validate,
)
```

Rufe dies bei der Paketprüfung und erneut unmittelbar vor der
Inhaltsaktivierung auf. Bei anderen Komponenten kehrt die Funktion sofort
zurück. Bei IDs mit `guide-` oder `app_id == "first-aid"` prüft sie begrenzte
Archiveingabe, Schema, Komponentenidentität, Lizenz und medizinische Freigaben.
Verlasse dich nicht ausschließlich auf eine Lesesperre nach Installation.
Der Leser wiederholt die Prüfungen für spätere Rücknahmen, Schlüsselwiderrufe,
Ablauf und veränderte Bytes.

Der authentifizierte HTTP-Adapter exportiert `get()` und `post()` in
`instruction_http.py`. Das Dashboard-Modul hat den Standardexport
`registerInstructions(kit)` und registriert die vier Anwendungsansichten. Es
verwendet die üblichen lokalen UI-Helfer und optional `waitJob()`. Die
Installation nutzt `Manager.start_action()`; Fortschritt wird in kurzen
AppState-Transaktionen mit erwarteter Revision gespeichert.

Routen sind `GET /api/instructions/catalog`, `/lesson`, `/history` und
`/emergency` sowie `POST /api/instructions/install-bundled` und `/progress`.
Es gibt keine API zum Registrieren von Schlüsseln, Umgehen von Prüfungen,
Hochladen von Code oder Erteilen medizinischer Freigaben. Der Endpunkt für
Notfallinformationen benötigt keine Datenplatte.

## Unabhängige medizinische Freigabe

Die Root gehörende SSD-Datei `/etc/offlinewerk/instruction-trust.json` ist eine
von der Komponenten-Release-Signierung getrennte Vertrauensrichtlinie.
Installiere `profiles/instruction-trust.json` dort als Konfigurationsdatei;
die Vorgabe enthält keine Schlüssel. Richtlinie und übergeordnete Pfade müssen
administrativ geschützt sein und dürfen nicht von normalen Benutzern
beschrieben werden. Lege diese Vertrauensdatei nicht auf die persönliche HDD.

Ein vertrauenswürdiger Schlüsseleintrag besitzt `id` als SHA-256 seines rohen
32-Byte-Ed25519-Schlüssels, `public_key` als Base64, eine `role` (`clinical`,
`editorial` oder `translation`), eine feste `reviewer_id`, erlaubte `components`
und erlaubte `languages`. Die Registrierung muss Identität, relevante
Qualifikation, Rolle, Unabhängigkeit und öffentlichen Schlüsselfingerabdruck
über einen authentifizierten Weg prüfen. Die Software kann aus einem Schlüssel
allein keine Fachqualifikation feststellen.

Eine medizinische ZIP enthält zusätzlich `approvals.json`:

```json
{
  "schema_version": 1,
  "statements": [
    {
      "signed": {
        "schema_version": 1,
        "domain": "offlinewerk.clinical-approval.v1",
        "component_id": "guide-first-aid-example",
        "version": "1.0.0",
        "pack_sha256": "EXACT_64_CHARACTER_SHA256",
        "languages": ["de", "en"],
        "modes": ["learning", "emergency"],
        "role": "clinical",
        "reviewer_id": "ENROLLED_REVIEWER_ID",
        "issued_at": 0,
        "expires_at": 0,
        "license": "CC-BY-4.0"
      },
      "key_id": "ENROLLED_PUBLIC_KEY_SHA256",
      "signature": "BASE64_SIGNATURE"
    }
  ]
}
```

Dies ist ein nicht funktionsfähiges Formbeispiel, kein Prüfnachweis. Ein
gültiges Paket benötigt drei gültige Erklärungen, eine je Rolle, mit drei
verschiedenen registrierten Prüferidentitäten. Signiert wird kanonisches
UTF-8-JSON mit sortierten Schlüsseln, kompakten Trennzeichen, ohne ASCII-Escaping
und ohne nichtendliche Zahlen über die bewährte Ed25519-Implementierung von
`cryptography`. Siehe deren
[offizielle Signaturdokumentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

Jede angenommene Erklärung bindet genaue Paketbytes, Komponente/Version,
Sprachen, Nutzungsmodi, Lizenz, Prüferidentität und Rolle. Eine Freigabe gilt
höchstens 366 Tage und kann keine andere Ausgabe erlauben. Fehlende Rolle,
unvollständiger Sprachumfang, geänderter Hash, widerrufener Schlüssel,
ungültige Signatur, abgelaufene Erklärung oder erreichte Paketprüffrist
blockieren die Nutzung. Auch eine Zeit vor dem signierten Nachweis blockiert
sie. Eine gewöhnliche Inhalts-Release-Signatur ersetzt diese unabhängigen
Freigaben nicht.

## Prüferklärungen ohne Weitergabe privater Schlüssel erzeugen

Jede unabhängig registrierte Person prüft das vollständige eingefrorene
zweisprachige Paket, Quellenausgabe, einbezogene Personengruppe,
Notfall-/Lernmodi, Ausschlüsse und Nutzungsrechte. Die Prüfung muss vor der
Signatur erfolgen. Bewahre die verschlüsselten Ed25519-PEM-Schlüssel getrennt
auf. Sammle niemals alle privaten Schlüssel im Release-Job und erzeuge keine
produktiven Freigaben aus Testidentitäten.

Nach dem Festhalten des SHA-256 der genau geprüften Datei kann eine prüfende
Person Folgendes ausführen:

```bash
python3 scripts/instruction-review.py \
  --pack /absolute/path/pack.json \
  --key /absolute/path/reviewer-encrypted.pem \
  --reviewer-id actual-enrolled-reviewer \
  --role clinical \
  --valid-until YYYY-MM-DD \
  --confirm-digest EXACT_REVIEWED_SHA256 \
  --output /absolute/path/new-clinical-statement.json
```

Ersetze alle Platzhalter. Die Gültigkeit endet um 00:00 UTC am angegebenen
Datum. Das Werkzeug fragt die Schlüsselpassphrase ab, ohne sie in Argumente
oder Protokolle aufzunehmen. Der Schlüssel muss verschlüsselt, Eigentum der
prüfenden Person und nur für deren Konto lesbar sein. Die Ausgabe muss eine
neue Datei sein. Das Werkzeug erstellt/registriert weder Schlüssel noch
installiert es Inhalte. Es belegt Schlüsselnutzung und nicht die Durchführung
einer Prüfung.

Redaktionelle und Übersetzungsprüfer erzeugen eigene Erklärungen mit ihren
getrennt registrierten Schlüsseln und Rollen. Fasse die drei Erklärungsobjekte
unter `statements` in `approvals.json` zusammen, packe sie neben die genaue
`pack.json` und führe den normalen signierten Komponentenrelease aus. Bewahre
Prüfnachweise und Registrierungsunterlagen nötigenfalls außerhalb des
öffentlichen Pakets auf. Jede Inhaltsänderung erfordert eine neue Version und
neue Freigaben für genau diese Bytes.

## Lizenzierung und Freigabevoraussetzungen

Angenommene Lizenzkennungen sind MIT, CC0-1.0, CC-BY-4.0 und CC-BY-SA-4.0.
Die Liste beweist nicht, dass die behauptete Lizenz tatsächlich gilt. Die
redaktionelle Prüfung muss genaue Quellenausgabe, Namensnennung, Bearbeitungen
und Weiterverteilungsbedingungen prüfen. Öffentliche Lesbarkeit einer Leitlinie
ist keine Weiterverteilungserlaubnis. Beispielsweise nennen die aktuellen
[OpenStax-Lizenzhinweise](https://help.openstax.org/s/article/Licensing-information-of-OpenStax-textbooks)
CC BY-NC-SA; dies liegt außerhalb der Liste für uneingeschränkte
Weiterverteilung. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
erlaubt kommerzielle Nutzung unter Einhaltung von Namensnennung und weiteren
Bedingungen. Kopiere keine eingeschränkten Leitlinien oder Abbildungen in ein
Paket, indem du lediglich eine andere Lizenzzeichenfolge zuweist.

Auch die medizinische Einordnung benötigt redaktionelle Prüfung. Ein
Schemavalidator erkennt nicht jeden medizinischen Ablauf, der als
nichtmedizinischer Text getarnt ist. Veröffentliche nur geprüfte
Quelleneinordnungen und verwende keine nichtmedizinische App, um das
Erste-Hilfe-Freigabeverfahren zu umgehen. Tatsächliche medizinische und
Übersetzungsfreigaben bleiben externe Freigabevoraussetzungen; diese
Implementierung liefert sie nicht.

Bekannte Komponentenrücknahmen werden über den Komponentenupdater durchgesetzt.
Prüfschlüsselwiderrufe verwenden `revoked_key_ids` in der geschützten
Prüfrichtlinie. Offline-Geräte erfahren neue Rücknahmen erst mit einer
Aktualisierung. Korrekte Zeit und ein gepflegter Zustellprozess für Rücknahmen
sind betriebliche Voraussetzungen.

## Prüfung

`PYTHONPATH=src:tests python3 -m unittest test_instructions -v` prüft echte
ZIP-Inhaltsaktivierung, SQLite-Notizen, Versionswechsel,
Unterbrechungswiederherstellung, Hashes, Rücknahmen, fehlenden Speicher und
echte Ed25519-Signaturen. Das Signierwerkzeug wird mit verschlüsselten
temporären PEM-Schlüsseln getestet. Sämtliche Prüfernamen und Signaturen in
diesen Tests sind Testdaten ohne medizinische Autorität.

Der integrierte Release muss zusätzlich die Aktivierungseinbindung im
allgemeinen Updater, Dashboard-Routen, Offline-Betrieb, Tastaturnavigation,
Ausfall optionaler 3D-Funktionen, Paketinhalt und echte Hardware prüfen.
Dokumentiere tatsächliche medizinische Freigabe, Lizenzherkunft und
Geräteabnahme getrennt. Leite sie nicht aus einem bestandenen Softwaretest ab.
