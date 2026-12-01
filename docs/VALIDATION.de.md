# Prüfstand der OfflineWerk-Distribution

[English](VALIDATION.md) | Deutsch

Prüfdatum: **1. Dezember 2026**. Buildziele: `pc-amd64` und
`raspberrypi-arm64` für Pi 4 Model B und Pi 5. Der Bericht beschreibt
Quell- und Paketprüfungen. Es wurde hier kein vollständiges Betriebssystemabbild
gebaut, gebootet oder auf einem Zielgerät installiert.

## Tatsächlich ausgeführt

| Prüfung | Ergebnis |
| --- | --- |
| Gesamte Python-Testsuite | **166 Tests erfolgreich**, keine übersprungenen Tests im dokumentierten Lauf |
| `scripts/check-build.sh` | Shellsyntax und neun Paket-/Startprüfungen erfolgreich |
| Rootloser Debian-Paketbau | `offlinewerk_0.1.0_all.deb` tatsächlich erzeugt |
| Zwei Paketbauten aus identischem Quellbaum | Byteidentisch im Pakettest |
| Extrahierter tatsächlicher CLI-Wrapper | Hilfe und Importkette funktionieren |
| PC- und Pi-Gesamtbuild mit `--plan` | Tatsächlich ausgeführt; keine Dateien, Downloads oder privilegierten Änderungen |
| Pi-Boardplan und beide CoMaps-Architekturpläne | Tatsächlich ausgeführt, ohne Installation |
| Docker-Compose-Konfiguration | Mit offiziellem Compose v2.39.4 tatsächlich aufgelöst: PC, Pi und feste Builder-Image-ID; ohne Daemonkontakt |
| Bash- und PowerShell-Starter | Beide Plan-Aufrufe tatsächlich ausgeführt; 12 Bash- und 4 PowerShell-Tests mit erfassten Docker-Aufrufen erfolgreich |
| Containerablauf und Loopallocator | 10 Ablauf-/Fehlerpfadtests und 6 Kernel-API-/Geräteidentitätstests erfolgreich; privilegierte Operationen simuliert |
| Downloadexport | Mit ausdrücklich nicht bootfähigen Formatfixtures im temporären Testverzeichnis geprüft; echte SHA256-Werte berechnet |
| HTML-Anwenderanleitungen | Mit offiziellem Python-Markdown 3.7 tatsächlich auf Englisch und Deutsch gerendert; lokale Links, Überschriftenanker und Sprachattribute geprüft |
| Zweisprachige Dokumentation | 15 bestehende Anleitungen und die Projektanweisungen in beiden Sprachen vorhanden; Paar-Hashes und lokale Navigation geprüft |
| JS-Syntax | Hauptoberfläche, Rasterkartenbetrachter und Browserharness erfolgreich geprüft |
| systemd-Unit-Syntax | Benutzer-Units und Pi-Erststart-Unit geprüft; nur der Executable-Pfad für die lokale Existenzprüfung angepasst |
| Lokaler HTTP-Server | Authentifizierung, Host/Origin, Dateifreigabe und neue Einrichtungsaktionen geprüft |
| Echte Kernel-Dateisperren | Konkurrierende Datenjobs ausgeschlossen |
| Echte OpenSSL-Ed25519-Verifikation | Gültige Signatur akzeptiert, manipulierte Daten zurückgewiesen |
| Flathub-Metadaten beider Architekturen | Acht konkrete App-/Runtime-Commitobjekte und offizielle OpenPGP-Signaturen geprüft |
| Eingebaute CoMaps-Metadaten | Hashkette bis Appversion, Kartenkatalog und Buildmanifest geprüft |
| Raspberry-Pi-Basisreferenz | Offizieller Archivpfad, SHA256, `.info` und pi-gen-Revision anhand kleiner Originalmetadaten geprüft |

Die 166 Tests umfassen 16 HTTP-/Startertests, 5 APT-Quelltests,
9 Paket-/Starttests, 12 CoMaps-Installer-/Architekturtests, 24 Content-/Cloudtests,
10 Distributions-/Exporttests, 6 Navigationstests, 11 Pi-Build-/Erststarttests,
15 Storagetests, 19 Weltkartentests, 10 Containerablauftests, 16 Docker-Startertests
und 6 Loopallocatortests sowie 7 Dokumentationstests.

Python-Markdown 3.7 wurde für die lokale Exportprüfung aus seinem offiziellen
Quelltag verwendet. Auf dem Debian-13-Buildhost stellt `python3-markdown` die
Bibliothek bereit; der manuelle CI-Workflow installiert dieses Paket ebenfalls.
Keine Validierungsabhängigkeit wurde in das Laufzeitpaket eingeschleust.

Für die Docker-Erweiterung wurden offizielle portable Compose- und PowerShell-
Programme außerhalb des Projekts verwendet und gegen ihre veröffentlichten
SHA256-Werte geprüft. PowerShell 7.6.10 lief tatsächlich unter Debian 13. Die
Startertests erfassen Argumente, Kontextwahl, Architekturgrenzen und Fehlercodes
mit einem eigens dafür erzeugten Docker-Testprogramm. Sie belegen weder eine
Docker-Engine noch Windows PowerShell 5.1 oder Docker Desktop unter Windows.
Die Compose-Prüfung löst das echte YAML mit Compose auf; dafür ist kein Daemon
erforderlich. Die Containerprobe für Mounts, Dateisysteme, Loopgeräte und nspawn
ist implementiert, wurde hier aber mangels Engine nicht ausgeführt.

## Englische und deutsche Dokumentation

Die 15 bestehenden Anleitungen verwenden nun Englisch als Standard und besitzen
gepflegte deutsche Kopien als `*.de.md`. Die Projektanweisungen folgen derselben
Konvention; insgesamt sind es 16 Paare. Ursprüngliche Befehle, Pfade, Hashes,
Prüfgrenzen und tatsächliche deutsche Oberflächenbeschriftungen blieben erhalten.
Sprachverweise und übersetzte Überschriftenanker wurden anhand der tatsächlichen
Dateien geprüft.

Der Exporter hat zwei Downloadseiten und sechs HTML-Anwenderanleitungen
wirklich gerendert, ergänzt durch sechs Markdownkopien und zwei Quellenhinweise.
Der Exporttest prüfte lokale Links, Sprachattribute und erzeugte Prüfsummen
mit einer ausdrücklich nicht bootfähigen temporären Formatfixture. Das echte
Debian-Paket wurde mit beiden Dokumentationssprachen gebaut und extrahiert;
Wiederholungsbauten blieben byteidentisch. Die Quellarchivprüfungen erfassen die
deutsche README und die Projektanweisungen. Das war eine Dokument- und
Paketprüfung, kein Imagebuild.

Die Dokumentationsprüfung erkennt fehlende Gegenstücke, kaputte lokale Links
und Änderungen seit dem letzten erfassten Paarabgleich. Ihre Hashes bestätigen
keine inhaltliche Gleichwertigkeit; beide Texte müssen weiterhin geprüft werden.
Der Docker-Prüfbeleg behält sein früheres Ergebnis mit 159 Tests; der Gesamtlauf
nach dieser Dokumentationsänderung bestand 166 Tests. Siehe den
[Sprachprüfbeleg](evidence/documentation-languages-2026-12-01.json).

## Wesentliche geprüfte Fehlerpfade

- Fehlender, falscher, schreibgeschützter oder zwischenzeitlich ausgetauschter
  Datenträger; Symlinks, Pfadtraversal und unzureichende Platzreserve.
- Abgebrochene und beschädigte Downloads, ungültige Fortsetzungsbereiche,
  unvollständiges Weltarchiv und fehlgeschlagene atomare Aktivierung.
- Falsche Architektur, abweichende Runtime-Commits, veränderter
  Repositorydeskriptor und manipuliertes eingebautes Quellmanifest.
- Vorhandene Builddaten bleiben erhalten. Arbeitsverzeichnisse innerhalb der
  erfassten Quellordner, überlappende Ausgabeordner und Symlinkpfade werden
  abgelehnt. Ein Fehlertext oder fehlendes Image wird nicht zum Release.
- Der Export verlangt passende Installationsquittungen, vollständige exakte
  APT-Quellnachweise und existierende Quellarchive. Hardwaretests werden auch
  bei erfolgreichem Export nicht als ausgeführt markiert.
- Pi-Partitionslayout und Grenzen, native Architektur, entfernte
  Image-Identitäten sowie eigene Benutzeranlage ohne Standardkennwort.
- Erstbenutzernamen werden gegen Benutzerkonten und Gruppen geprüft. Eine
  unterbrochene Anlage mit vorgemerkter gleichnamiger Gruppe erlaubt eine neue
  Namenswahl und blockiert die Anmeldung nicht dauerhaft.
- Docker-Starter weisen entfernte Daemons, Windows-Container, falsche native
  Architekturen und unpassende Builder-Images zurück. Fehlercodes bleiben
  erhalten; bestehende Ausgaben und Arbeitsvolumes werden nicht überschrieben.
- Der Containerablauf trennt Werkzeugcheck und Abbildbau, übernimmt Quellen
  in eine eigene Linux-Arbeitskopie und meldet fehlende Exportartefakte als
  Fehler. Die Loopverwaltung prüft Kernel-Geräteidentitäten und erhält fremde
  Zuordnungen auch bei einem simulierten Allokationsrennen.
- Die Laufwerksverwaltung lässt sich vor der Plattenbindung anfordern; die
  Cloud-Anmeldung verlangt die Datenplatte. Fremde Webseiten und zusätzliche
  Befehlsparameter werden vor einem Programmstart zurückgewiesen.

Storage- und Hardwareinformationen werden in den Quelltests gezielt injiziert.
Prozessstarts zu grafischen Programmen werden in den HTTP-Tests abgefangen.
Das ist kein physischer USB-/LUKS-Test und kein tatsächlich durchlaufener
Cloud-Anmeldedialog.

## Reale Weltarchiv-Metadatenprüfung

Die vorher ausgeführte echte Adapterprobe bestätigte das signierte
CoMaps-Weltmanifest mit **1.161 eindeutigen Dateien** und
**100.024.241.944 Byte**. Dabei wurden ausschließlich Metadaten geladen und
geprüft, keine vollständigen Kartenpakete. Die Mountinformationen der
Adapterprobe stammten aus einem ausdrücklich benannten Testdouble; die
Produktionsregeln wurden nicht abgeschaltet. Spätere Ausgaben können andere
Größen haben.

## Noch offen

- Erster vollständiger Debian-Live-ISO-Build und nativer arm64-Pi-Imagebuild.
  Die aktuelle Umgebung hat keine nutzbaren Root-/Buildwerkzeuge und nur etwa
  17 GiB freien Platz; der Gesamtbuilder verlangt mindestens 100 GiB.
- Tatsächlicher Docker-Builderimagebau und privilegierter Containerlauf,
  einschließlich der kleinen Mount-/Loop-/nspawn-Probe. Hier steht keine
  Docker-Engine zur Verfügung. Docker Desktop/WSL 2 und Windows PowerShell 5.1
  sind nicht in dieser Linux-Prüfung enthalten.
- Tatsächliches Flatpak-Pull und Deployment aller Programme/Runtimes im Image.
- Boot und Installation des konkreten ISO in BIOS/UEFI, Secure Boot sowie
  Erststart auf Pi 4 B und Pi 5.
- Grafischer End-to-End-/Playwright-Lauf. Ein ausführbarer Browser fehlt hier;
  der vorherige Chromium-Download scheiterte mit HTTP 403.
- Vollständiger Weltkarten-/großer Wissensdownload, CoMaps-Rendering, Suche,
  Routen, Höhenlinien, GNSS und Sprachausgabe ohne Netz auf der Zielhardware.
- Echte Cloud-Anmeldung, persönliche Dateiexporte und Wiederherstellung auf
  einem zweiten physischen Datenträger.
- Vollständige korrespondierende Quellen der mitgelieferten Flatpak-App und
  ihrer Runtimes. Der konkrete Befund steht in der CoMaps-Bauanleitung;
  `release.json` bleibt ausdrücklich keine öffentliche Release-Freigabe.
- GitHub Actions wurde für diesen Bericht nicht ausgeführt.

## Belege und nächste Abnahme

- [Build und Downloadpaket](maintainers/BUILD.de.md)
- [Docker-Buildumgebung](maintainers/DOCKER_BUILD.de.md)
- [Docker-/Compose-/PowerShell-Prüfbeleg](evidence/docker-build-2026-12-01.json)
- [Raspberry-Pi-Build](maintainers/RASPBERRY_PI.de.md)
- [CoMaps-Profile, Quellen und Buildprüfung](maintainers/COMAPS_BUILD.de.md)
- [Architekturübergreifende Flathub-Metadatenprüfung](evidence/comaps-multiarch-2026-12-01.json)
- [Unabhängige Weltmanifest- und OpenSSL-Prüfung](evidence/comaps-manifest-2026-12-01.json)
- [Weltplanprüfung mit dem tatsächlichen Adapter](evidence/comaps-adapter-plan-2026-12-01.json)
- [Abnahmeanforderungen](RELEASE_GATES.de.md)

Große Binärabbilder, Karten-/Wissensarchive und private Cloud-Dateien gehören
nicht in dieses Repository. Die Tests erzeugen keine Platzhalterabbilder, die
als installierbare Downloads ausgegeben werden.
