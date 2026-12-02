# Hardwareziele und Abnahmenachweise

[English](HARDWARE_ACCEPTANCE.md) | Deutsch

**Alle aufgeführten Konfigurationen sind Prüfkandidaten. Keine wird durch diese
Änderung als Hardware freigegeben.** Das maschinenlesbare Register steht in
[hardware-targets.json](../../profiles/hardware-targets.json). Jeder Eintrag hat
`qualification_status: unqualified`, `hardware_validated: false`,
`artifact_sha256: null` und eine leere Nachweisliste. Im Register gilt außerdem
`public_release_approved: false`.

Dies sind bewusst unterschiedliche Aussagen: Ein Baurezept existiert; ein Abbild
wurde gebaut; ein genaues Abbild startet; eine installierte Konfiguration arbeitet
offline; und eine öffentliche Veröffentlichung ist freigegeben. Profil,
Paket-Build, Mock, Prüffixture oder Quellcodetest belegen keine nachfolgende Aussage.
Das aktive Verhalten steht im [Implementierungsvertrag](../CONTRACT.de.md),
historische Prüfungen im [Prüfbericht](../VALIDATION.de.md).

## 1. Genaue Kandidatenmatrix

| Kandidatenkennung | Buildziel | Referenzkonfiguration | Qualifikation |
|---|---|---|---|
| `thinkpad-x270` | `pc-amd64`, `amd64` | Lenovo ThinkPad X270; vom Benutzer angegebene 8 GB RAM, 128-GB-SSD und externe 2-TB-HDD | Keine Zielgeräteinspektion oder akzeptierten Abbildnachweise |
| `raspberry-pi-4b` | `raspberrypi-arm64`, `arm64` | Raspberry Pi 4 Model B; aktuelles Rezept verlangt 4 GiB RAM und empfiehlt 8 GiB; microSD mindestens 32 GB, empfohlen 64 GB | Keine Zielgeräteinspektion oder akzeptierten Abbildnachweise |
| `raspberry-pi-5` | `raspberrypi-arm64`, `arm64` | Raspberry Pi 5; gleiche RAM-/Medienanforderungen des Rezepts | Keine Zielgeräteinspektion oder akzeptierten Abbildnachweise |

Die X270-Kapazitäten sind nominelle Projektangaben des Benutzers, kein gemessener
freier Speicher und keine allgemeine Mindestvorgabe für jeden PC. CPU, GPU,
Firmware, USB-Gehäuse und GNSS-Empfänger wurden nicht untersucht und bleiben
unbekannt. Aus dem Modellnamen wird keine tatsächliche Grafikkonfiguration abgeleitet.

Pi-Vorgaben stammen aus dem bestehenden
[Pi-Buildprofil](../../profiles/raspberrypi-arm64.json); sie sind Baueingaben,
keine gemessene Speichernutzung oder ein Beleg ausreichender Leistung jeder
aufgeführten Konfiguration. Tatsächliche Platinenrevision, RAM, Firmware,
Grafik, Netzteil, Kühlung, Startmedium und HDD-Gehäuse werden bei der Abnahme
erfasst. Unbekannte CPU-/GPU-Felder im Register bezeichnen den fehlenden
beobachteten Gerätedatensatz; sie behaupten nicht, dass öffentliche
Modellspezifikationen fehlen.

Das PC-Rezept zielt getrennt auf BIOS und UEFI. Secure Boot benötigt vor einer
Zusage eigene Nachweise. Das Pi-Rezept hat einen platinenspezifischen Startpfad;
es gibt kein allgemeines ARM-Abbild, freigegebenes 32-Bit-Ziel oder automatische
Unterstützung anderer Raspberry-Pi-Modelle, von Apple Silicon oder beliebiger
ARM-Platinen. Alternative Pi-Startmedien benötigen eigene Tests. Siehe
[Bauanleitung](BUILD.de.md) und [Pi-Integration](RASPBERRY_PI.de.md).

## 2. Nachweisdatensatz für eine genaue Konfiguration

Jeder Abnahmedatensatz muss Folgendes benennen:

- Genauen Dateinamen, SHA-256, Architektur, Buildziel, Quellrevision,
  Paketbestand und relevante Laufzeit-/Profilversionen des geprüften Abbilds.
- Tatsächliches Gerätemodell samt Revision, RAM, CPU/GPU, Firmware, Startmodus,
  Systemmedium, externen Datenträger samt Gehäuse, Anzeige/Eingabe und
  Netzwerkkonfiguration.
- Prüfdatum, verantwortlichen Prüfer, Abläufe, Ergebnisse, Protokolle und
  verbleibende Ausnahmen. Direkte Beobachtungen werden von Spezifikationen und
  eingespeisten Testwerten unterschieden.
- Jede erforderliche Bedingung und bedingte Funktion mit `not-run`, `pass`,
  `fail` oder begründetem `not-applicable`. Eine erforderliche Funktion darf nicht
  durch ungestützte oder unbegründete Ausnahmen als bestanden gelten.
- Den ausdrücklich geprüften Qualifikationsumfang: Abbild, Modell,
  Konfiguration, Startpfad und optionale Funktionen.

Ein Datensatz muss nachvollziehbar und offline nutzbar sein. Protokolle und
Screenshots werden erhalten, soweit sie Ergebnisse belegen; Zugangsdaten,
Kontonamen, persönliche Dateien und unnötige Seriennummern werden vor
Veröffentlichung entfernt. Falls nötig, bleiben private Detailnachweise separat.
Ein bloßer Wahrheitswert oder ein Desktop-Screenshot ersetzt den Datensatz nicht.

Änderungen an Abbild oder wesentlichen Treiber-, Bootloader-, Laufzeit-, Strom-
oder Speicherkomponenten verlangen Folgenprüfung und Wiederholung betroffener
Abnahmen. Die Freigabe eines Pi-Modells oder einer 8-GiB-Platine gibt weder das
andere Modell noch eine 4-GiB-Konfiguration frei. Ein anderer PC kann als neuer
Kandidat erfasst werden; das X270-Ergebnis darf nicht auf alle Laptops übertragen
werden.

## 3. Erforderliche Basisabnahmen

Stabile Prüfkennungen im JSON-Register verweisen auf die folgenden Abläufe.
Sie beschreiben noch auszuführende Abnahmearbeit, keine Testergebnisse.

| Bedingung | Ablauf und erforderliche Nachweise |
|---|---|
| `artifact-identity` | Tatsächliches startfähiges Abbild und Hash prüfen; Baueingaben, installierten Paketbestand und Laufzeiten aufbewahren. Formatfixture oder Quell-ZIP sind kein Installationsabbild. |
| `boot-and-install` | Jeden vorgesehenen Pfad starten und auf dem vorgesehenen Systemmedium installieren; ersten Neustart und erhaltene Trennung zur Daten-HDD prüfen. BIOS/UEFI getrennt erfassen; tatsächlichen Pi-Platinenstart verwenden. |
| `first-user-session` | Persönliches Konto ohne gemeinsames Standardpasswort erstellen; erste Anmeldung, OfflineWerk-Start, Menüs, Hintergrund, lokale Hilfe und erneuten Start prüfen. Spätere Anmeldung erhält Benutzerentscheidungen. |
| `graphics-and-input` | Anzeigemodi, Tastatur, Zeiger/Touch soweit zugesagt, Browser, native Programme, Lesbarkeit und Zugänglichkeit mit dem tatsächlichen Treiberstapel prüfen. |
| `network-and-clock` | Offline-Start, spätere Verbindungsänderungen und plausible Uhr prüfen; Internet von LAN-NAS unterscheiden. TLS-/Update-Prüfungen nicht umgehen, um Uhrfehler zu verdecken. |
| `external-volume-identity` | Richtigen kompatiblen Datenträger binden; falsche Identität und leeren internen Einhängepunkt ablehnen. Besitzrechte und lesbare Inhalte nach erneutem Anschluss prüfen. |
| `volume-failure-recovery` | Auf Wegwerf-Speichern fehlende, nur lesbare und volle Datenträger, Abziehen und unterbrochene Schreibvorgänge prüfen. Konsistente Wiederherstellung und korrekten Status belegen; keine Ersatzschreibvorgänge auf den Systemdatenträger. |
| `cold-offline-workflows` | Öffentliches Internet und getrennt davon jedes Netzwerk abschalten; kalt starten und tatsächlich installierte Karten, Wissen, Dateien und Medien ohne entfernte Ressourcen nutzen. Erreichbares NAS gesondert im reinen LAN-Szenario prüfen. |
| `data-placement` | Anwendungsprofile, persönliche Dateien, Caches, Downloads, Zugangsdaten, temporäre Daten, Logs und Swap verfolgen. Bewusste Ausnahmen dokumentieren, statt still zu behaupten, alle persönlichen Daten blieben auf der HDD. |
| `restore-on-second-host` | Konsistente unabhängige Sicherung auf einem weiteren physischen Datenträger wiederherstellen und an einem anderen unterstützten Host neu binden. Identitäten, Schemata, lesbare Dateien und gegebenenfalls Verschlüsselungswiederherstellung prüfen. |
| `power-and-suspend` | Beim Laptop Akkuanzeige, Verhalten bei geringer Ladung und Suspend/Wiederaufnahme prüfen. Beim Pi Versorgung/Kühlung und Neustart erfassen; fehlendes Suspend darf nicht zugesagt werden. Unterbrechungswiederherstellung nur auf Wegwerf-Medien prüfen. |

Die Speichertests autorisieren keine Formatierung vorhandener Benutzerdatenträger.
Der aktuelle Assistent bindet weiterhin einen bereits vorbereiteten Datenträger.
Jede spätere zerstörende Provisionierungsimplementierung braucht vor Benutzung
eigene Tests für bestätigte Geräte und Systemdatenträgerschutz.

## 4. Bedingte Funktionsabnahmen

**Secure Boot:** tatsächlichen Firmwaremodus und geprüften Start-/Installationspfad
erfassen. Konfiguration in einem Rezept belegt kein funktionierendes Secure Boot.
Ein ungeprüfter Pfad bleibt ohne Zusage, auch wenn gewöhnliches UEFI erfolgreich
startet.

**Karten und Positionierung:** die gesamte ausgewählte freigegebene Weltgeneration
herunterladen und jede Datei prüfen; Offline-Anzeige, Suche und sinnvolle Fuß-,
Rad- und Autorouten in repräsentativen Regionen ausführen. Konturen/Höhenfunktionen
getrennt prüfen. Live-Positionierung benötigt tatsächlichen GNSS-Fix, Bewegung
und geprüfte Treiber-/Anwendungsintegration ohne WLAN-Ortung. Linux-Sprach- und
Textführung getrennt erfassen. Ein vollständiges Anbieterarchiv belegt weder
vollständige Geografie noch aktuelle Zugangsbeschränkungen oder eine weltweit
vollständige amtliche Topokartenserie. Siehe
[Weltarchivabnahme](../RELEASE_GATES.de.md).

**Three.js und umfangreiche Medien:** vor Veröffentlichung dieser vorgeschlagenen
Funktionen tatsächliche Renderer-/Browser-/Treiberkombination, Ressourcenbedarf,
Laden und Interaktion messen. Kontextverlust, fehlendes WebGL, Tastaturzugang und
wesentlichen 2D-/Textersatz prüfen. Repräsentative große Videos, Springen,
Untertitel und nativen VLC-Start ohne vollständiges Laden der Medien in den RAM
prüfen. Diese Funktionen bleiben bis zu ihrer Implementierung und Prüfung
außerhalb des aktiven Plattformvertrags.

**Alternative Pi-Systemmedien und unbeaufsichtigter Betrieb:** genaue
Startfirmware, Medium, Einhängung, Konto und Zugangsdatenentsperrung prüfen.
Heutiges microSD-/Benutzersitzungsverhalten belegt weder USB-/NVMe-Start noch
Jobs vor Anmeldung. Öffentlich zugesagte Kombinationen brauchen eigene Datensätze.

**Verschlüsselung und Cloud-Anbieter:** ausdrücklich autorisierte Prüfdaten/Konten
verwenden; Entsperrung, Autorisierungsverlust, lesbare Exporte, verpasste Updates
und Wiederherstellung prüfen. Allein einen verschlüsselten Container oder eine
anbieterspezifische Backup-Datei zu kopieren belegt keinen Offline-Zugriff auf
deren Inhalt.

## 5. Berichte und Veröffentlichungsentscheidungen

Fehlende Nachweise bleiben fehlend. Unbekannte Werte werden nicht durch erwartete
Spezifikationen ersetzt, erfolgreiche Test-Doubles nicht als physische
Geräteergebnisse ausgegeben und Ziele nicht wegen strukturell gültiger Profile
freigegeben. Maschinenlesbarkeit hilft, den deklarierten Umfang auszugeben;
sie zertifiziert die Deklaration nicht.

Eine geänderte Zielqualifikation benötigt einen geprüften Nachweisdatensatz mit
Hash des getesteten Artefakts und allen geltenden Bedingungen. JSON-Deklaration
und beide Dokumentationssprachen werden gemeinsam aktualisiert. Der
Release-Builder darf `public_release_approved` nicht aus vorhandenen Profilen
oder Quellcode-/Paketprüfungen ableiten.

Hardwareabnahme ist eine Veröffentlichungsbedingung. Zugehörige Quellen, Lizenzen,
Anwendungs-/Inhaltskompatibilität und gegebenenfalls erforderliche
medizinische/redaktionelle Freigaben bleiben unabhängige Anforderungen.
Insbesondere hält die bestehende [Bauanleitung](BUILD.de.md) die offene
Quellenanforderung für mitgelieferte Flatpak-Anwendungen und Laufzeiten fest.
Weder dieses Register noch eine spätere bestandene Hardwareabnahme erfüllen
diese Anforderung.

Der [schrittweise umgesetzte Nachfolgevertrag](PLATFORM_CONTRACT.de.md) definiert vorgeschlagene
Anwendungs- und Datengrenzen. Dieses Dokument enthält gepflegte technische
Qualifikationskriterien, nicht den getrennten operativen Meilensteinzeitplan.
