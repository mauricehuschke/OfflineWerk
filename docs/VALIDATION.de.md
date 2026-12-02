# Prüfstand von OfflineWerk-Implementierung und Distribution

[English](VALIDATION.md) | Deutsch

Prüfstand aktualisiert am **2. Dezember 2026**. Dieser Bericht beschreibt die
M1–M10-Implementierung, lokale Anwendungstests, Browsertests und Paketprüfung.
Die Imageziele bleiben `pc-amd64` und `raspberrypi-arm64` für Pi 4 Model B und
Pi 5. Hier wurde kein vollständiges Betriebssystemabbild gebaut, gebootet oder
auf einem physischen Zielgerät installiert. Ein bestandener Softwaretest ist
keine Hardwarequalifikation oder Erlaubnis zur Veröffentlichung eines
installierbaren Releases.

## Aktuelle Meilensteinprüfungen

**Integrierte M10-Python-Testsuite: 549 Tests bestanden, keine übersprungen**,
für Version 0.2.1. Portables PowerShell 7.6.10 führte die Startertests unter Linux
aus, einschließlich der zuvor in M9 übersprungenen Tests. Das belegt keine
Windows- oder Docker-Desktop-Ausführung. Das historische M9-Ergebnis lautete
446 gefunden, 442 bestanden und 4 übersprungen; auch das Ergebnis mit 166 Tests
unten gehört zu seinem früheren Stand. Die aktuelle Dokumentationsprüfung umfasst
**43 gepflegte englisch-deutsche Paare**.

Nach dem vollständigen Testlauf wurden die drei bereits geprüften Planungspaare
des aktuellen Main-Branches und ihre Build-Anleitungslinks durch einen additiven
Merge durch M0–M10 erhalten. App-, Laufzeit- und Testbytes bleiben unverändert.
Die einzige Paketierungskorrektur in `scripts/build-components.py` nimmt den
Quellbaum unter `usr/share/doc/offlinewerk/src` auf, damit die lokalen
Quellverweise der historischen Planungsdokumente auch in der installierten
Dokumentation funktionieren. Der Dokumentations-/Paketbau-Prüflauf wurde für
diesen zusammengeführten Quellstand erneut ausgeführt.

| Bereich | Tatsächlich geprüfter Umfang |
| --- | --- |
| Anwendungszustand und Datenträgergrenzen | Echte temporäre SQLite-Datenbanken, getrennte App-Zuordnung, Revisionskonflikte, Sicherungen, unterbrochene Layoutmigration, erhaltene Altdateien, Ablehnung fehlender/falscher/ersetzter Datenträger und Neubindung auf einem zweiten Host mit injizierten Geräteidentitäten |
| Zugangsdaten-Tresor und Datenträgerabläufe | Echte Ver-/Entschlüsselung, Ablehnung falscher Passphrasen und Manipulation, Sitzungsablauf sowie Bereinigung privater temporärer Zugangsdaten; kontrollierte Fehlerpfade für Provisionierung/Wiederherstellung |
| Unabhängige Komponentenupdates | Echte Ed25519-Signaturen, Rollen-/Geltungsbereichs-/Widerrufsprüfungen, Nutzdatenhashes, Kompatibilitäts- und Replay-Sperren, unterbrochene Aktivierung und Erhalt persönlicher Datenbanken mit lokalen Testdaten |
| Medien und Dateien | Tatsächliche kleine Pillow-/FFmpeg-Testdateien, lokale Indizierung und Vorschaubilder, HTTP-Bytebereiche, Streaming-Abbruch nach Datenträgerverlust, Schutz privater Pfade, Browserwiedergabe und Positionswechsel, Fortsetzungszustand und Wiedergabelisten |
| Cloud2OfflineWerk | Gespeicherte Verbindungen und kontrollierte Erst-/Folgeabgleich-, Warteschlangen-, Abbruch- und Wiederherstellungspfade; kein echtes Cloud-Konto wurde autorisiert |
| Interaktive Anleitungen | Installation mitgelieferter zweisprachiger Übungslektionen, gespeicherte Fortschritte/Notizen, lokale Suche und Sperre klinischer Inhalte ohne die erforderlichen unabhängigen Freigaben |
| Fotoimporte | Tatsächliche lokale ZIP-/TAR-Testarchive und browsergesteuerter Takeout-ZIP-Import, erhaltene Metadaten, Vollständigkeitsprüfungen mehrteiliger Exporte, wiederholte Importe und Ablehnung unsicherer Archive |
| Dashboard | Echtes Chromium mit lokalem Python-HTTP-Server und SQLite; der genaue Umfang folgt unten |
| Three.js | Echtes Chromium-WebGL-2-Rendering mit dem SwiftShader-Softwarerenderer, Ressourcenbudgets, Kontextverlust/-wiederherstellung und vollständige Text-/2D-Alternativen; der genaue Umfang folgt unten |
| Release-Nachweise | Echte verschlüsselte Ed25519-Schlüsselerstellung, Signierung und CLI-Verifikation; Manipulation von Bundle/Quellen/Metadaten, fehlerhaftes Vertrauen, Geltungsbereiche, Widerruf, fehlende Hardwarekandidaten, Fixture-/VM-Ablehnung, Quellenblocker und gleichzeitige Dateiänderungen |
| Getrennte Debian-Pakete | Tatsächliche rootlose Bauten erzeugten alle 17 `.deb`-Artefakte. Vollständige Extraktion, eindeutige Dateizuordnung, Starter/Abhängigkeiten, CLI-Start, echte Manifestprüfung und bytegleiche Wiederholungsbauten bestanden. Das Laufzeitregister akzeptierte alle 17 Pakete und 12 Ansichten mit einer privaten dpkg-Statustestdatei; keine Hostinstallation |

Die Quelltests für Datenträger verwenden temporäre Verzeichnisse und ausdrücklich
injizierte Mount-, UUID- und Geräteinformationen. Hardware und privilegierte
Operationen sind kontrollierte Testgrenzen. Echte SQLite-Datenbanken,
Verschlüsselung, Dateihashes, lokales HTTP, Archivparser und der Browser laufen
innerhalb dieser Grenzen. Starts grafischer nativer Programme werden in
HTTP-Tests abgefangen; das prüft weder VLC auf einem Zielgerät noch eine echte
USB-/LUKS-Operation oder eine abgeschlossene Anbieteranmeldung.

## Updateabnahme bestehender Installationen

Die neue [Wartungsoberfläche](MAINTENANCE.de.md) unterstützt automatische Prüfungen,
optionale Downloads/Inhaltsaktivierung und vom Administrator autorisierte
Codeinstallation. Tests erfassen kumulative Kataloge, übersprungene Releases,
gespeicherte Richtlinien, Wiederholungen, Signaturen, genaue Artefakt-/Quellbytes,
konkurrierende Veröffentlichung und unterbrochene Uploads. Codeersetzung wartet
laufende Anfragen ab, pausiert App-APIs und sperrt den Tresor. Worker-Beobachtungen
nach neuer Anmeldung und feste Neustart-/Wiederherstellungsaktionen werden geprüft.
GitHub-Schreibzugriffe und systemd/polkit sind ausdrückliche kontrollierte Grenzen;
kein echtes Update in einer grafischen Sitzung oder eine Wiederherstellung nach
Abmeldung/Stromausfall wird behauptet.

Drei tatsächlich ausgeführte isolierte APT-Solvertests prüften die Auswahl von
Debian 13/Sicherheitsupdates und den Ausschluss von OfflineWerk-/Nachfolgeversion-
Paketen. Modellierte native Installationen prüfen genaue Versionen, veraltete
Pläne, Indexfehler und nachträgliche Versionskontrolle. Echte HTTP-Tests schützen
ihre Routen. Imagetests extrahieren tatsächlich Pakete und binden die Eintragung
öffentlicher Schlüssel an Image-Nachweise. Nur lesende SQLite-/HTTP-Beobachtungen
lassen persönliche Dateiinhalte, Sitzungstoken und persönliche Swappfade weg.

Eine gesonderte Prüfung baute 17 Pakete der Version 0.2.1 und drei nichtklinische
Datenpakete, signierte einen ersten kumulativen Katalog mit einem temporären
Testschlüssel und führte einen Herausgeber-Probelauf aus. Der unveränderte
M9-Prüfer akzeptierte den Katalog für amd64 und arm64; öffentliche Richtlinienformate
von Herausgeber und Image stimmten überein. Diese Prüfung erfolgte vor der finalen
Runtime-Integration; die vollständige Suite prüfte anschließend den integrierten
Code. Kein produktiver Signierschlüssel wurde erstellt oder eingetragen.

Der [Veröffentlichungsablauf](maintainers/PUBLISHING.de.md) verlangt den
[echten Debian-Lebenszykluscontainer](maintainers/ACCEPTANCE.de.md): einen älteren
Paketsatz installieren, über dessen installierten signierten Updater aktualisieren,
Backend neu starten, persönliche Daten/Inhalte erhalten und Pakete ohne Löschung
persönlicher Daten entfernen. Hier steht dafür keine Docker Engine bereit. Tests
der Ablaufsteuerung und Nachweisbindung bestanden; der echte Lebenszyklus bleibt
**nicht ausgeführt**. Eine fehlende oder fehlgeschlagene Pflichtprüfung sperrt die
Veröffentlichung, auch beim Probelauf des Workflows.

## Ausgeführte Browsertests

Das [Dashboard-Testprogramm](../tests/dashboard_smoke.cjs) lief mit einem echten
lokalen Chromium-Programm und dem Anwendungsserver. Es prüfte das Vorbereiten
von App-Daten, Speichern/Neuladen von Einträgen, Suche, wörtliche Darstellung von
Text mit schädlich wirkendem Markup, Tresor anlegen/sperren/entsperren,
Aktualisierungssperren bei leerem Vertrauen, gespeicherte Cloud-Verbindungen,
Installation von Übungsanleitungen mit dauerhaften Notizen/Checklisten,
Erste-Hilfe-Freigabestatus und die schematische Körperansicht. Es importierte
außerdem ein synthetisches Takeout-ZIP, spielte eine erzeugte Audiodatei ab,
sprang zu einer anderen Wiedergabeposition, stellte Position und Wiedergabelisten
wieder her, öffnete eine wörtliche Textvorschau, wechselte Englisch/Deutsch und
prüfte eine 390 Pixel breite mobile Ansicht auf horizontalen Überlauf. Anfragen
außerhalb des lokalen Servers wurden abgefangen und abgelehnt; der Lauf
beobachtete keine solchen Anfragen und keine Seitenfehler.

Außerdem wurden alle 17 deklarierten Komponentenversionen angezeigt. Ein eigener
reiner Oberflächentest für den Verlust der Speicherrichtlinie belegte, dass keine
Passwortfelder erscheinen. Backendtests prüften unabhängig davon, dass unsicherer
Speicher den Geheimniszugriff blockiert und den Tresor sperrt.

Der M10-Dashboardlauf prüfte zusätzlich die stabile 24-Stunden-Vorgabe,
speicherte und lud einen anderen Kanal/Modus/Intervall über die echte API,
zeigte die native Wartung und lud einen tatsächlichen lokalen Beobachtungsbericht
als JSON herunter. Der Quellcheckout bestand die Installationsabnahme erwartungsgemäß
nicht; der Bericht behielt Release-/Hardwarefreigabe auf falsch und enthielt kein
Sitzungstoken. Dieser Browserlauf führte keine native Installation oder
Anbieteranmeldung aus.

Das [3D-Testprogramm](../tests/scene3d_smoke.cjs) führte tatsächliche
WebGL-2-Zeichnungen für `body-orientation`, `shelter-frame`, `knot-overhand` und
`panorama-grid` aus. Geprüft wurden Tastaturbedienung und beide Sprachen, kein
dauerhaftes Rendering im Leerlauf, zusammengefasste Eingabeaktualisierungen,
nur ein aktiver Renderer, Ressourcenfreigabe, tatsächlicher
WebGL-Kontextverlust/-wiederherstellung sowie Verhalten ohne WebGL 2. Ein echtes
lokales Bild wurde in die begrenzte Panoramaableitung umgewandelt und sowohl als
3D-Panorama als auch als flaches Ersatzbild angezeigt. Geprüft wurden die mobile
Ansicht sowie das Ausbleiben externer Anfragen und Seitenfehler.

Die gemessenen prozeduralen Szenen verwendeten in dieser Reihenfolge 17/10/4/2
Zeichenaufrufe und 1.652/180/3.072/960 Dreiecke. Die Panoramaableitung verwendete
eine Textur mit 2.048 × 1.024 Pixeln. Das Testprogramm prüfte Obergrenzen von
64 Zeichenaufrufen, 30.000 Dreiecken und 921.600 Canvas-Pixeln, ein
Pixelverhältnis von 1, deaktivierte Kantenglättung sowie die Freigabe von
Geometrien, Materialien und Texturen. Diese Ergebnisse belegen Softwareverhalten
in Chromium mit SwiftShader. Sie belegen keine X270- oder Raspberry-Pi-GPU-
Unterstützung, Hardwarebeschleunigung, Treiberstabilität, Wärmeentwicklung oder
Bildrate auf Zielgeräten. Das Körpermodell dient der schematischen Orientierung
und hat keine klinische Freigabe.

Die frühere Aussage, dass kein ausführbarer Browser verfügbar sei, ist durch
diese Läufe überholt. Das im Image ausgelieferte native Firefox benötigt
weiterhin eine eigene Zielgeräteabnahme; ein Chromium-Lauf deckt nicht alle
Browser oder Grafiksysteme ab.

## Grenzen von Build-, Quellen- und Release-Prüfung

Der Buildexport verlangt installierte Komponentenmanifeste sowie Quellen- und
Speicherrichtliniennachweise. Exporttests verwenden ausdrücklich nicht
bootfähige Formatfixtures, berechnen echte Hashes und rendern lokale
englische/deutsche Dokumentation. Sie prüfen den Exporter, kein installiertes
Debian-System. Image-Konfigurationsnachweise müssen weiterhin ausweisen, dass
keine Laufzeit- oder physische Hardwareprüfung ausgeführt wurde. Insbesondere
belegt ihre bloße Existenz nicht das tatsächliche Swap-, Ruhezustands- oder
Speicherabbildverhalten des installierten Rechners.

`metadata/source-closure.json` erfasst Quellenstatus und ausdrückliche
Sperrgründe. Ohne geprüfte Annahme korrespondierender Quellen für die festgelegte
Flatpak-App, Runtimes und Three.js bleibt das exportierte Bundle blockiert. Der
Hash eines Quellartefakts oder eine exakte Komponentenidentität belegen keine
inhaltliche Lizenz-/Quellenvollständigkeit. Dafür bleibt eine verantwortliche
Prüfung der Artefakte erforderlich.

Der [Release-Nachweisprüfer](maintainers/RELEASE_EVIDENCE.de.md) bindet
Bestätigungen von Prüfern an das genaue Image, vollständige Bundle, Quellen-/
Metadatenbytes und geprüfte Hardwareprofil. Seine Vorlagen beginnen mit
`not-run`. Die produktive Release-Vertrauensrichtlinie hat keine Prüfschlüssel;
Testschlüssel werden dort nie eingetragen. Synthetische positive Testeinträge
kennzeichnen sich ausdrücklich als Testdaten. Der Verifier kann Integrität und
Berechtigung einer Aussage prüfen, aber nicht beweisen, dass eine Person einen
physischen Test ausgeführt hat. Er stuft kein Image hoch und veröffentlicht kein
Release; `hardware_execution_verified`, `public_release_approved` und
`promotion_performed` bleiben selbst bei bestandener Bestätigungsschranke false.

## Historischer Ausgangsstand: Dokumentation und Docker

Der frühere Dokumentationslauf auf `feat/debian-offline-stack` erfasste
**166 erfolgreiche Python-Tests ohne übersprungene Tests**, **16
englische/deutsche Paare** und einen echten Bau von
`offlinewerk_0.1.0_all.deb`. Diese historischen Ergebnisse gelten für jenen
Quellstand. Sie beschreiben weder den heutigen Suiteumfang noch die aktuelle
Anleitungszahl oder die heutige Paketaufteilung. Der ursprüngliche
[Sprachprüfbeleg](evidence/documentation-languages-2026-12-01.json) bleibt
unverändert erhalten, damit sein Geltungsbereich sichtbar bleibt.

Jener Lauf prüfte auch byteidentische Wiederholungsbauten, den extrahierten
CLI-Wrapper, PC-/Pi-/CoMaps-Planbefehle, systemd- und JavaScript-Syntax, lokale
Serverprüfungen, echte Kernel-Dateisperren und OpenSSL-Signaturverifikation.
Seine Exportprüfung renderte mit offiziellem Python-Markdown 3.7 zwei
Downloadseiten und sechs HTML-Anwenderanleitungen sowie die zugehörigen
Markdownkopien und Quellenhinweise. Die Dokumente stammten aus nicht bootfähigen
Testexporten, keinem Installationsimage.

Der frühere [Docker-Prüfbeleg](evidence/docker-build-2026-12-01.json) behält seinen
eigenen Ausgangsstand mit 159 Tests. Offizielles Compose v2.39.4 löste die echte
Konfiguration ohne Daemon auf. Portables PowerShell 7.6.10 lief unter Linux;
12 Bash- und vier PowerShell-Startertests erfassten Docker-Aufrufe. Zehn
Containerablauf- und sechs Loopgerätetests prüften simulierte privilegierte und
Fehlerpfade. Diese Prüfungen führten weder Docker Engine, Docker Desktop/WSL 2,
Windows PowerShell 5.1 noch einen privilegierten Containerbuild aus. Die
implementierte Mount-/Loop-/nspawn-Probe bleibt ein gesondert auszuführender
Schritt auf einem geeigneten Builder.

## Historische Weltkarten-Metadatenprüfung

Die frühere tatsächliche Adapterprobe bestätigte das signierte
CoMaps-Weltmanifest mit **1.161 eindeutigen Dateien** und **100.024.241.944 Byte**.
Sie lud und prüfte Metadaten, keine vollständigen Kartenpakete. Ihre
Mountinformationen stammten aus einem ausdrücklich benannten Testdouble;
produktive Datenträgerprüfungen wurden nicht abgeschaltet. Spätere
Kartenausgaben können sich in Zahl und Größe unterscheiden. Acht festgelegte
App-/Runtime-Commitobjekte und deren offizielle OpenPGP-Signaturen wurden über
beide Architekturen geprüft; das belegt keine vollständige Flatpak-Installation
oder Offlinenavigation.

## Pflege der Dokumentation

Englisch bleibt Standard, mit gepflegten deutschen Gegenstücken als `*.de.md`.
Jedes geänderte Paar wird gemeinsam auf Bedeutung, Befehle, Grenzen und
Navigation geprüft, bevor seine Hashes erfasst werden. Der
Dokumentationsprüfer erkennt fehlende Gegenstücke, lokale Link-/Ankerfehler und
Änderungen seit dem Abgleich; Übersetzungsqualität kann er nicht beweisen. Die
alte Zahl von 16 Paaren oben wird bewusst nicht als aktueller Bestand verwendet.
Exportiertes HTML und paketierte Anwenderanleitungen müssen ebenfalls ohne
Netzzugang lesbar bleiben.

## Noch ausstehende Abnahme

- Der echte Docker-Paketlebenszyklus und der echte GitHub-Veröffentlichungsablauf,
  danach Desktop-polkit/systemd-Update-, Abmelde- und Wiederherstellungstests. Die
  einmalige produktive Signiereinrichtung muss der Herausgeber abschließen.
- Vollständiger Debian-Live-ISO-Build und nativer arm64-Pi-Imagebuild auf einem
  geeigneten Builder; tatsächlicher Docker-Imagebuild und privilegierte
  Containerprobe.
- Tatsächliche Flatpak-Pulls und App-/Runtime-Installation im entstehenden Image
  samt vollständigen korrespondierenden Quellen und deren Prüfung.
- Boot und Installation des exakten Images per BIOS/UEFI mit der vorgesehenen
  Secure-Boot-Konfiguration sowie Erststart auf Pi 4 B und Pi 5.
- Physische X270-/Pi-Prüfungen für Grafik, Eingabe, USB-Gehäuse, verschlüsselte
  Laufwerke, Abziehen/erneutes Einhängen, Stromausfall, Suspend,
  Speicher-/Swap-Richtlinie und Wiederherstellung auf einem zweiten physischen
  Host. Das aktuelle Hardwareprofil bleibt unqualifiziert.
- Verhalten von nativem Firefox und VLC, tatsächliche Codecs, lokale
  Medienleistung und Three.js/WebGL auf jedem echten GPU-/Treiberziel.
- Vollständiger Weltkarten-/großer Wissensdownload, danach CoMaps-Rendering,
  Suche, Routen, Höhenlinien, GNSS und Sprache ohne Netz auf dem Zielgerät.
- Echte Cloud-/NAS-Autorisierung, ausgewählte persönliche Dateiexporte und
  inkrementelle Jobs mit tatsächlichen Anbietern; eine gespeicherte
  Testverbindung ist kein erfolgreicher Kontoabgleich oder
  Vollständigkeitsbeleg für ein ganzes Anbieterkonto.
- Unabhängig freigegebene klinische Inhalte, Übersetzung und
  rechtliche/redaktionelle Prüfung. Übungslektionen und schematische
  Körperorientierung leisten diese Freigabe nicht.
- Echte verantwortete Hardware-/Release-Bestätigungen und eine unabhängig
  freigegebene Vertrauensrichtlinie. Es wurde keine öffentliche
  Release-Freigabe erteilt.
- GitHub Actions und der vorgesehene öffentliche Downloadweg wurden für diesen
  Bericht nicht ausgeführt.

## Belege und nächste Schritte

- [Ein installiertes System aktualisieren](MAINTENANCE.de.md)
- [Installationsbeobachtung und echter Paketlebenszyklus](maintainers/ACCEPTANCE.de.md)
- [Signierte App- und Datenupdates veröffentlichen](maintainers/PUBLISHING.de.md)
- [Build und Downloadpaket](maintainers/BUILD.de.md)
- [Docker-Buildumgebung](maintainers/DOCKER_BUILD.de.md)
- [Raspberry-Pi-Build](maintainers/RASPBERRY_PI.de.md)
- [Hardware-Abnahmefälle](maintainers/HARDWARE_ACCEPTANCE.de.md)
- [Ablauf der Release-Nachweisprüfung](maintainers/RELEASE_EVIDENCE.de.md)
- [3D-Anleitungen und ihre Grenzen](3D_GUIDES.de.md)
- [CoMaps-Profile, Quellen und Buildprüfung](maintainers/COMAPS_BUILD.de.md)
- [Flathub-Metadatenprüfung](evidence/comaps-multiarch-2026-12-01.json)
- [Weltmanifest- und OpenSSL-Prüfung](evidence/comaps-manifest-2026-12-01.json)
- [Weltplanbeleg des tatsächlichen Adapters](evidence/comaps-adapter-plan-2026-12-01.json)
- [Release-Abnahmeanforderungen](RELEASE_GATES.de.md)

Große Images, Karten-/Wissensarchive, persönliche Dateien und private Schlüssel
gehören nicht in dieses Repository. Vorübergehende Testimages werden niemals als
installierbare Downloads angeboten.
