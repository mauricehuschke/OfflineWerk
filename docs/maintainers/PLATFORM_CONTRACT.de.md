# OfflineWerk-Plattformvertrag v2 – schrittweise Umsetzung

[English](PLATFORM_CONTRACT.md) | Deutsch

Der [aktive Implementierungsvertrag](../CONTRACT.de.md) beschreibt den jeweils nutzbaren Stand. Das Anwendungsregister, das zweisprachige Dashboard und die ausdrückliche Migration auf Layout v2 mit eigenen SQLite-Datenbanken sind umgesetzt; siehe [Anwendungsplattform](APP_PLATFORM.de.md). Datenträgerverwaltung, signierte Komponentenupdates, Dateien/Medien, geführte Cloud- und Fotoimporte, interaktive Lernpakete und lokale Three.js-Ansichten sind ebenfalls implementiert. Dieser Vertrag unterscheidet weiterhin implementierte Mechanismen von Zielhardwareabnahme und freigegebenen medizinischen Inhalten.

Die [maschinenlesbare Deklaration](../../profiles/platform-contract-v2.json) verwendet `status: partial-implementation`, `runtime_enabled: true`, eine ausdrückliche Liste `implemented_capabilities` und `replaces_current_contract: false`. Das aktiviert nur die aufgeführten implementierten Fähigkeiten. Es ersetzt keine Hardwareabnahme oder öffentliche Freigabe. Die operative Meilensteinverfolgung liegt außerhalb des Repositorys.

## 1. Unabhängige Komponenten und Versionsdimensionen

Ein Repository kann unabhängig veröffentlichte Kern-, Anwendungs-, Konnektor-
und Inhaltskomponenten hervorbringen. Installierter ausführbarer Code und
freigegebene Bibliotheken gehören auf den Systemdatenträger; heruntergeladene
Inhalte und maßgebliche persönliche Daten auf den registrierten externen
Datenträger. Natives VLC, CoMaps und andere eingebundene Anwendungen behalten
ihre eigenen Paket-/Laufzeitidentitäten.

Diese Versionsdimensionen sind unabhängig und dürfen nicht auseinander
abgeleitet werden:

| Feld | Bedeutung |
|---|---|
| `distribution_release` | Geprüftes Betriebssystemabbild mit ausgewählter Komponentenkombination |
| `component_version` | Version eines Kern-, Anwendungs- oder Konnektorpakets |
| `core_api_major` | Ausdrücklich unterstützte Generation der gemeinsamen Anwendungsschnittstelle |
| `state_schema_version` | Format des maßgeblichen persönlichen Anwendungszustands |
| `content_version` | Bestimmte unveränderliche Ausgabe eines Anleitungs- oder Referenzpakets |
| `content_schema_version` | Vom Inhaltsleser verstandenes Format |
| `data_layout_version` | Versionierte Struktur des registrierten externen Datenträgers |

Für ausführbare Pakete gilt die Versionssemantik des nativen Paketmanagers.
Inhaltsausgaben können Herausgeberkennungen verwenden; verglichen wird nur nach
dem jeweils deklarierten Schema. Ein neueres Datum, Git-Tag, Dateiname oder
Downloadzeitpunkt belegt keine Kompatibilität. Eine Anwendungsaktualisierung kann
ein abgestimmtes Systembibliotheksupdate benötigen; unabhängige Veröffentlichungen
beseitigen keine Abhängigkeiten.

## 2. Anforderungen an Komponentenmanifeste

Die folgende Tabelle hält die ursprünglichen Feldpflichten fest. Das implementierte Übertragungsformat, Parsergrenzen und Signaturverfahren stehen in [Komponentenpflege](COMPONENT_UPDATES.de.md); installierte Paketmanifeste sind in [Komponentenpakete](../../profiles/component-packages.json) deklariert. Diese Begriffstabelle ist keine Kopiervorlage für einen Release-Katalog.

| Vorgeschlagenes Feld | Erforderliche Interpretation |
|---|---|
| `manifest_schema_version` | Unterstütztes Manifestformat; unbekannte verpflichtende Semantik ablehnen |
| `component_id`, `component_type` | Stabile Identität und einer der deklarierten Komponententypen |
| `component_version` | Genaue Paket- oder Inhaltsausgabe mit ihrem Vergleichsschema |
| `architectures` | Ausdrücklich `amd64`, `arm64` oder architekturunabhängiges `all`; Kompatibilität nicht aus Dateinamen ableiten |
| `requires` | OS-Grundlage, Kern-API-Bereich und erforderliche paketierte Fähigkeiten |
| `state_schemas` | Eigene Zustandsdatenbanken, aktuelles Schema sowie lesbare/beschreibbare Bereiche |
| `content_schemas` | Zulässige Inhaltsformate, Leserbereiche und Paketbeziehungen |
| `artifact` | Genaue Bytelänge, Prüfsumme, unveränderliche Release-Identität und authentifizierte Metadatenreferenz |
| `migration` | Kennung einer geprüften, mit dem ausführbaren Code gelieferten Routine, Sicherungsvoraussetzungen und Wiederherstellung |
| `health_check` | Kennung einer paketierten, begrenzten Prüfung und ihrer festgelegten Erfolgsbedingungen |
| `licenses` | Quellen-, Lizenz-, Urheber- und zugehörige Quellcodenachweise der tatsächlich ausgelieferten Ressourcen |

Unbekannte erforderliche Fähigkeiten, widersprüchliche Identitäten, Pfadausbrüche
und inkompatible Schemabereiche werden vor Aktivierung abgelehnt. Inhalte dürfen
keine beliebigen Shellbefehle, ausführbaren Installer oder Erweiterungen von der
beschreibbaren Datenfestplatte bereitstellen. Migrations- und Prüfkennungen müssen
zugelassene paketierte Routinen bezeichnen; sie sind keine auszuwertenden oder
über eine Shell auszuführenden Zeichenfolgen.

Softwareversion und privater lokaler Datenbestand bleiben getrennt. Persönliche
Dateinamen, Zugangsdaten, Kontokennungen und tatsächliche Benutzerdatenbanken
gehören niemals in Veröffentlichungsmetadaten. Anwendungsmanifeste vergeben keine
erhöhten Rechte.

## 3. Datenzuständigkeit und Datenträgerstruktur

Jede Anwendung besitzt ihre maßgebliche Zustandsdatenbank. Jede Konnektorinstanz
besitzt einen getrennten Kontobestand und Änderungszeiger. Reservierte Pfade sind
`apps/<app-id>/state/state.sqlite`,
`apps/<app-id>/packs/<pack-id>/<version>/` und
`apps/<connector-id>/instances/<connection-id>/` unter dem registrierten
Stammverzeichnis. Layout v2 erstellt Anwendungs- und Bibliotheksordner erst nach ausdrücklicher Migration; spätere Konnektor- und Paketschreiber verwenden ihre deklarierten Unterordner.

Keine Anwendung schreibt in die Datenbank einer anderen. Gemeinsame Suche nutzt
festgelegte Leseschnittstellen und neu aufbaubare Indizes. Datenzuständigkeit
verspricht keine starke Prozessabschottung für Code unter demselben
Betriebssystembenutzer. Große Medien bleiben gewöhnliche Dateien. Browserspeicher
ist austauschbarer Cache und darf nicht die einzige Kopie von Notizen, Fortschritt
oder Zugangsdaten sein.

Maßgebliche Datenbanken liegen auf dem registrierten lokalen Dateisystem, nicht
auf der Quell-NAS-Freigabe. Schreiber werden je Datenbank serialisiert und
datenträgerintensive Vorgänge abgestimmt. Sicherungen brauchen ein konsistentes
Datenbankverfahren; allein die Hauptdatei einer aktiven Datenbank zu kopieren
reicht nicht. Journalmodus, Synchronisierung und Wiederherstellung benötigen
ausdrückliche Implementierungsentscheidungen und Fehlerprüfungen.

Alle Zugriffe behalten die bisherigen Identitäts- und sicheren Pfadprüfungen.
Ein fehlender, ersetzter oder nicht verfügbarer Datenträger blockiert Datenzugriffe
ohne Ersatzablage auf dem Systemdatenträger. Vor geplantem Aushängen werden
Schreiber und Leser geschlossen. Eine unterbrochene Datenbanktransaktion macht
zugehörige Dateisystemänderungen nicht atomar: Aktivierungsstufen werden
protokolliert und nach Neustart abgeglichen.

Migration vorhandener JSON-Daten und Pfade erfordert Bestandsaufnahme,
konsistente Sicherung, Import des neuen Zustands, Referenz-/Mengenprüfung und
dauerhaft protokollierte Umschaltung der maßgeblichen Datenquelle. Der akzeptierte
Vorgänger bleibt erhalten, bis Wiederherstellung belegt ist; dauerhaftes
Doppelschreiben wird vermieden. Ein Software-Rollback darf persönlichen Zustand
nicht still zurücksetzen und dadurch seit dem Update entstandene Änderungen
verwerfen. Nicht lesbare Formate oder Schemata werden als inkompatibel gemeldet,
nicht als leere Sammlung behandelt.

## 4. Hostzustand, Geheimnisse und ausdrückliche Ausnahmen

Die minimale Datenträgerbindung bleibt von administratorgeschütztem Herausgebervertrauen und Zuständen gegen wiederholte alte Updates getrennt. Laufzeitcode und mitgelieferte Dokumentation gehören auf den Systemdatenträger. Persönliche Einträge, Profile, Downloads, Caches und verschlüsselte Zugangsdaten bleiben auf der registrierten externen Platte.

Der portable verschlüsselte Tresor ist implementiert. Eine Passphrase wird manuell eingegeben; aktive Zugangsdaten und kurzlebige Konfigurations-Leihdateien verwenden privaten RAM. Die Speicherrichtlinie prüft persistenten Swap, Ruhezustand und Absturzabbilder vor der Annahme von Zugangsdaten. Es ist kein auf dem Host gespeichertes Entsperrgeheimnis aktiviert. Alte rclone-Konfigurationen werden nicht automatisch migriert oder verschlüsselt. Siehe [Datenträgerverwaltung](../STORAGE_LIFECYCLE.de.md), [Cloud-Verbindungen](../CLOUD_CONNECTIONS.de.md) und [Speicherschutz](../MEMORY_POLICY.de.md).

Eine optionale kleine geprüfte Notfallbibliothek auf der SSD benötigt ebenfalls
ausdrückliche Zustimmung, festgelegten Umfang und Größe, Update-Verhalten und
Entfernungsmöglichkeit. Sie wird hier nicht aktiviert. Persönliche medizinische
Unterlagen sind von dieser Ausnahme ausgeschlossen. Ist keine solche Option aktiv
und fehlt die HDD, sind die ausführlichen Inhalte nicht verfügbar; die Oberfläche
muss dies korrekt anzeigen.

## 5. Update- und Wiederherstellungsgrenzen

Jede Komponente hat einen eigenen Veröffentlichungskanal und nutzt gemeinsame
Prüf-, Kompatibilitäts- und Wiederherstellungslogik. APT-Signaturprüfung für
Systempakete bleibt erhalten. GitHub-Releases und Offline-Pakete sind
Transportwege; Vertrauen entsteht durch authentifizierte Metadaten, freigegebene
Schlüssel und den Kompatibilitätsvertrag. Eine Inhaltssignaturrolle darf keinen
ausführbaren Code autorisieren.

Vor Aktivierung werden Metadaten, Zeitannahmen, Signaturen, Hashes, Bytelängen,
Architektur, vollständige Abhängigkeiten, Schemabereiche und reservierter freier
Speicher geprüft. Eingaben für ausführbare Updates werden in geschützten
Zwischenspeicher kopiert und dort vor privilegierter Installation erneut geprüft.
Betroffene Arbeit wird gestoppt, maßgeblicher Zustand gesichert,
Transaktionsstufen protokolliert, die kompatible Kombination installiert und
begrenzte Funktionsprüfungen vor dem Erfolgsvermerk ausgeführt.

Downloadfehler erhalten die aktive Inhaltsgeneration. Abgelaufene Metadaten
blockieren die Annahme neuer Updates, nicht die Nutzung installierter
Offline-Inhalte. Eine unzuverlässige Uhr benötigt einen ausdrücklichen
Wiederherstellungsweg; Ablauf- und Wiederholungsschutz dürfen nicht einfach
abgeschaltet werden. Autorisiertes Rollback berücksichtigt Kompatibilität und
zurückgezogene Versionen. Eine fällige Inhaltsüberprüfung und ein bekannter
schädlicher Inhalt sind unterschiedliche Fälle; medizinische Inhalte brauchen
einen eigenen freigegebenen Rücknahme- und Ersatzprozess.

Ein atomares A/B-Betriebssystemrollback ist nicht implementiert. Seine spätere
Einführung benötigt einen weiteren Start-/Speichervertrag und zielspezifische
Nachweise. Die heutigen Wiederherstellungszusagen bleiben auf das beschränkt,
was [Freigabebedingungen](../RELEASE_GATES.de.md) und
[Prüfbericht](../VALIDATION.de.md) tatsächlich belegen.

## 6. Dienste, Interaktivität und Rechte

Der lokale Webdienst bleibt ohne erhöhte Rechte und behält Token- sowie
Host-/Origin-Prüfungen. Anwendungsprozesse sollen bei Bedarf starten; Datenjobs
warten auf richtigen Datenträger, kompatibles Schema, entsperrte Zugangsdaten
und relevante Quelle. Fehlendes öffentliches Internet darf weder lokale Daten
noch ein erreichbares LAN-NAS sperren. Dauerhafte Jobs brauchen ausdrückliche
Zustände für Unterbrechung, Blockierung, Fehler und Prüfung; eine abgeschlossene
Übertragung belegt allein keine vollständige Sammlung.

Dienste in der Benutzersitzung bleiben das aktive Betriebsmodell. Betrieb vor
Anmeldung benötigt ein eigenes Dienstkonto-, Einhänge- und Zugangsdatenkonzept.
Ein interaktives Dashboard darf die Anzeige vorhandener lokaler Funktionen
nicht von abgeschlossener Synchronisierung abhängig machen. Unbekannte Mengen
und ungeprüfte Funktionen bleiben als unbekannt sichtbar.

Die Plattenvorbereitung implementiert jetzt eine ausschließlich lesende Vorschau,
gerätegebundene ausdrückliche Bestätigung, UDisks-/polkit-Autorisierung und
unmittelbare erneute Prüfung von Identität und Gerätehierarchie. Sie lehnt
Systemgeräte sowie uneindeutige oder belegte Speicher ab. Ihr Adapter bietet feste
Aktionen, niemals eine Root-Shell oder beliebige Befehle. Portabler verschlüsselter
Tresor, geprüfter Import, unabhängige Sicherung/Wiederherstellung und nicht
erzwungenes Aushängen sind implementiert; [Datenträgereinrichtung](../STORAGE_LIFECYCLE.de.md)
beschreibt die Grenzen und ausstehende Hardwareabnahme.

Die gemeinsame Oberfläche und künftige Three.js-Ressourcen müssen ohne entfernte
Schriften, Skripte, Modelle, Lizenzabfragen oder Decoder funktionieren.
Wesentliche Funktionen behalten einen zugänglichen 2D-/Textweg. Native Programme
bleiben getrennte Integrationen. Anleitungsinhalte, 3D-Geometrie, Animationen und
Übersetzungen benötigen jeweils eigene Herkunftsnachweise und geeignete Prüfung;
erfolgreiches Rendering ist keine medizinische Freigabe. Diese Anforderungen
aktivieren weder Renderer noch Erste-Hilfe-Curriculum.

## 7. Voraussetzungen für Aktivierung

Eine Implementierung, die Teile dieses Entwurfs übernimmt, muss Folgendes liefern:

1. Geprüften Code und eine ausdrückliche Aktualisierung des betroffenen aktiven
   Vertrags.
2. Festgelegte Manifest-/API-/Schemaversionen und begrenztes Parser-Verhalten.
3. Migrations- und Wiederherstellungsnachweise für vorhandene persönliche Daten
   und Verzeichnisstrukturen.
4. Fehlerprüfungen des tatsächlich geänderten Verhaltens, einschließlich
   unterbrochener Aktivierung und inkompatibler Leser.
5. Passende englische/deutsche Endanwenderanleitungen für nun vorhandene Funktionen.
6. Genaue Ziel-/Artefaktnachweise gemäß
   [Hardwareabnahme](HARDWARE_ACCEPTANCE.de.md), ohne ungeprüfte Geräte oder
   optionale Funktionen zuzusagen.

Teilimplementierungen müssen aktive Fähigkeiten und weiterhin für die öffentliche Veröffentlichung ungeprüfte Fähigkeiten benennen. Allein eine Änderung von `runtime_enabled` in einer Deklaration erfüllt
diese Bedingungen nicht. Produktidentität und Erscheinungsbild stehen getrennt
in der [Gestaltungsanleitung](BRANDING.de.md); weder Gestaltung noch erfolgreicher
Paket-Build belegen Plattform- oder Hardwarequalifikation.
