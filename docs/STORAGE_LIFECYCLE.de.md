# Dein OfflineWerk-Datenträger

[English](STORAGE_LIFECYCLE.md) | Deutsch

OfflineWerk speichert persönliche Dateien, Sammlungen, Anwendungsdatenbanken und
den Zugangsdaten-Tresor auf dem registrierten Datenträger. Betriebssystem und
Programme bleiben auf der Systemplatte. Ein getrennter Datenträger blockiert die
Datenarbeit; sie wird nicht in einen leeren Ordner auf der Systemplatte umgeleitet.

## Den passenden Einrichtungsweg wählen

| Deine Situation | Aktion | Vorhandene Dateien |
|---|---|---|
| Bereits eingehängte, beschreibbare ext4-USB-Platte | Vorhandenen Datenträger verwenden | Bleiben erhalten |
| Dateien auf einer älteren Platte oder in einem anderen Verzeichnis | Gewähltes Verzeichnis importieren | Quelle bleibt erhalten; eine geprüfte Kopie entsteht |
| Leere Platte oder Platte mit bereits gesicherten Inhalten | Gewählten Datenträger vorbereiten | Alle bisherigen Partitionen und Daten werden gelöscht |

Verwende für Sicherungen eine zweite unabhängige physische Platte. Zwei
Partitionen derselben Platte schützen nicht vor dem Ausfall dieser Platte.

## Einen vorhandenen Datenträger verwenden

1. Schließe die Platte an und entsperre sie zuerst, falls du bereits eine
   Datenträgerverschlüsselung verwendest.
2. Hänge das ext4-Dateisystem im Dateimanager des Desktops ein.
3. Wähle das passende eingehängte Volume in der Datenträgereinrichtung von
   OfflineWerk. Prüfe vor der Bestätigung die angezeigte Dateisystem-UUID und den
   Einhängeort.
4. Öffne eine Datei aus der Bibliothek und prüfe die verfügbare Kapazität.

Die bisherige Zuordnung über die Kommandozeile bleibt verfügbar:

```bash
offlinewerk attach /media/your-user/YourDrive YOUR-FILESYSTEM-UUID
```

Pfad und UUID sind Beispiele; verwende die Werte deines gewählten Datenträgers.
Dieser Befehl formatiert ihn nicht. Eine vorhandene OfflineWerk-Identität bleibt
erhalten. Dadurch lässt sich dieselbe Platte an einem zweiten kompatiblen Host
neu zuordnen. Gleichzeitige Schreibzugriffe zweier Hosts werden nicht unterstützt.

Enthält ein nicht registriertes Verzeichnis `offlinewerk` bereits Dateien,
übernimmt die Einrichtung es nicht stillschweigend. Sichere es und kläre seine
Verwendung bewusst, bevor du es erneut versuchst. Der ext4-Einhängepunkt muss für
deinen Desktopbenutzer beschreibbar sein.

## Vorhandene Dateien importieren

Wähle das Quellverzeichnis und einen neuen Importnamen. OfflineWerk erstellt eine
neue Sammlung unter `library/imports/<import-id>/`, prüft die kopierten Bytes und
erhält die Quelle. Leere Verzeichnisse bleiben erhalten. Quelle und verwaltete
Bibliothek dürfen sich nicht überlappen; symbolische Links und spezielle
Gerätedateien werden abgelehnt.

Der Import braucht Platz für die Kopie zusätzlich zur freien Speicherreserve der
Bibliothek. Er führt keine Zusammenführung mit einem bestehenden Import gleichen
Namens durch und löscht die Quelle nicht. Ändert sich eine Quelldatei während der
Kopie, schlägt der Vorgang sichtbar fehl. SQLite-Datenbanken werden über ihre
Sicherungsschnittstelle kopiert; zugehörige aktive Journaldateien werden nicht in
die kopierte Datenbank übernommen.

## Einen Datenträger vorbereiten

**Die Vorbereitung löscht sämtliche Daten auf der gewählten physischen Platte.**
Prüfe vor dem Fortfahren, ob du deine unabhängige Sicherung öffnen kannst.

1. Schließe Anwendungen, die die gewählte Platte verwenden, und hänge ihre
   Partitionen aus.
2. Öffne die Vorbereitungsvorschau. Lies Modell, Seriennummer/WWN, Kapazität und
   Partitionen. Die Vorschau liest nur Informationen und formatiert nichts.
3. Gib die genau angezeigte Bestätigung ein, etwa `ERASE 123456789abc`. Sie ist an
   dieses Gerät gebunden und läuft nach fünf Minuten ab.
4. Bestätige bei Bedarf die gesonderte Berechtigungsabfrage des Betriebssystems.
5. Lass die Platte angeschlossen, bis das neue Dateisystem und die
   Schreib-/Leseprüfung fertig sind. Ordne das anschließend eingehängte Volume zu
   und initialisiere die Anwendungsstruktur in OfflineWerk.

Die Vorbereitung erstellt GPT, eine ext4-Partition und die erste
OfflineWerk-Datenidentität. Sie überschreibt nicht sicher jeden alten Sektor und
aktiviert keine vollständige Datenträgerverschlüsselung. Der unten beschriebene
Tresor schützt Zugangsdaten gesondert.

Ein Abbruch vor der Ausführung führt keine destruktive Aktion aus. Nach Beginn
der Formatierung kann ein Abbruch sie nicht rückgängig machen. Ein fehlgeschlagener
Vorgang verbraucht seinen Plan; OfflineWerk wiederholt den Löschschritt nie
automatisch. Prüfe den verbliebenen Plattenzustand und erstelle eine neue Vorschau,
wenn du es erneut versuchen möchtest.

Systemplatten, aktive Auslagerung, eingehängte oder schreibgeschützte Volumes,
RAID-/LVM-Mitglieder, verschlüsselte Geräteverbünde und mehrdeutige
Geräteidentitäten werden abgelehnt. Identität und Anschlussgeneration werden vor
jedem destruktiven Schritt erneut geprüft. Liefert ein USB-Gehäuse keine
verlässliche Kennung, bleibt die Vorbereitung gesperrt. Wähle nicht einfach eine
andere Platte, um eine Ablehnung zu umgehen.

## Zugangsdaten im portablen Tresor speichern

Erstelle einen Tresor mit einer eigenen Passphrase von mindestens zwölf Zeichen.
Bewahre eine wiederauffindbare Kopie dieser Passphrase an einem sicheren Ort auf.
Es gibt kein Zurücksetzen, das eine vergessene Passphrase entschlüsseln könnte.

Der Tresor liegt unter `security/vault/credentials.json`. Er verwendet
authentifizierte AES-256-GCM-Verschlüsselung mit einem durch scrypt und Salt
abgeleiteten Schlüssel. Er bleibt auf der Platte und in ihren geprüften
Sicherungen portabel. Das Erstellen eines Tresors verschlüsselt keine Medien,
Dokumente oder vorhandene ältere `config/rclone.conf`; übertrage diese
Anbieterzugangsdaten über die passende Cloud-Einrichtung, bevor du dich auf die
Tresorspeicherung verlässt.

Beim Entsperren bleibt der Schlüssel im aktuellen Managerprozess, nicht in einer
Konfigurationsdatei oder einem Kommandozeilenargument. Eine ungenutzte Sitzung
sperrt sich nach 15 Minuten. Ein aktiver Vorgang mit einer Zugangsdaten-Datei darf
enden, bevor die Ruhefrist erneut beginnt. Bei Verlust der Datenträgeridentität
wird die Sitzung gesperrt. Bewusstes Sperren verhindert ebenfalls weitere Zugriffe.

Werkzeuge, die Tokens erneuern, erhalten eine private temporäre Datei auf dem
geprüften RAM-Dateisystem des Benutzers. Geänderte Zugangsdaten werden wieder in
den Tresor verschlüsselt; das temporäre Verzeichnis wird anschließend entfernt.
Fehlt ein privates RAM-Dateisystem, stoppt der Vorgang; er weicht nicht auf SSD oder
HDD aus. Beende aktive Vorgänge mit Zugangsdaten vor dem bewussten Sperren oder
Auswerfen.

Ein laufender Prozess hält entschlüsselte Werte zwangsläufig im Arbeitsspeicher.
Dies schützt ruhende Zugangsdaten, nicht vor Administratoren, die einen laufenden
Prozess untersuchen. Verwende die unterstützte Speicher-/Swap-Konfiguration der
Distribution; unverschlüsselte dauerhafte Auslagerung würde die Zusage unterlaufen,
dass entschlüsselte Zugangsdaten nur im RAM bleiben.

## Die Bibliothek sichern

1. Schließe eine zweite unabhängige, eingehängte ext4-USB-Platte an.
2. Wähle dort ein neues Sicherungsverzeichnis. Eine neue Sicherung überschreibt
   kein vorhandenes Sicherungsverzeichnis.
3. Stoppe andere schreibende Datenaufgaben und starte die Sicherung.
4. Warte die vollständige Datei- und Datenbankprüfung ab. Bewahre die entstandene
   `manifest.json` und das Verzeichnis `data/` zusammen auf.

Die Sicherung umfasst Bibliotheksdateien, Struktur und Identität,
Anwendungsdatenbanken sowie den verschlüsselten Tresor. Datenbankschnappschüsse
verwenden die SQLite-Sicherungsschnittstelle und Integritätsprüfungen. Normale
Dateien werden in begrenzten Blöcken kopiert und auf Veränderungen geprüft.
Hashes und Längen werden vor Freigabe der abgeschlossenen Sicherung geprüft.
Ein Ziel auf derselben Platte, ein Gerätewechsel, Platzmangel, ein Link oder eine
aktive Datenaufgabe verhindert den Abschluss.

Diese Implementierung akzeptiert eine unabhängige lokale ext4-USB-Platte als
Sicherungsziel. NAS-Sicherungsziele sind noch nicht qualifiziert. Sicherungen
bewahren den bestehenden Verschlüsselungszustand: Der verschlüsselte Tresor bleibt
verschlüsselt, normale persönliche Dateien werden durch die Sicherung nicht
verschlüsselt. Hashes erkennen Schäden relativ zum gespeicherten Manifest; das
Manifest ist kein signierter Echtheitsnachweis.

## Wiederherstellen, ohne neuere Arbeit zu verlieren

Eine normale Wiederherstellung erzeugt zuerst einen getrennt geprüften Stand
unter `recovery/restores/`. Deine aktiven Dateien und späteren Änderungen bleiben
erhalten. Prüfe oder exportiere die wiederhergestellten Dateien, bevor du über
einen Ersatz entscheidest.

So stellst du die ganze Bibliothek auf einer Ersatzplatte wieder her:

1. Registriere ein frisches leeres Zielvolume. Füge noch keine Anwendungsdaten
   hinzu.
2. Prüfe die Sicherung und stelle sie auf diesem Volume wieder her.
3. Prüfe die Quellidentität und das leere Ziel. Bestätige genau den für dieses Ziel
   angezeigten Text `REPLACE EMPTY <target-volume-id>`.
4. Aktiviere die Wiederherstellung und ordne das eingehängte Volume erneut zu.
   Seine wiederhergestellte Bibliotheksidentität stammt aus der Sicherung; seine
   Dateisystem-UUID gehört zur neuen Platte.
5. Öffne beispielhafte Dateien, prüfe den Anwendungsstand und entsperre den
   wiederhergestellten Tresor mit seiner ursprünglichen Passphrase.

Die Aktivierung lehnt ein Ziel mit persönlichen Daten ab. Sie tauscht den
geprüften Wiederherstellungsstand und die leere Bibliothek atomar unter Linux und
erhält das bisherige leere Verzeichnis zur Prüfung. Sie setzt keine Datenbank
automatisch über aktuelle Änderungen hinweg zurück. Ist ein atomarer
Verzeichnistausch nicht verfügbar, stoppt die Aktivierung.

## Den Datenträger sicher entfernen

Stoppe Aufgaben und schließe native Anwendungen und Browser, die Dateien auf der
Datenplatte verwenden. Wähle sicheres Entfernen. OfflineWerk belegt die
Datenoperationssperre, schreibt gepufferte Daten und fordert ein nicht erzwungenes
Aushängen bei UDisks an. Eine aktive Aufgabe, ein Leser oder eine andere offene
Datei kann das Dateisystem belegt halten; schließe sie und versuche es erneut.
Der Vorgang erzwingt niemals ein Aushängen. Trenne die Platte erst nach der Meldung,
dass sie erfolgreich ausgehängt wurde.

## Prüfstand und Grenzen

Die Implementierung ist eine Entwicklungsvorschau. Tests behandeln Bestätigung,
Abbruch, Ablauf, geänderte Geräteidentität, geschützte Geräte, parallele Vorgänge,
echte Tresorverschlüsselung, SQLite-Schnappschüsse, Importprüfung und atomare
Wiederherstellung mit erneuter Zuordnung anhand isolierter temporärer Dateien.
Formatierungsaufrufe werden durch Test-Doubles ersetzt; bei diesen Prüfungen
wurde keine echte Platte formatiert.

Echte UDisks-/polkit-Abfragen, unterstützte USB-Gehäuse, Stromunterbrechungen und
Hotplug-Verhalten müssen noch auf Ziel-PC und Pi abgenommen werden. In der
Entwicklungsumgebung fehlt `/sys/dev/block`; die nur lesende Geräteerkennung
verweigert dort sicher den Zugriff.

## Technische Quellen

- [UDisks-Blockformatierung und Berechtigungsoptionen](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Block.html)
- [UDisks-Partitionserstellung](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.PartitionTable.html)
- [UDisks-Einhängen und nicht erzwungenes Aushängen](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Filesystem.html)
- [Authentifizierte Verschlüsselung](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- [Schlüsselableitung](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/)
- [Python-SQLite-Sicherungsschnittstelle](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup)
