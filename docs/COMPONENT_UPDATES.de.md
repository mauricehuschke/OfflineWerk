# OfflineWerk-Anwendungen und Inhalte aktualisieren

[English](COMPONENT_UPDATES.md) | Deutsch

OfflineWerk kann signierte Komponentenpakete prüfen, kompatible Inhalte auf
deiner Datenplatte aktualisieren und für Anwendungspakete auf der Systemplatte
eine Administrator-Authentifizierung anfordern. Anwendungen, Konnektoren und
Inhalte haben eigene Versionen. Ein Betriebssystemabbild bleibt eine gesonderte
Veröffentlichung.

Diese Entwicklungsversion liefert den Updater und die Signierwerkzeuge. Sie
enthält keinen Projekt-Signierschlüssel und behauptet nicht, dass unabhängig
veröffentlichte Anwendungspakete bereits verfügbar sind. Solange ein
Administrator keinen unabhängig geprüften öffentlichen Schlüssel hinterlegt,
meldet der Updater `trust_unconfigured` und lehnt neue Komponenten ab.
Vorhandene Offline-Sammlungen bleiben lesbar.

## System prüfen

Öffne **Updates** im Dashboard. Dort siehst du Veröffentlichungsvertrauen,
Komponentenversionen und einen eventuell unvollständigen Vorgang. Gib ein
vollständiges Paketverzeichnis ein und wähle **Ohne Installation prüfen**.
Eine erfolgreiche Prüfung aktiviert **Geprüftes Paket anwenden**. Downloads und
längere Prüfungen laufen als sichtbare Hintergrundaufgaben. Füge bei einer
freigegebenen Online-Veröffentlichung ihre Katalogadresse ein und wähle
**Auf Datenplatte herunterladen**; prüfe das entstandene Verzeichnis vor dem Anwenden.

Schließe deine registrierte Datenplatte an und entsperre sie. Öffne das
OfflineWerk-Dashboard und prüfe den Datenträgerstatus. Die Befehlszeilenansicht:

```bash
offlinewerk-components status
```

Das Ergebnis zeigt hinterlegte Vertrauensschlüssel, installierte Komponenten,
zurückgezogene Ausgaben und eine eventuell unvollständige Transaktion. Eine
Komponentenversion belegt keine vollständige Abnahme ihrer Inhalte, Konten oder
Hardware.

## Offline-Paket installieren

Beziehe das vollständige Paket aus einer freigegebenen OfflineWerk-Veröffentlichung.
Lasse `catalog.json` und alle darin genannten Nutzdateien im gleichen Verzeichnis
auf USB- oder Datenplatte. Prüfe zuerst das vollständige Verzeichnis:

```bash
offlinewerk-components inspect /media/you/TRANSFER/offlinewerk-bundle
```

Die Prüfung liest Dateien und kontrolliert Signaturen, Herausgeberberechtigung,
Gültigkeitsdauer, genaue Längen und Hashes, Architektur, Abhängigkeiten und
Datenkompatibilität. Sie installiert nichts. Ein Inhaltsschlüssel darf keine
Anwendung freigeben.

Wende das geprüfte Paket anschließend an:

```bash
offlinewerk-components apply /media/you/TRANSFER/offlinewerk-bundle
```

Inhalte werden als unveränderliche Ausgabe auf der HDD aktiviert. Vorherige
Ausgaben und persönliche Daten bleiben erhalten. Vor kompatiblen Updates
sichert OfflineWerk die betroffenen Anwendungsdatenbanken konsistent,
einschließlich Konnektorinstanzen. Anwendungspakete benötigen die
Administrator-Abfrage des Desktops; deren Abbruch lässt die Aufgabe sichtbar
unterbrochen. Abhängigkeitspakete müssen bereits installiert oder im lokalen
APT-Cache verfügbar sein. Der Komponenteninstaller lädt fehlende Systempakete
nicht stillschweigend nach.

Meldet das Ergebnis `restart_required`, schließe die betroffenen Anwendungen
und starte die OfflineWerk-Sitzung neu, bevor du den neuen Code verwendest.
Es erfolgt kein automatischer Neustart. Ein Komponentenupdate ersetzt deine
neueren Änderungen niemals durch eine alte persönliche Datenbank.

## Veröffentlichung bei bestehender Verbindung laden

Verwende die genaue URL des signierten Katalogs aus der freigegebenen
Veröffentlichung:

```bash
offlinewerk-components fetch "$CATALOG_URL"
```

Setze `CATALOG_URL` auf diese tatsächliche HTTPS-URL unter den GitHub-Releases
des OfflineWerk-Repositorys. Eine voreingestellte Release-URL oder erfundene
aktuelle Version wird nicht mitgeliefert. Der Befehl legt ein vollständiges Paket
im HDD-Staging ab und meldet dessen Pfad. Führe für diesen Pfad `inspect` und
`apply` aus. Unterbrochene Dateidownloads können fortgesetzt werden; die
vollständigen Bytes müssen dennoch den signierten Hash- und Längenprüfungen
entsprechen. Ein unvollständiger Download ersetzt keine aktive Ausgabe.

## Unterbrochenes Update fortsetzen

Schließe dieselbe Datenplatte wieder an und halte das ursprüngliche Paket bereit:

```bash
offlinewerk-components recover
```

Die Wiederherstellung prüft das Paket erneut und setzt kompatible Schritte fort.
Sie erhält die ursprüngliche Sicherung vor dem Update und löscht keine
persönlichen Änderungen nach der Unterbrechung. Eine fehlende Platte, ungültige
Signatur, zurückgezogene Version oder ein abgelaufener Katalog verhindert weitere
Aktivierung.

Ist das Paket abgelaufen oder nicht mehr verfügbar, prüfe `status`. Um seine
verbleibenden Schritte zu verwerfen, verwende die genaue ID der offenen
Transaktion:

```bash
offlinewerk-components cancel --transaction "$TRANSACTION_ID"
```

Dies erhält bereits angewendete Änderungen und gleicht geprüfte aktive Inhalte
ab; es deinstalliert kein Paket und stellt keine Datenbank zurück. Beziehe danach
ein neues freigegebenes Paket. Eine fehlgeschlagene Systempaketinstallation kann
weiterhin eine Reparatur des APT-/dpkg-Zustands durch einen Administrator
erfordern, bevor ein weiteres Softwareupdate möglich ist.

## Ablehnungen verstehen

| Zustand | Vorgehen |
|---|---|
| `trust_unconfigured` | Bitte den Administrator, den unabhängig geprüften öffentlichen Schlüssel des Herausgebers zu hinterlegen. |
| `invalid_signature`, `artifact_integrity` | Beziehe das Paket erneut aus der freigegebenen Veröffentlichung; schalte die Prüfung nicht aus. |
| `catalog_expired`, `clock_invalid` | Prüfe Systemdatum und Uhrzeit; beziehe aktuelle signierte Metadaten. Vorhandene Inhalte werden wegen abgelaufener Metadaten nicht gelöscht. |
| `catalog_replay`, `unsafe_rollback` | Verwende eine neuere kompatible Veröffentlichung. Ältere Software darf persönliche Daten nicht stillschweigend zurücksetzen. |
| `schema_incompatible`, `migration_unsupported` | Verwende einen unterstützten Veröffentlichungs-/Migrationsweg; behalte Daten und Sicherungen. |
| `insufficient_space` | Schaffe Platz für aktive Ausgabe, Kandidat, Sicherungen und Reserve. Vorhandene Daten werden nicht automatisch gelöscht. |
| `component_revoked` | Verwende die zurückgezogene Ausgabe nicht weiter und beziehe einen freigegebenen Ersatz. |
| `update_pending` | Setze zuerst die aktuelle Transaktion fort oder verwirf ausdrücklich die verbleibenden Schritte. |

Eine externe Platte ist nicht ihre eigene Sicherung. Bewahre persönliche Daten
und Wiederherstellungsmaterial zusätzlich unabhängig auf. Öffentliche Freigabe
und tatsächliche Hardwareabnahme bleiben von diesen Prüfungen auf Quellcodeebene
getrennt.

Details für Administratoren und Herausgeber stehen in der
[Wartungsanleitung für Komponentenupdates](maintainers/COMPONENT_UPDATES.de.md).
