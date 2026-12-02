# Die OfflineWerk-OS-Identität pflegen

[English](BRANDING.md) | Deutsch

OfflineWerk OS verwendet das vorhandene dunkelgrüne Buchsymbol und einen ruhigen
Hintergrund mit Konturlinien. Diese Anleitung beschreibt den implementierten
Weg für Grafiken und Abbildkonfiguration. Sie bestätigt keinen Abbildstart,
installierten Desktop oder bestimmte Hardware. Installations- und
Veröffentlichungsprüfungen stehen weiterhin in der [Bauanleitung](BUILD.de.md).

## Grafiken und Rechte

Die bearbeitbaren Quellen liegen im [Gestaltungsverzeichnis](../../packaging/branding).

| Quelle | Verwendung |
|---|---|
| `offlinewerk-wallpaper.svg` | Desktop- und Anmeldehintergrund mit 1920 × 1080 und ruhigem linken Bereich für Symbole |
| `offlinewerk-wordmark.svg` | Transparenter Produktschriftzug |
| `offlinewerk-mark.svg` | Zugänglich beschriftete Variante des vorhandenen Anwendungssymbols mit Buch |
| `manifest.json` | Grafikrevision, Palette, genaue Bytegrößen und SHA-256-Werte |
| `LICENSE` | MIT-Bedingungen und erhaltene ursprüngliche Urheberangabe des Buchsymbols |

Die Palette verwendet Dunkelgrün `#173d35`, tiefes Grün `#102724`, Mint `#8ac9af`
und Papiergrün `#d5eddf`. Die SVGs enthalten lokale Vektorgeometrie und Text,
keine externen Bilder, Skripte, Schriften oder Stylesheets. Text verwendet
installiertes DejaVu Sans oder eine lokale serifenlose Ersatzschrift; die
Schriftdatei selbst gehört nicht zu diesen Grafiken. Die Darstellung kann daher
je nach installierter Schriftversion geringfügig abweichen.

Das Buchsymbol stammt vom vorhandenen
[Anwendungssymbol](../../packaging/icons/offlinewerk.svg). Der ursprüngliche
Hinweis bleibt neben dem neuen Grafikhinweis erhalten. Ursprüngliche Produktnamen,
Debian- und Raspberry-Pi-Identität sowie Drittanbieterlizenzen bleiben bestehen.
Diese Grafiken verleihen kein Recht, fremde Logos oder Urheberangaben zu ersetzen.

Nach einer beabsichtigten Grafikänderung wird diese geprüft; anschließend werden
nur die betroffenen Hashes und Größen im Manifest aktualisiert. Der Abbildhelfer
prüft das Manifest vor Konfigurationsschreibvorgängen. Geänderte Bytes mit alten
Hashes führen zum Fehler. Das Manifest belegt Build-Integrität, ist aber keine
Herausgebersignatur und kein unabhängiger Updatekanal.

## Paketinstallation und Aktivierung im Abbild

Das Debian-Paket installiert die Grafiken unter
`/usr/share/offlinewerk/branding/`, den Hintergrund unter
`/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg` und den Helfer
unter `/usr/share/offlinewerk/scripts/apply-image-branding.py`. Diese Dateien
gehören dem Paket. Eine gewöhnliche Paketinstallation oder -aktualisierung ruft
den Helfer nicht auf, ändert weder den angezeigten Betriebssystemnamen des Hosts
noch die Hintergrundauswahl.

Nur der Abbildbau aktiviert die Vorgaben. Der Helfer registriert und wählt die
Alternative `desktop-background` unter
`/usr/share/images/desktop-base/desktop-background`. Die
[desktop-base-Dokumentation](https://sources.debian.org/src/desktop-base/13.0.4/debian/README.Debian/)
beschreibt diese Vorgabe für Xfce und MATE. Der Helfer zählt keine Bildschirme auf
und verändert keine Xfconf-Dateien eines Benutzers. Ein ausdrücklich persönlich
gewählter Desktophintergrund hat deshalb weiterhin Vorrang vor der Systemvorgabe.

Außerdem schreibt der Helfer eine abbildbezogene LightDM-GTK-Greeter-Ergänzung
unter `/etc/lightdm/lightdm-gtk-greeter.conf.d/90-offlinewerk.conf` mit
Standardhintergrund und Standardbenutzerbild. Benutzerhintergründe bleiben
aktiviert; fremde Administratorkonfiguration wird nicht ersetzt. Eine vorhandene
unverwaltete Datei an genau diesem Pfad ist ein Fehler. Spätere Benutzer- oder
Administratorvorgaben behalten ihre normale Priorität. Siehe
[unterstützte Greeter-Konfiguration](https://github.com/Xubuntu/lightdm-gtk-greeter/blob/master/data/lightdm-gtk-greeter.conf).

Beim Entfernen oder vollständigen Löschen des Pakets entfernt dessen
[Entfernungsskript](../../packaging/debian/postrm) ausschließlich die
OfflineWerk-Hintergrundalternative und die bytegleich erzeugte Greeter-Ergänzung.
Bearbeitete oder symbolisch verknüpfte Greeter-Konfigurationen bleiben erhalten.
Gewöhnliche Updates erhalten das gewählte Erscheinungsbild. Eine andere
Hintergrundauswahl ist vom Löschen persönlicher Dateien unabhängig.

## Die Identität des Basisbetriebssystems erhalten

Der [Abbildhelfer](../../scripts/apply-image-branding.py) akzeptiert die aktuellen
Debian-Familienrezepte für 13/trixie: `pc-amd64` verwendet Debian;
`raspberrypi-arm64` akzeptiert die Debian- oder Raspbian-Kennung der konfigurierten
Pi-Basis. Eine andere Suite oder fremde Grundlage führt zum Fehler, statt
irreführende Produktkennzeichnungen zu erhalten.

`ID`, ein vorhandenes `ID_LIKE` und jede `VERSION*`-Zuweisung bleiben unverändert.
Die ursprüngliche `/usr/lib/os-release` wird nicht überschrieben. Der Helfer
sichert die ursprünglichen Bytes aus `/etc/os-release` unter
`/usr/share/offlinewerk/build/base-os-release` und erstellt eine Anzeigeüberlagerung
in `/etc/os-release`. Er setzt `NAME`, `PRETTY_NAME`, `VARIANT`, `VARIANT_ID`,
`IMAGE_ID`, `IMAGE_VERSION` und `LOGO`. Der angezeigte Name enthält OfflineWerk OS,
dessen Entwicklungsversion und den ursprünglichen Basisnamen. `VERSION_ID`
bezeichnet weiterhin die Basisversion; `IMAGE_VERSION` bezeichnet das
OfflineWerk-Abbild.

Dies folgt der Trennung zwischen Anzeigefeldern und maschinenlesbaren Basisfeldern
in der [os-release-Spezifikation](https://www.freedesktop.org/software/systemd/man/latest/os-release.html).
Erneutes Anwenden auf dasselbe Abbild erhält den ursprünglichen Basisdatensatz.
Eine geänderte Basisidentität wird abgelehnt, statt einen veralteten Datensatz
stillschweigend zu akzeptieren.

## Aufruf während des Abbildbaus

Der PC-live-build-Hook ruft Folgendes auf:

```bash
python3 /usr/share/offlinewerk/scripts/apply-image-branding.py \
  --target pc-amd64 \
  --version "$(dpkg-query -W -f='${Version}' offlinewerk)" \
  --image-context live-build --apply
```

Die Pi-Anpassung ruft Folgendes auf:

```bash
python3 /usr/share/offlinewerk/scripts/apply-image-branding.py \
  --target raspberrypi-arm64 \
  --version "$(dpkg-query -W -f='${Version}' offlinewerk)" \
  --image-context systemd-nspawn --apply
```

Diese Befehle gehören in die Bauumgebung; sie sind keine Anleitung zum Ändern
eines gewöhnlichen installierten Computers. Beim Stammpfad `/` verlangt der
PC-Weg eine nachweisbare chroot-Grenze gegenüber `/proc/1/root`. Der Pi-Weg
verlangt sowohl die nspawn-Umgebung als auch die Kennzeichnung
`/run/systemd/container`. Fehlt der Nachweis, wird abgebrochen. Die Bauumgebungen
behalten zusätzlich ihre vorhandene Abbild-/Quellenprüfung. Eine Kennzeichnung
oder dieser Helfer allein belegt keinen Build aus vertrauenswürdigen Quellen.

Ein ausdrückliches `--root /absolute/staged-image` erlaubt einen vorbereiteten
Abbildbaum oder eine Wegwerf-Testumgebung. Darin müssen gültige Basismetadaten
und die installierten Grafiken liegen. Über symbolische Verknüpfungen nach außen
führende Pfade sowie Abbildstämme mit derselben Geräte- und Inode-Kennung wie das
laufende Wurzelverzeichnis werden abgelehnt. Der Helfer verwendet
`update-alternatives --root` und ein Protokoll innerhalb des Abbilds. Ohne
`--apply` wird nach Eingabeprüfung ein ausschließlich lesender JSON-Plan
ausgegeben; es wird nichts geschrieben.

Der normale Abbildbau stellt die Paketzugehörigkeit sicher und ruft diesen Helfer
auf. Dieser partitioniert keine Festplatte, verändert keine Kernelargumente des
Bootloaders und migriert keine Benutzerdaten. Die Bootmenüintegration gehört zum
jeweiligen Abbildrezept, nicht zu einer Aktion bei der Anwendungsanmeldung. Das
PC-Rezept setzt ausschließlich `GRUB_DISTRIBUTOR="OfflineWerk OS"` in
`/etc/default/grub.d/90-offlinewerk.cfg` für die GRUB-Bezeichnung des installierten
Systems. Die Bootmenütexte und das Erscheinungsbild der Live-ISO bleiben bis zu
einem tatsächlichen Abbildbau mit Startprüfung bei den ursprünglichen Vorgaben.

## Konfigurationsnachweis und Fehlerverhalten

Eine erfolgreiche Anwendung schreibt
`/usr/share/offlinewerk/build/branding.json`. Darin stehen Produkt, Ziel,
OfflineWerk-Version, erhaltenes `base_os_release`, Prüfsumme der ursprünglichen
Basis, Grafikmanifest-Prüfsumme, Prüfsummen jeder Grafik und gewählter
Hintergrundpfad. Der Umfang lautet `image-configuration-only`; damit wird keine
Hardwarequalifikation behauptet. Der Distributionsexporter übernimmt den
Nachweis als `metadata/branding.json`.

Eingaben werden vor Änderungen geprüft. Einzelne Konfigurationsdateien werden
atomar ersetzt. Der Gesamtvorgang ist keine Betriebssystemtransaktion:
Fehlgeschlagene Alternativenkonfiguration kann vorbereitete Grafikdateien im
Buildbaum hinterlassen; ein späterer Fehler kann frühere Konfigurationsschritte
bereits angewendet haben. Jeder solche Fehler bricht den Build ab. Das
unvollständige Abbild wird nicht veröffentlicht; ein früherer Nachweis gilt nicht
als Erfolg des fehlgeschlagenen Laufs. Die Ursache muss behoben und der geprüfte
Abbildschritt wiederholt werden. Es werden keine Benutzerdaten bereinigt.

## Prüfung und verbleibende Abnahme

Die gezielte Testsuite lautet:

```bash
python3 -m unittest discover -s tests -p test_branding.py -v
```

Der M0-Lauf bestand 15 Fälle: tatsächliches Alternativenwerkzeug in einem
isolierten Abbildstamm, Basisidentität, unveränderte persönliche Xfce-Konfiguration,
Wiederholbarkeit, ausschließlich lesende Planung, Kontextablehnung, Aliasnamen
des Abbildstamms, Grenzen symbolischer Links, fehlerhafte Grafiken und Teilfehler.
Hintergrund- und Schriftzugquellen wurden mit Inkscape gerendert und visuell
geprüft, einschließlich eines 4:3-Hintergrundausschnitts. Dies sind Quellcode-,
Testumgebungs- und Darstellungsprüfungen.

Ein tatsächlicher Abbildbau mit Start muss weiterhin die Xfce-Standardauswahl,
LightDM-Konfigurationspriorität, SVG-Dekodierung, installierte Schriften,
Bildbeschnitt, vorhandene Benutzerwahl, Erkennung der Bauumgebung und PC-/Pi-
Installation prüfen. Dieses Dokument behauptet keine Desktop- oder Hardwareabnahme.
Das [Debian-Live-Anpassungshandbuch](https://live-team.pages.debian.net/live-manual/html/live-manual/customizing-binary.en.html)
und das [Alternativenhandbuch](https://manpages.debian.org/trixie/dpkg/update-alternatives.1.en.html)
sind Wartungsreferenzen für die verwendeten Integrationspunkte.
