# An OfflineWerk arbeiten

[English](AGENTS.md) | Deutsch

Diese Anweisungen gelten im gesamten Repository. Folge den aktuellen
Anweisungen des Nutzers, wenn sie den gewünschten Arbeitsumfang ändern.

## Repository

Das maßgebliche Repository ist [mauricehuschke/OfflineWerk](https://github.com/mauricehuschke/OfflineWerk).
Verwende den aktuellen Branch `main` als Grundlage für neue Arbeiten.
Historische Prüfbelege behalten den Bezug zu dem Stand, an dem sie erfasst wurden.

## Dokumentation in beiden Sprachen pflegen

Englisch ist die Standardsprache der Dokumentation. Jede Markdown-Anleitung
hat eine deutsche Fassung direkt daneben, mit `.de` vor der Erweiterung:
`README.md` und `README.de.md` beziehungsweise `INSTALL.md` und `INSTALL.de.md`.

Aktualisiere bei jeder Ergänzung oder Änderung einer Anleitung beide
Sprachfassungen innerhalb derselben Änderung. Die deutsche Kopie ist eine
gepflegte Übersetzung, kein Archiv einer älteren Ausgabe. Funktionen, Befehle,
Voraussetzungen, Grenzen und Prüfstand müssen in beiden Fassungen übereinstimmen.

Setze direkt unter den Titel einen Link zur anderen Sprache. Lokale
Dokumentlinks bleiben in der aktuellen Sprache; der ausdrückliche Sprachwechsel
verweist auf das Gegenstück. Prüfe Überschriftenanker, wenn du Überschriften
übersetzt. Skriptnamen, Optionen, Pfade, Kennungen, Hashes und ausführbare
Beispiele müssen gültig bleiben. Verwende Inline-Markdownlinks und
`#`-Überschriften (ATX). Die Prüfung weist Referenzlinks, HTML-Links und
Setext-Überschriften ausdrücklich zurück, statt sie unbemerkt zu überspringen.
Setze wörtliche Linkbeispiele in abgetrennte Codeblöcke.
Übersetze erläuternde Texte und Kommentare,
wo es sinnvoll ist. Zitiere die tatsächlichen Oberflächenbeschriftungen: Eine
Übersetzung der Dokumentation übersetzt nicht die Anwendung.

Jede README richtet sich an Endanwender. Bau-, Integrations- und Pflegehinweise
gehören nach `docs/maintainers/`. Erhalte Quellenverweise und benenne eindeutig,
welche Prüfungen durchgeführt wurden; eine erfolgreiche Quell- oder Paketprüfung
ist kein abgeschlossener Imagebau, Installations- oder Hardwaretest.

## Dokumentationsänderungen abgleichen und prüfen

1. Aktualisiere das englische Dokument und sein deutsches Gegenstück.
2. Prüfe Bedeutung, Beispiele, Grenzen und lokale Links beider Fassungen zusammen.
3. Erfasse nur die tatsächlich abgeglichenen Paare mit dem englischen Pfad
   relativ zum Repository, beispielsweise:

   ```bash
   python3 scripts/check-docs.py --record docs/maintainers/DOCKER_BUILD.md
   ```

4. Führe die vollständige Dokumentationsprüfung aus:

   ```bash
   python3 scripts/check-docs.py --check
   ```

Committe beide Dokumente und `docs/translation-status.json` gemeinsam. Die
Prüfung erfasst die Markdown-Dateien im Hauptverzeichnis sowie unter `docs/`
und `catalogs/`. Sie erkennt fehlende Gegenstücke, fehlende Sprachwechsel,
kaputte lokale Datei- oder Überschriftenlinks, unbeabsichtigte Sprachwechsel
und seit dem erfassten Abgleich veränderte Inhalte. Sie bestätigt **keine
inhaltliche Gleichwertigkeit**. Aktualisiere Hashes nicht bloß, um eine nicht
abgeglichene Übersetzung zu verbergen.

`--record` lässt sich für mehrere abgeglichene Paare wiederholen. `--record-all`
ist für die erste Bestandsaufnahme oder einen bewussten Abgleich aller Paare
vorgesehen. Der bestehende manuelle CI-Workflow und `scripts/check-build.sh`
führen die lesende Dokumentationsprüfung aus; das Erfassen von Hashes darf
niemals ein automatischer Validierungsschritt sein.

## Offline-Dokumentation benutzbar halten

Der Distributionsexport liefert englische und deutsche Downloadseiten,
Anwenderanleitungen und Quellenhinweise. Das Debian-Paket enthält beide
Dokumentationssprachen. Passe bei Änderungen an exportierten Anleitungen oder
generierten Texten in `scripts/build-distribution.py` beide Sprachen an und
prüfe die tatsächlich gerenderten lokalen Links. Nimm die deutsche README und
diese Anweisungen auch in die Quellarchive auf. Führe keine Netzabhängigkeiten
für das Lesen der exportierten Anleitungen ein.
