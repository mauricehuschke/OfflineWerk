# PrepBerlin: Installation und erster Start

## Zwei Installationswege

**Schon vorhandenes Debian 13 mit Xfce:** Das gebaute Anwendungspaket installieren.
Mit Internet beziehungsweise einem vollständigen lokalen APT-Spiegel:

```bash
sudo apt-get install ./dist/offlinewerk_0.1.0_all.deb
```

**Eigene Distribution:** Das nach `BUILD.md` gebaute und geprüfte Hybrid-ISO auf
einen Installationsstick schreiben. Im Debian-Live-Installer die **interne SSD**
als Systemziel wählen. OfflineWerk automatisiert diese destruktive Auswahl nicht.
Für die Installation die Daten-HDD abstecken; erst nach abgeschlossenem Neustart
anschließen. Das ISO wurde in dieser Entwicklungsvorschau noch nicht als auf dem
X270 abgenommen freigegeben.

Das lokale Verwaltungsprogramm benötigt keinen Docker-Daemon und keine
Python-Pakete aus PyPI. Die in der Distribution installierten Werkzeuge stammen
aus Debian 13. Die native CoMaps-App mit festgelegten Flatpak-Laufzeiten wird
gesondert aus dem signierten offiziellen Flathub installiert; siehe `COMAPS.md`.
Ein Anwendungspaket auf einem bestehenden Debian installiert nicht
automatisch die APT-Richtlinien des gesamten Live-Profils.

## Datenplatte vorbereiten

Vorgesehen ist eine dedizierte, bereits eingehängte **ext4-Partition** auf der
externen HDD. LUKS2 mit ext4 ist möglich, wenn sie vorher entsperrt wurde.
OfflineWerk formatiert, partitioniert und entschlüsselt keine Datenträger.

1. In »Laufwerke« Modell, Seriennummer und Größe der externen HDD prüfen.
2. Vor vorhandenen Änderungen Daten sichern. Ein vorhandener geeigneter
   ext4-Datenträger kann ohne Neuformatierung genutzt werden.
3. Falls eine neue Partition benötigt wird, diese dort bewusst anlegen. Das ist
   eine eigenständige, sichtbare Benutzerentscheidung, kein Hintergrundschritt.
4. Einen dauerhaften Einhängepunkt und UUID verwenden. Für einen stationär
   angeschlossenen Aufbau ist beispielsweise `/srv/offline` geeignet.
5. Den angemeldeten Benutzer zum Eigentümer des gewählten leeren Datenbereichs
   machen. Die Einrichtungsoberfläche prüft Schreibbarkeit und akzeptiert keine
   interne Systempartition als Ersatz.

Ein Eintrag in `/etc/fstab` darf den Rechner bei fehlender HDD nicht unbenutzbar
machen. Die User-Dienste prüfen zusätzlich die registrierte UUID und die
OfflineWerk-Volume-Identität; ein leerer Verzeichnisname ist keine Datenplatte.
Bei LUKS müssen Entsperrung und optionales Mounting gemeinsam mit der
Datenträgerkonfiguration eingerichtet werden. Der Schlüssel darf nicht nur auf
der internen SSD liegen. Eine aktuelle Header-Sicherung separat verwahren.

Eine ext4-Platte ist für Linux-Gerätewechsel vorgesehen. Sie wird damit nicht
automatisch unter Windows ohne zusätzliche Software lesbar.

## Assistent öffnen

Nach grafischer Anmeldung startet »PrepBerlin« die unprivilegierten User-Dienste
und öffnet die lokale Oberfläche. Alternativ:

```bash
offlinewerk-session
```

Der Manager lauscht ausschließlich auf `127.0.0.1:8090`. `offlinewerk open`
übergibt einen lokalen Sitzungstoken an den Browser. Ein fremdes Gerät kann nicht
auf die Administration zugreifen. Ein Netzwerk- oder Familien-Hotspot ist in
dieser Version keine automatisch aktivierte Funktion.

Im Assistenten die vorhandene externe Partition auswählen und registrieren.
Danach Quellen auswählen, deren Umfang prüfen und den ersten Download starten.
Eine Quelle ist erst nach vollständiger Prüfung als vorhanden markiert. Große
Wissensbestände sind nicht Bestandteil des kleinen Anwendungspakets.

## Dienste und Zeitpläne

```bash
systemctl --user status offlinewerk-manager.service
systemctl --user list-timers 'offlinewerk-*'
systemctl --user start offlinewerk-content.service
systemctl --user start offlinewerk-cloud.service
```

Voreinstellung: Wissens-/Kartenprüfung sonntags 18 Uhr mit bis zu 30 Minuten
Streuung; Cloud-Kopie täglich mit bis zu 20 Minuten Streuung. Die
Weltkartenprüfung erfolgt bei bereits eingerichteter Sammlung am Monatsersten
um 20 Uhr mit bis zu einer Stunde Streuung. Die tatsächliche
Systemzeitzone gilt; im Live-Profil wird Europe/Berlin verwendet. Die Timer
speichern verpasste Kalenderevents und holen sie nach dem nächsten Start des
Benutzermanagers nach.

**Grenze:** Ein ausgeschalteter oder nicht angemeldeter Laptop aktualisiert
nichts. Es wird kein User-Lingering eingerichtet. Fehlt die HDD oder ist sie
gesperrt, überspringt `ExecCondition=offlinewerk storage-ready` den Inhalts- oder
Cloud- oder Weltkartenlauf. Nach
Einbinden kann der Benutzer manuell starten; automatisch läuft der nächste
Kalendertermin. Ein bereits übersprungener Termin wird nicht allein durch das
spätere Einstecken sofort erneut gestartet.

Einrichtungs- und Datenjobs verwenden dieselbe Datenträgersperre. Während einer
großen laufenden Aufgabe wird eine zweite Aufgabe abgelehnt; der laufende Job
wird nicht unterbrochen. Vor dem Abziehen Dienste und datenverwendende Programme
beenden und die Platte sauber auswerfen.

Zeitpläne ändern:

```bash
systemctl --user edit offlinewerk-content.timer
```

Beispiel für einen täglichen Termin:

```ini
[Timer]
OnCalendar=
OnCalendar=*-*-* 19:00:00
```

Danach `systemctl --user daemon-reload` und
`systemctl --user restart offlinewerk-content.timer` ausführen.

## Kiwix und Karten

Kiwix wird lokal über `offlinewerk kiwix` beziehungsweise die entsprechende
User-Unit gestartet. Der Reader ist unter `127.0.0.1:8091` vorgesehen. Er stellt
nur die ausdrücklich veröffentlichten Wissensarchive bereit, keine Cloud-
Konfiguration oder persönlichen Verzeichnisse. Der Kiwix-Supervisor bleibt bei
fehlender HDD aktiv, wartet auf die registrierte Platte und startet den Reader
nach Einbindung beziehungsweise Änderung der aktiven Archive neu.

Für weltweite Vektorkarten mit Suche und Routenplanung steht die native
CoMaps-Integration bereit. Zuerst den festgelegten App-/Runtimeplan nach
`COMAPS.md` bewusst installieren, danach die globale Kartensammlung im Manager
vorbereiten. »PrepBerlin Navigation« startet die geprüfte Fassung. Linux-
Sprachnavigation und ein bereits vorhandener GPS-Empfänger werden nicht behauptet.

QMapShack, Routino und GDAL sind Bestandteil der ISO-Paketliste. Die Installation
dieser Werkzeuge erzeugt **keine Weltkarte und keine Routingdatenbank**. Ein
benutzbares Kartenpaket muss im vorgesehenen Format heruntergeladen/importiert
und im Kartenprogramm geöffnet werden. Für Routing zusätzlich die passenden
Routingdaten beschaffen/erzeugen und testen. Ein OSM-PBF allein ist noch kein
sichtbares Kartenpaket.

Die genaue Abdeckung (Region, Detailstufe, Aktualität) wird erst durch die
ausgewählten Kartenquellen bestimmt. Lizenzen und Quellenangaben bleiben beim
jeweiligen Datenbestand erhalten. Kein Massenabruf öffentlicher Online-Kachelserver.

## Cloud-Anbindung

Die Zugangsdaten werden zunächst mit dem Debian-rclone auf der Datenplatte
eingerichtet. Der Starter prüft dafür die registrierte Platte:

```bash
offlinewerk rclone-config
```

Danach im Assistenten ein Profil mit dem rclone-Remote, beispielsweise
`meinecloud:Unterlagen`, anlegen. OfflineWerk führt eine Kopie **von der Cloud
zur HDD** aus. Es lädt keine lokalen Änderungen hoch und bildet keinen
bidirektionalen Sync ab. Den externen Bereich `work/` für eigene Bearbeitungen
verwenden. Vorherige überschriebene Fassungen werden separat aufbewahrt.

Debian Stable kann eine ältere rclone-Version enthalten. Die tatsächliche
Anmeldung und der Exportumfang des gewünschten Providers müssen mit dieser
Version geprüft werden. Keine automatische Installation eines beliebigen
neuen Upstream-Binaries. Bei API-Inkompatibilität bleibt der bisherige
Datenbestand erhalten; die Providerintegration benötigt eine gezielte Freigabe.

## Daten und Laufzeiten

Das Paket installiert Programme intern unter `/usr`. Sein Hostverweis liegt
intern in `~/.config/offlinewerk/host.json`; Inhalt, Zustände und private
Verbindungskonfiguration liegen auf der registrierten HDD unter `offlinewerk/`.

Die bereitgestellten Starter verwenden die registrierte HDD für persönliche
Anwendungsdaten: `offlinewerk open` öffnet Firefox mit externem Profil, Download-
und Cachepfad. Vor der ersten Einrichtung wird ein temporäres Laufzeitprofil
verwendet. `offlinewerk app office`, `offlinewerk app maps` und
`offlinewerk app files` starten die vorgesehenen Arbeitsprogramme über die
Laufwerksprüfung.

Im Anwendungsmenü heißen sie »PrepBerlin Dokumente«, »PrepBerlin Karten« und
»PrepBerlin Dateien«. Die allgemeinen Debian-Menüeinträge bleiben verfügbar.
Der Starter für Dateien öffnet den externen Arbeitsordner; die Einstellungen
eines gegebenenfalls bereits laufenden Thunar-Prozesses müssen separat geprüft
werden. Ein gestartetes Programm, das an eine vorhandene Instanz übergibt,
unterliegt nicht automatisch der Lebensdauer des Starterprozesses.

**Umfang dieser Version:** Diese Regeln gelten für die vorgesehenen Starter.
Sie verschieben nicht automatisch sämtliche schon vorhandenen Profile anderer
Anwendungen. Direkt aus einem allgemeinen Debian-Menü gestartete Programme,
ein kompletter externer persönlicher Home-Bereich oder selbst eingerichtete
Entwicklungsumgebungen müssen separat geprüft werden. Die Aussage »alle
persönlichen Daten extern« ist erst nach dieser Pfadprüfung am Zielsystem erfüllt.

## Wiederaufbau und Abnahme

Die HDD darf nicht die einzige Kopie unersetzlicher Dateien sein. Ein
Sicherungsunterordner auf derselben HDD schützt nicht vor ihrem Defekt.

Für einen Ersatzrechner OfflineWerk und seine benötigten Debian-Pakete offline
bereithalten, die HDD entsperren/einhängen und erneut registrieren. Bestehende
Inhalte werden dabei nicht formatiert. Benutzerrechte, Programme und
Datenformatversionen müssen zur alten Einrichtung passen. Ein gespeicherter
Paketname allein ist ohne Internet kein Installationspaket.

Vor Nutzung als verlässlicher Vorsorge-Rechner:

1. Kaltstart ohne Internet und ohne Router.
2. Wissenssuche, Kartenanzeige und eigene Dateien öffnen.
3. Vorherige geprüfte Inhaltsversion aktivieren.
4. Ein repräsentatives Cloud-Dokument tatsächlich öffnen.
5. Fehlende/falsche HDD, wenig Speicher und abgebrochenen Download prüfen.
6. Wiederaufbau der Laufzeitumgebung auf einem zweiten Testsystem durchführen.

Die Entwicklungsvorschau ist dafür eine prüfbare Grundlage. Eine erfolgreiche
Abnahme des tatsächlichen Geräts und vollständiger Datenbestände ist kein
bereits erbrachter Bestandteil des Quellpakets.
