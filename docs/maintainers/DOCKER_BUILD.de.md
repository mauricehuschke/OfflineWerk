# OfflineWerk mit Docker bauen

[English](DOCKER_BUILD.md) | Deutsch

Diese Anleitung richtet sich an Personen, die OfflineWerk-Abbilder bauen und
prüfen. Für die Installation eines bereits bereitgestellten Abbilds gilt die
[Anwenderanleitung](../INSTALL.de.md). Die Ergebnisse, Quellenanforderungen und
Freigabegrenzen beschreibt die [allgemeine Buildanleitung](BUILD.de.md).

Im Repository liegt eine Debian-13-Buildumgebung mit den benötigten Werkzeugen.
Der Starter baut daraus einen Container und ruft darin denselben
Distributionsbuilder wie bei einem nativen Debian-Build auf. Das Ergebnis ist
ein PC-ISO oder ein Pi-Abbild samt Downloadordner. Der Container selbst ist kein
OfflineWerk-Installationsmedium.

**Stand der Prüfung:** Die Docker-Integration ist ein Buildrezept. In der
Entwicklungsumgebung stand keine Docker-Engine zur Verfügung; ein vollständiger
Containerlauf und ein daraus erzeugtes Abbild wurden dort nicht geprüft.
Die Compose-Konfiguration wurde mit Compose v2.39.4 geprüft. Bash und
PowerShell 7.6.10 wurden unter Linux mit Plan-Aufrufen und Tests der
Docker-Kommandoübergabe ausgeführt. Windows PowerShell 5.1 und Docker Desktop
unter Windows wurden nicht ausgeführt. Details stehen im
[Prüfbericht](../VALIDATION.de.md). Ein erfolgreicher Werkzeugcheck ersetzt weder
einen Imagebuild noch einen Boot- und Installationstest auf dem zugesagten Gerät.

## Container, virtuelle Maschine und Rechte

Auf einem Linux-Buildrechner verwendet der Container den Kernel dieses Rechners.
Docker Desktop stellt unter Windows eine Linux-VM bereit, in der die
Linux-Container laufen. Dadurch kann Debian im Container verwendet werden, ohne
Debian zusätzlich auf dem Windows-Rechner zu installieren. Die Architektur des
Docker-Servers und dessen Kernelmöglichkeiten bleiben trotzdem maßgeblich.
Siehe [Docker: Plattformen und Architektur](https://docs.docker.com/build/building/multi-platform/)
und [Docker Desktop: WSL 2](https://docs.docker.com/desktop/features/wsl/).

Der Builder läuft als root mit `privileged: true`. Das ist für Mounts, chroot,
Loopgeräte und den Pi-Builder mit `systemd-nspawn` vorgesehen. Ein gewöhnlicher
Anwendungscontainer reicht dafür nicht aus. **Ein privilegierter Container ist
keine Sicherheitsgrenze gegenüber seinem Linux-Host.** Docker gewährt ihm weit
reichende Geräte- und Kernelrechte. Auf Docker Desktop betrifft das zunächst
die Docker-Linux-VM. Verwende deshalb einen eigenen Buildrechner beziehungsweise
eine dafür vorgesehene Docker-Umgebung und ausschließlich überprüften Quellcode.
Die [Docker-Dokumentation zu `--privileged`](https://docs.docker.com/reference/cli/docker/container/run/#privileged)
erläutert diese Rechte.

Die mitgelieferte Konfiguration bindet weder den Docker-Socket noch das
Wurzelverzeichnis des Hosts ein. Der Quellbaum wird nur lesbar eingebunden.
Diese Einschränkungen begrenzen die normalen Dateizugriffe des Rezepts; sie
heben die weit reichenden Rechte von `privileged` nicht auf. Es werden keine
physischen Datenträger als Installationsziel ausgewählt: Der Distributionsbuilder
erzeugt Imagedateien und akzeptiert dafür keine Zielgeräte wie `/dev/sda`.
Der durch `privileged` mögliche Gerätezugriff besteht trotzdem.

Rootless Docker wird nicht unterstützt. Es läuft in einem Benutzernamensraum
und stellt die hier benötigten Rechte nicht einfach durch `privileged` bereit.
Auch root innerhalb des Containers bedeutet nicht automatisch, dass der
Docker-Daemon rootful läuft. Dazu: [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/).
Eine durch Organisationsrichtlinien eingeschränkte Engine muss die benötigten
Operationen erlauben; solche Richtlinien werden vom Starter nicht umgangen.

## Geeignete Buildrechner

| Rechner und Docker-Server | Ziel | Einordnung |
| --- | --- | --- |
| Linux auf Intel/AMD, lokale rootful Linux-Engine, `amd64` | `pc-amd64` | Vorgesehener nativer PC-Buildpfad |
| Windows auf Intel/AMD, Docker Desktop mit WSL-2-Backend und Linux-Engine, `amd64` | `pc-amd64` | Vorgesehener Windows-Pfad; der Containercheck prüft die benötigten Kerneloperationen |
| Linux auf ARM64, lokale rootful Linux-Engine, `arm64` | `raspberrypi-arm64` | Vorgesehener nativer Pi-Buildpfad; Ergebnis für Pi 4 Model B und Pi 5 |

Der Starter prüft die **Serverarchitektur**. Ein amd64-Docker-Server baut hier
keine Pi-Abbilder, ein arm64-Server keine PC-Abbilder. QEMU und die automatische
Emulation von Docker Desktop werden für diese Builds nicht verwendet. Die
Plattformangabe wählt das passende Debian-Containerimage; sie ersetzt keine
native CPU. Das ist eine Grenze dieses Buildrezepts, nicht eine allgemeine
Einschränkung von Docker. Windows auf ARM, Apple Silicon und weitere
Docker-Desktop-Backends sind damit nicht als geprüfte Buildplattformen zugesagt.

Der Docker-Server muss lokal erreichbar sein. TCP- und SSH-Kontexte werden
abgewiesen, weil die Quell- und Ausgabeordner vom lokalen Rechner eingebunden
werden. Ein Bind-Mount bezieht sich auf den Rechner des Docker-Daemons; ein
entfernter Daemon kann den lokalen Checkout nicht auf diese Weise lesen.
Siehe [Docker: Bind-Mounts](https://docs.docker.com/engine/storage/bind-mounts/).

## Docker und Platz vorbereiten

Auf Linux werden eine laufende Docker Engine, das Compose-Plugin mit dem Befehl
`docker compose` und Bash benötigt. Der Benutzer muss die lokale Engine bereits
bedienen dürfen. Installiere Docker nach der
[offiziellen Anleitung für die jeweilige Distribution](https://docs.docker.com/engine/install/).
Die Starter verändern keine Docker-Zugriffsrechte auf dem Host.

Unter Windows:

1. [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   installieren und die Hardwarevirtualisierung sowie WSL 2 einrichten.
2. In Docker Desktop das **WSL-2-Backend** und **Linux-Container** verwenden.
   Die aktuelle Docker-Dokumentation setzt mindestens WSL 2.1.5 voraus und
   empfiehlt eine aktuelle WSL-Version.
3. Docker Desktop starten. Den Checkout in einem lokalen Ordner bereitstellen
   und die folgenden PowerShell-Befehle in dessen Hauptverzeichnis ausführen.
   Alternativ kann der Bash-Starter in einer integrierten WSL-2-Distribution
   verwendet werden.

Die Hostmaschine sollte mindestens **8 GB RAM** besitzen; für den umfangreichen
Build ist mehr RAM sinnvoll. Windows und die Docker-/WSL-VM teilen sich diesen
Speicher. Die WSL-2-Grenzen für RAM, CPU und Swap werden in der WSL-Konfiguration
gesetzt, nicht in den nur für andere Backends vorgesehenen Docker-Reglern.
Siehe [Docker Desktop: Ressourcen](https://docs.docker.com/desktop/settings-and-maintenance/settings/#resources)
und [WSL-2-Empfehlungen](https://docs.docker.com/desktop/features/wsl/best-practices/).

Für Arbeitsdaten und Ausgabe sind **mindestens 100 GiB freier Platz**, besser
**150–200 GiB**, einzuplanen. Der große Bedarf entsteht unter anderem durch
entpackte Betriebssysteme, Runtime-Dateien und korrespondierende Paketquellen.
Der Build prüft den verfügbaren Platz in seiner Umgebung. Liegen Arbeitsvolume
und Ausgabe auf getrennten Dateisystemen, müssen beide ausreichend frei sein;
derselbe freie Platz darf nicht zweimal als unabhängige Reserve eingeplant
werden.

Bei Docker Desktop müssen sowohl das zugrunde liegende Windows-Laufwerk als
auch der Speicherbereich der Docker-Linux-VM Platz haben. Freier Platz auf
einem anderen Windows-Laufwerk vergrößert das Docker-Volume nicht automatisch.
Frühere Arbeitsstände bleiben erhalten und verringern den verfügbaren Platz
für spätere Läufe.

## Wo welche Dateien liegen

| Pfad im Container | Ablage | Inhalt |
| --- | --- | --- |
| `/source` | Checkout auf dem Host, nur lesbar | Der für diesen Lauf bereitgestellte Quellbaum |
| `/work` | Benanntes Docker-Volume je Ziel | Arbeitskopien, entpackte Dateisysteme und Zwischenstände |
| `/output` | `dist/docker` im Checkout, beschreibbar | Laufprotokolle und fertige Downloadordner |

Die Arbeitsvolumes heißen `offlinewerk-build-pc-amd64-work` beziehungsweise
`offlinewerk-build-raspberrypi-arm64-work`. Jeder Aufruf erhält eine neue Run-ID
und eigene Verzeichnisse. Mehrere Aufrufe verwenden somit weder denselben
Arbeitsordner noch denselben Ausgabeordner.

Vor dem Build kopiert der Container die freigegebenen Projektdateien nach
`/work`. Dabei erhält Text mit einem Skriptinterpreter in der ersten Zeile die
nötigen Linux-Ausführungsrechte; Windows-Zeilenenden bekannter Textdateien
werden in der Kopie normalisiert. Der Host-Checkout bleibt unverändert.
Die Quelldokumentation erfasst diese Normalisierung und die Prüfsummen der
tatsächlich verwendeten Dateien.

Der eigentliche Linux-Dateisystemaufbau erfolgt im Docker-Volume. Ein
Windows-Bind-Mount eignet sich als Austauschordner für Quellen und fertige
Dateien, bildet aber nicht automatisch alle Linux-Dateisystemeigenschaften ab.
Deshalb sollte `/work` nicht durch einen Ordner auf `C:` oder `/mnt/c` ersetzt
werden. Docker verwaltet das benannte Volume außerhalb des flüchtigen
Containerdateisystems; es bleibt auch nach Entfernen des Containers erhalten.
Siehe [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/).

Wer den Bash-Starter in WSL verwendet, legt den Checkout vorzugsweise im
Linux-Dateisystem der WSL-Distribution ab. Docker empfiehlt das für bessere
Dateisystemleistung. Die PowerShell-Variante verwendet weiterhin den lokalen
Windows-Checkout; die aufwendigen Linux-Arbeitsschritte laufen auch dort im
benannten Volume.

## PC-ISO bauen

Alle Beispiele werden aus dem Hauptverzeichnis des Checkouts aufgerufen.
`plan` zeigt nur die vorgesehenen Parameter: Es ruft Docker nicht auf und
schreibt nichts. Es ist deshalb auch keine Prüfung der installierten Engine.

### Linux oder WSL mit Bash

```bash
bash scripts/build-docker.sh --target pc-amd64 --plan
bash scripts/build-docker.sh --target pc-amd64 --check
bash scripts/build-docker.sh --target pc-amd64 --action build
```

### Windows mit PowerShell

```powershell
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Plan
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Check
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Action build
```

Der Starter für `check` und `build` prüft die lokale Linux-Engine und ihre
Architektur und baut zunächst das Builderimage. `check` führt anschließend
kleine tatsächliche Prüfungen der Buildvoraussetzungen im Container aus.
Dabei wird eine eigene 128-MiB-Imagedatei mit Testpartitionen verwendet;
physische Datenträger werden nicht formatiert. Das Pi-Ziel prüft zusätzlich
einen kurzen `systemd-nspawn`-Aufruf.
`build` startet zusätzlich den vollständigen Distributionsbau. Ein erster
Aufruf braucht Internet für das Debian-Containerimage und die Buildpakete;
der Distributionsbau lädt weitere Pakete, Quellen und Runtimes herunter.

Die Standardwerte sind `pc-amd64`, Aktion `build` und das Containerbasisimage
`debian:trixie-slim`. Das Basisimage kann über `--debian-image` beziehungsweise
`-DebianImage` gesetzt werden. Für eine dokumentierte Buildserie kann darüber
ein geprüfter Debian-13-Image-Digest festgelegt werden. Ein solcher Digest
friert die später aus APT heruntergeladenen Pakete nicht mit ein; daraus folgt
keine vollständige Bit-Reproduzierbarkeit.

## Öffentliches Update-Vertrauen und korrespondierende Quellen mitgeben

Die Hoststarter können zwei ausdrücklich gewählte Inputs nur lesend einbinden.
Führe die [Signiereinrichtung des Herausgebers](PUBLISHING.de.md) einmal aus;
übergib deren öffentliche Richtlinie, niemals den privaten Schlüssel. Das
optionale Runtime-Quellverzeichnis muss den Nachweis und die genauen Archive aus
der [Quellenannahme](SOURCE_INTAKE.de.md) enthalten.

```bash
bash scripts/build-docker.sh --target pc-amd64 \
  --update-trust /srv/offlinewerk/publisher-public.json \
  --runtime-sources /srv/offlinewerk/runtime-sources
```

```powershell
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 `
  -UpdateTrust 'D:\OfflineWerk\publisher-public.json' `
  -RuntimeSources 'D:\OfflineWerk\runtime-sources'
```

Beide Optionen funktionieren auch mit dem Pi-Ziel auf dessen nativem
arm64-Builder. `--plan` beziehungsweise `-Plan` zeigt die vorgesehenen nur
lesenden Einbindungen, ohne die optionalen Inputs zu öffnen oder Docker zu
kontaktieren. Echte Läufe lehnen fehlende/nichtreguläre Inputs ab; der
Linux-Controller prüft das öffentliche Richtlinienschema vor der Imagearbeit.
Die kopierte Image-Richtlinie wird erneut geprüft und in den Downloadmetadaten
erfasst. Ohne Vertrauen entsteht ein ausdrücklich nicht eingerichtetes
Entwicklungsimage, kein funktionierender authentifizierter Updatebezug.

## Pi-Abbild bauen

Auf einem **nativen arm64-Linux-Docker-Server**:

```bash
bash scripts/build-docker.sh --target raspberrypi-arm64 --plan
bash scripts/build-docker.sh --target raspberrypi-arm64 --check
bash scripts/build-docker.sh --target raspberrypi-arm64 --action build
```

Das Ziel erstellt ein Raspberry-Pi-OS-13-basiertes Abbild für Raspberry Pi 4
Model B und Raspberry Pi 5. Der Container benötigt zusätzlich funktionierende
Loopgeräte, Partitionserkennung und die für `systemd-nspawn` erforderlichen
Kerneloperationen. Dazu gehören ein verfügbarer Loop-Treiber und ein innerhalb
des privaten Container-Namensraums beschreibbares cgroup-v2-Dateisystem. Der
gezielte Containercheck prüft diese Voraussetzungen. Ein Host-D-Bus, ein
äußeres systemd als PID 1 oder ein zusätzlicher Bind-Mount von Host-`/dev` und
Host-cgroups sind für den vorgesehenen Aufruf nicht erforderlich. Ein
beliebiger ARM-Container auf einem x86-Rechner reicht nicht aus. Die
modellbezogenen Grenzen und der Erststart sind in
[Raspberry-Pi-Build](RASPBERRY_PI.de.md) beschrieben.

## Protokolle und Ergebnis

Der Starter zeigt die Run-ID und den Namen
`offlinewerk-build-<run_id>` des laufenden Containers an. Der Ausgabeordner ist:

```text
dist/docker/<run_id>/
  build.log
  run.json
  download/
```

`build.log` wird vom gestarteten Buildercontainer geschrieben. Scheitert bereits
das Bauen dieses Containers oder die vorherige Docker-Prüfung, ist die
Fehlermeldung im aufrufenden Terminal maßgeblich; ein Laufprotokoll muss dann
noch nicht existieren.

`run.json` enthält den Zieltyp, die Laufzeiten, die geprüften Ressourcen und
den tatsächlichen Abschlussstatus. `check-passed` bezeichnet einen erfolgreichen
Containercheck, `built` einen erfolgreich exportierten Distributionsbuild und
`failed` einen abgefangenen Fehler. Ein noch als `checking` oder `building`
markierter Lauf ist kein abgeschlossener Erfolg, etwa nach einem harten Abbruch.

Nach einem erfolgreichen vollständigen Lauf enthält `download/` das Abbild,
die Downloadseite, Prüfsummen, Anwenderanleitungen und die gesammelten Quellen.
Standard ist die englische `index.html`, ergänzt um `index.de.html`; die
Anleitungen liegen auf Englisch und Deutsch als HTML und Markdown vor, dazu
`SOURCES.md` und `SOURCES.de.md`.
Der Werkzeugcheck erzeugt noch kein Installationsabbild. Ein abgebrochener
Build kann unvollständige Dateien hinterlassen; ein vorhandener Ordner allein
ist keine Erfolgsmeldung. Maßgeblich sind der erfolgreiche Prozessabschluss,
die erzeugten Nachweise und die in der allgemeinen Buildanleitung beschriebenen
Release-Prüfungen.

Auf Linux übergibt der Starter die UID und GID des aufrufenden Benutzers, damit
die exportierten Ergebnisse diesem Benutzer gehören können. PowerShell unter
Windows übergibt keine Linux-UID/GID; dort gelten die Rechte des freigegebenen
Windows-Ausgabeordners. Das benannte Arbeitsvolume bleibt eine vom Builder
verwaltete Linux-Ablage.

Der Starter veröffentlicht nichts automatisch. Insbesondere macht ein Docker-
Build aus einer Entwicklungsausgabe keine freigegebene Distribution. Der
bekannte offene Nachweis der korrespondierenden Flatpak-Quellen und die
Hardwareabnahme gelten unverändert; siehe [Quellen und Veröffentlichung](BUILD.de.md#quellen-und-veröffentlichung).

## Unterbrechen und aufräumen

Bei einem laufenden Build kann in einem zweiten Terminal gezielt dessen
angezeigter Container gestoppt werden:

```text
docker stop offlinewerk-build-<run_id>
```

`<run_id>` ist durch die tatsächlich angezeigte Run-ID zu ersetzen. Warte auf
das Ende des Containers, bevor du zugehörige Arbeitsdaten entfernst. Ein neuer
Aufruf beginnt einen neuen Lauf; eine automatische Fortsetzung eines
abgebrochenen Distributionsbuilds ist nicht zugesagt.

Die Starter löschen weder frühere Ausgaben noch das benannte Arbeitsvolume.
Ein nicht mehr benötigter Ausgabeordner kann auf dem Host nach Sichtung seiner
Protokolle entfernt werden. Zum vollständigen Verwerfen aller Arbeitsstände
eines Ziels kann dessen benanntes Volume entfernt werden, **wenn kein Build
dieses Ziels mehr läuft und die benötigten Ergebnisse bereits gesichert sind**:

```text
docker volume rm offlinewerk-build-pc-amd64-work
```

Für Pi entsprechend `offlinewerk-build-raspberrypi-arm64-work` einsetzen.
Das entfernt sämtliche Zwischenstände dieses Ziels, nicht nur den letzten
Lauf. Der nächste Start erzeugt ein neues Arbeitsvolume. Der Hostordner
`dist/docker` wird durch das Entfernen dieses Volumes nicht gelöscht.

## Wenn der Containercheck scheitert

| Meldung oder Beobachtung | Nächster sinnvoller Schritt |
| --- | --- |
| Docker fehlt oder die Engine antwortet nicht | Docker installieren beziehungsweise starten und den ausgewählten lokalen Kontext prüfen |
| Windows-Engine statt Linux-Engine | Docker Desktop auf Linux-Container mit WSL-2-Backend umstellen |
| Falsche Architektur | Einen nativen Buildserver für das gewünschte Ziel verwenden; eine Plattformangabe oder QEMU ist hier kein Ersatz |
| Rootless Engine oder Mount-/Loop-/Namespace-Operation verweigert | Eine dafür vorgesehene rootful Buildumgebung verwenden; bei verwalteten Rechnern die erforderlichen Rechte mit dem Betreiber klären |
| Zu wenig Platz trotz freiem Windows-Laufwerk | Docker-/WSL-Speicherbereich und Host-Ausgabelaufwerk getrennt prüfen; nicht mehr benötigte eigene Arbeitsstände gezielt entfernen |
| Build bricht nach erfolgreichem Check ab | `build.log` des konkreten Laufs lesen; Netzwerk-, Paketquellen- oder Runtimefehler sind durch den Werkzeugcheck nicht ausgeschlossen |

Die relevanten Repo-Dateien sind `docker-compose.build.yml`,
`docker/builder/Dockerfile`, die Container-Startdateien in `docker/builder/`
und die beiden Hoststarter in `scripts/`. Änderungen daran gehören in denselben
Review wie Änderungen am nativen Distributionsbuilder.
