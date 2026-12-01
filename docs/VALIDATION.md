# Prüfung des ersten Entwicklungsstands

Prüfdatum: **1. Dezember 2026**. Zielplattform: Debian 13/trixie amd64.
Dieser Bericht gehört zum Quellstand des ersten Entwicklungs-PRs.

## Tatsächlich ausgeführt

| Prüfung | Ergebnis |
|---|---|
| `PYTHONPATH=src python3 -m unittest discover -s tests -v` | **90 Tests erfolgreich** |
| `bash scripts/check-build.sh` | Buildprüfungen und Shellsyntax erfolgreich |
| `node --check` für Hauptoberfläche, Rasterkartenbetrachter und Browserharness | Erfolgreich |
| Rootloser Build `bash scripts/build-deb.sh dist` | `.deb` erfolgreich erzeugt |
| Paket zweimal aus demselben Quellbaum bauen und vergleichen | Im Buildtest byteidentisch |
| Extrahierten tatsächlichen CLI-Wrapper aufrufen | Hilfe einschließlich Importkette funktioniert |
| `systemd-analyze verify` | Units syntaktisch geprüft; Executable für Existenzprüfung auf lokalen Wrapper umgebogen |
| Echter Loopback-HTTP-Server | Authentifizierung, Host/Origin, Dateifreigabe, fehlende HDD und Kartenendpunkte geprüft |
| Echte Kernel-Dateisperren | Konkurrierende Datenjobs ausgeschlossen |
| Echte OpenSSL-Ed25519-Verifikation | Gültige Signatur akzeptiert, manipulierte Daten zurückgewiesen |
| Tatsächliches CoMaps-Manifest per HTTPS | Signatur, 1.161 eindeutige Dateien und 100.024.241.944 Byte bestätigt |
| Tatsächlicher `WorldMapManager.plan()` gegen Anbieter | Nur Metadaten geladen; Plan erfolgreich gespeichert und geprüft |

Die 90 Tests umfassen 24 Content-/Cloud-/Importtests, 15 Storage-/Konfigurationstests,
19 Weltkartentests, 13 HTTP-/Startertests, 6 CoMaps-Profil-/Runtimetests und
13 Build-/Installertests. Sie verwenden für nicht vorhandene Hardware bewusst
injizierte Mountinformationen. Das ist kein physischer USB-/LUKS-Test.

Die reale Weltplanprobe verwendete ebenfalls ein ausdrücklich benanntes
Storage-Testdouble. Die Produktionsprüfungen für UUID, echten Mountpunkt,
externes Dateisystem und 20-GiB-Reserve wurden nicht abgeschaltet.

## Geprüfte Fehlerpfade

Abgezogene/falsche/schreibgeschützte HDD, veränderte Mountinstanz, Symlinks,
Pfadtraversal, parallele Schreibaufträge, fehlende Reserve, abgebrochene Downloads,
ungültige Fortsetzungsbereiche, falsche Größen und Prüfsummen, unvollständiges
Weltarchiv, beschädigte Metadaten, Stromausfall-ähnliche Commitfehler, fehlerhafte
Rückkehr zur Vorversion, fehlende oder unpassende CoMaps-Runtime und unterbrochene
Vorbereitung des CoMaps-Arbeitsprofils.

## Noch nicht ausgeführt

- Ein vollständiger MWM-Weltdownload und ein großer ZIM-Download.
- Tatsächliches Flatpak-Pull/Deployment der App und Runtimes. Der Installer wurde
  geprüft und sein Plan ausgeführt; die Zielmaschine wurde nicht verändert.
- Vollständiger Debian-ISO-Build, Installer, Secure Boot, Legacy-Boot oder X270-Start.
- Grafischer End-to-End-/Playwright-Lauf: Ein ausführbares Chromium fehlt in
  dieser Umgebung; der Downloadversuch wurde mit HTTP 403 blockiert.
- CoMaps-Rendering, reale Routenergebnisse, Höhenlinien, GPS-Positionierung oder
  Sprachausgabe auf Linux.
- Echte Cloud-Anmeldung, persönliche Dateiexporte und Wiederherstellung auf einer
  zweiten physischen Platte.
- GitHub Actions: Der Workflow ist manuell auslösbar, wurde für diesen Bericht
  aber nicht auf GitHub ausgeführt.

Diese offenen Punkte verhindern die Einstufung als fertig abgenommenes
Offlinesystem. [RELEASE_GATES.md](RELEASE_GATES.md) beschreibt die nächste Abnahme.

## Reale Quellenbelege

- [Unabhängige Manifest- und OpenSSL-Prüfung](evidence/comaps-manifest-2026-12-01.json)
- [Planprüfung mit dem tatsächlichen Adapter](evidence/comaps-adapter-plan-2026-12-01.json)
- [CoMaps-Profil mit App- und Runtime-Commits](../profiles/comaps.json)

Die großen Karten-/Wissensarchive und private Cloud-Dateien sind nicht im
Repository enthalten. Die genannten Größen beziehen sich auf das überprüfte
Anbietermanifest dieses Tages und können bei späteren Ausgaben abweichen.
