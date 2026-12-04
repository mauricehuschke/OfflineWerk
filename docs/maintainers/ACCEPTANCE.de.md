# Installation und Updateweg prüfen

[English](ACCEPTANCE.md) | Deutsch

OfflineWerk bietet zwei verschiedene Prüfungen: eine nur lesende Beobachtung
des installierten Desktops und einen destruktiven Paketlebenszyklustest, der auf
einen wegwerfbaren Docker-Container beschränkt ist. Keines der Ergebnisse erteilt
eine Hardware-, Medizininhalt- oder öffentliche Release-Freigabe. Die
ursprünglichen [Release-Abnahmen](../RELEASE_GATES.de.md) gelten weiterhin.

## Einen installierten Desktop beobachten

Öffne im Dashboard **Updates → Diese Installation prüfen → Installationsbericht
erstellen**. Die Ergebnisse erscheinen lokal und können als JSON über das normale
Downloadverzeichnis und die Dateirechte deines Browsers heruntergeladen werden.
Kein Bericht wird hochgeladen. Beende laufende Aufgaben vor der Prüfung. Dieselben
nur lesenden Prüfungen sind auch über den folgenden Kommandozeilenaufruf verfügbar,
der zusätzlich eine private Ausgabedatei unterstützt.

Führe Folgendes als Desktopnutzer aus, nachdem OfflineWerk geöffnet und die
registrierte Datenplatte angeschlossen ist:

```bash
python3 -I /usr/share/offlinewerk/scripts/accept-installed.py
```

Zum Aufbewahren eines Berichts ergänze `--output` mit einem neuen Dateinamen in
einem vorhandenen Verzeichnis deiner Datenplatte. Der Befehl lehnt vorhandene
Dateien und symbolische Ausgabepfade ab; er erstellt eine private Datei mit Modus
`0600`. `--config` wählt eine andere Hostbindung, `--port` den Port der lokalen
OfflineWerk-Oberfläche. Berichte werden nicht automatisch an einen Server gesendet.

Die Prüfung erfasst:

- Identität, Version und verfügbare Abhängigkeiten installierter
  Debian-Komponenten, danach die Hashes der tatsächlich paketierten Dateien
  unter `/usr`. Vom Administrator bearbeitete `/etc`-Konfigurationsdateien sind
  von der Bytegleichheit ausgenommen; das Updatevertrauen wird gesondert geprüft.
- Das Ergebnis von Debians `dpkg --audit` und den aktuellen Speicherschutz des
  Prozesses/Hosts.
- Eingetragene, nicht widerrufene Signierrollen für Code und Inhalte. Diese
  Prüfung lädt keinen Katalog und bestätigt nicht die Identität des eingetragenen
  Herausgebers.
- Den registrierten externen Datenträger und Integrität/Schema der App-Datenbanken.
  SQLite wird unveränderlich und nur lesend geöffnet; aktive Journale oder eine
  sich ändernde Datenbank führen zu einer fehlgeschlagenen Beobachtung statt zum
  Lesen eines veralteten Stands.
- Den aktiven Nutzerdienst des Managers und authentifizierte lokale
  Dashboard-/Statusendpunkte, einschließlich gleicher laufender und installierter
  Kernversion.

Das JSON enthält `checks` mit den Ergebnissen `passed`, `failed`, `unavailable`
oder `not-run`. Jeder Eintrag enthält begrenzte Belege oder einen Diagnosecode.
Zugriffstokens, Kontoinhalte, persönliche Dateinamen und Datenbanknutzdaten werden
ausgelassen. Enthalten sind Version, Hardwaremodell, Speicherkapazität und ein
Hash der Datenträgeridentität. Prüfe einen Bericht vor der Weitergabe.

Exitcode `0` bedeutet, dass alle automatischen Beobachtungen bestanden wurden;
`2` bedeutet, dass mindestens eine nicht bestand; `1` bedeutet, dass der Bericht
nicht erstellt werden konnte. Auch bei `0` bleiben `acceptance_complete`,
`hardware_execution_verified` und `public_release_approved` false. Kaltstarts,
physische Datenträger-/Stromfehler, natives GPU-/Medienverhalten, echte
Anbieterexporte, klinische Prüfung und Quellen-/Release-Freigabe bleiben getrennte
Fälle mit `not-run`. Ein Quellcheckout erfüllt die Prüfung installierter
Komponenten nicht.

Die Prüfung installiert oder entfernt keine Pakete, formatiert/mountet keinen
Datenträger, migriert keine Datenbank, ändert keinen Swap, entsperrt keinen
Zugangsdaten-Tresor und startet keinen Dienst neu. Ist eine Datenbank beschäftigt,
beende die betreffende Arbeit regulär und wiederhole die Beobachtung.

## Tatsächliche Paketupdates in Docker prüfen

Dieser Test verwendet echte APT-/dpkg-Installation und die **installierte**
OfflineWerk-Updateengine. Übergib einen vollständigen älteren Paketbau
und ein neueres signiertes Bundle mit höherer Kernversion, mindestens einer
höheren App- und Engineversion sowie einem Inhaltspaket. Verwende beispielsweise
den tatsächlichen `0.2.0`-Paketsatz als Ausgang für `0.2.1`. Zweimaliger Quellbau
mit unveränderten Versionen prüft keine Aktualisierung.

[Komponentenpakete](COMPONENT_PACKAGES.de.md) und
[signierte Komponentenupdates](COMPONENT_UPDATES.de.md) beschreiben die Paket-,
Katalog- und Vertrauensverträge. Wähle die öffentliche Signierrichtlinie unabhängig
vom Bundle; der Prüfer lehnt eine darin enthaltene Vertrauensdatei ab. Private
Signierschlüssel gehören niemals in die Abnahmeeingaben.

Bereite das eigene Debian-13-Abhängigkeitsimage auf einem Rechner mit lokaler
Docker Engine oder der Linux-Engine von Docker Desktop vor:

```bash
docker build --tag offlinewerk-acceptance:local docker/acceptance
```

Diese Vorbereitung benötigt Internetzugang für Debian-Pakete. Für einen
festgelegten Builder setze `--build-arg DEBIAN_BASE=debian:13-slim@sha256:...` auf
einen unabhängig geprüften Imagedigest. Der Prüfer erfasst und verwendet die
aufgelöste unveränderliche Docker-Image-ID. Veränderliche Basistags und
aktualisierte Debian-Paketindizes sind keine Behauptung reproduzierbarer
Betriebssystembauten.

Ersetze die Beispielpfade durch deinen tatsächlichen Bau, das signierte Bundle,
die unabhängig gewählte öffentliche Vertrauensdatei und ein **neues**
Berichtsverzeichnis:

```bash
python3 scripts/acceptance-docker.py \
  --baseline /srv/offlinewerk/packages-0.2.0 \
  --bundle /srv/offlinewerk/update-0.2.1 \
  --trust /srv/offlinewerk/publisher-public.json \
  --output /srv/offlinewerk/acceptance-0.2.0-to-0.2.1
```

Der Lebenszykluscontainer läuft mit `--network=none`. Er erhält nur lesbare
Artefakt-/Vertrauenseingaben und ein neues beschreibbares Berichtsverzeichnis;
er erhält kein Hostgerät, keinen Docker-Socket und keine vorhandene persönliche
Bibliothek. Sein temporäres `/data` hat eine Größenobergrenze von 8 GiB; tatsächlich
werden nur kleine synthetische Datensätze geschrieben. Sein Arbeitsspeicherlimit
beträgt 3 GiB. Ein entfernter Docker-Daemon wird abgelehnt, weil lokale Bindpfade
dort einen anderen Rechner bezeichnen würden.

Der Prüfer führt diese Schritte aus:

1. Die Bytes der Ausgangspakete gegen den Baubeleg prüfen; alle mit echtem
   APT, Abhängigkeitsprüfung und `--no-download` installieren.
2. Tatsächliche installierte Manifeste/dpkg-Versionen prüfen und synthetische
   Datensätze in jeder App-Datenbank sowie eine persönliche Prüfdatei anlegen.
3. Das installierte Backend starten und seine tatsächliche HTTP-Version prüfen.
4. Das signierte Bundle mit der installierten Updateengine des Ausgangsstands
   und dem tatsächlich installierten Root-Helfer anwenden. APT-Simulation,
   Signaturprüfung, Paketinstallation und Versionsnachweise laufen regulär.
5. Einen neuen Backendprozess starten und die neue Kernversion prüfen.
   Datensätze und unveränderte persönliche Datenbank-/Dateibytes bei gleichem
   Schema sowie aktivierte Inhaltspointer, Versionen und echte Nutzdatenhashes
   prüfen.
6. Alle installierten OfflineWerk-Pakete vollständig entfernen, dpkg prüfen und den Erhalt persönlicher
   Datenbank-/Dateibytes bestätigen.

Der Bericht benennt zwei Testgrenzen ausdrücklich: Physische ext4-/USB-
Mountmetadaten werden im Testprogramm injiziert, und der bereits als Root
laufende Container ruft den echten privilegierten Helfer direkt auf, statt
Desktop-polkit zu prüfen. Das Backend ist ein Unterprozess, keine vollständig
gestartete grafische systemd-Sitzung. Diese Ersetzungen bestehen ausschließlich
im Abnahmeprogramm, nicht in der Produktivkonfiguration. Der Bytevergleich bei
gleichem Schema erkennt absichtlich Datenänderungen; eine künftig freigegebene
schemaändernde Migration benötigt einen eigenen semantischen Erhaltungsfall.

Die Ausgabe enthält `runner.json`, `container.log` und nach Containerausführung
`lifecycle.json`. Ein Lauf ohne Docker erfasst `unavailable`. Bei einem Bundle
ohne Inhalt wird der Inhaltsfall als `not-run` erfasst und das Gesamtergebnis
unvollständig/fehlgeschlagen zurückgegeben. Ein modellierter Orchestrierungs-
Unittest ist keine Containerausführung. Der Controller liefert `0` ausschließlich
für einen tatsächlich erfolgreichen vollständigen Containerlauf, sonst `2`.
Auf dem aufrufenden Host wird kein Paket installiert.

## Aktuelle Nachweise und verbleibende Arbeit

Die Implementierung wurde mit echten temporären SQLite-Dateien und einem echten
lokalen HTTP-Server geprüft, zusätzlich mit isolierten Tests der Befehlserzeugung,
nur lesbarer Mounts, fehlendem Docker, Ablehnung entfernter Kontexte und
Ausgabeschutz. Die Entwicklungsumgebung hat keinen Docker-Daemon und keine
befüllte Debian-Paketdatenbank für diesen Lebenszyklus; der vollständige
Containerlauf wurde hier daher **nicht** ausgeführt. Er darf erst als erfolgreicher
Updatefall eines installierten Systems bezeichnet werden, wenn ein aufbewahrtes
`lifecycle.json` diesen tatsächlichen Lauf erfasst.

Dieser Prüfer deckt einen Ausgangsstand mit getrennten Paketen ab. Der Übergang
vom älteren monolithischen `0.1.x`-Paket benötigt einen gesonderten tatsächlichen
Migrationslauf. Vollständiger Imagebau/Installation, grafisches polkit-/systemd-
Verhalten, tatsächliche HDD-Ausfälle/Wiederherstellung, X270-/Pi-Boot-/GPU-Abnahme
und unabhängige Medizin-/Quellenprüfung bleiben ebenfalls außerhalb dieser
Prüfungen. Verwende die Ergebnisdateien als Belege im
[Release-Nachweisablauf](RELEASE_EVIDENCE.de.md); der Berichtersteller kann diese
unabhängigen Abnahmen nicht freigeben.
