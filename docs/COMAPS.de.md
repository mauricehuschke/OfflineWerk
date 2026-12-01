# OfflineWerk: weltweite Karten und Routen

[English](COMAPS.md) | Deutsch

CoMaps ist in den vorgesehenen OfflineWerk-Abbildern bereits enthalten. Auf dem
PC liegen Anwendung und Laufzeiten auf dem internen Systemlaufwerk, auf dem
Raspberry Pi auf dem Systemmedium. Das vollständige Kartenarchiv, Einstellungen
und persönliche Lesezeichen liegen auf der angeschlossenen Datenplatte.

## Einrichten und starten

1. Die Datenplatte mit dem OfflineWerk-Assistenten einrichten oder wieder anbinden.
2. Im Bereich **Weltkarten** zunächst den Download planen. Die angezeigte
   Dateizahl und Gesamtgröße stammen aus dem geprüften CoMaps-Katalog.
3. Das vollständige Archiv laden. Eine unterbrochene Übertragung kann fortgesetzt
   werden. Erst wenn jede Datei geprüft ist, wird der neue Bestand aktiviert.
4. **OfflineWerk Navigation** im Anwendungsmenü öffnen. Der Starter prüft Platte,
   Kartenbestand und die tatsächlich vorhandene CoMaps-Laufzeit.

Der Download braucht zunächst Internet. Anschließend funktionieren Kartenanzeige,
Adress- und POI-Suche sowie Routenberechnung aus den lokal vorhandenen Daten.
Der OfflineWerk-Starter entzieht CoMaps den direkten Netzwerkzugriff. Für einen
verlässlichen Funktionstest WLAN und Ethernet tatsächlich ausschalten.

Den Starter gibt es auch als Kommando:

```bash
offlinewerk app navigation
```

Der allgemeine CoMaps-Menüeintrag verwendet das verwaltete OfflineWerk-Profil
nicht automatisch. Für die portable Datenplatte deshalb den OfflineWerk-Einstieg
verwenden.

## Umfang und Grenzen

| Funktion | Was der Aufbau bereitstellt |
|---|---|
| Weltweite Detailkarte | Sämtliche im kompatiblen CoMaps-Katalog veröffentlichten regionalen MWM-Dateien einschließlich Weltübersicht. Die tatsächliche Abdeckung folgt den zugrunde liegenden Daten. |
| Suche und Routen | Lokale Adress-/POI-Suche und Fuß-, Rad- sowie Autorouten. Sehr lange Routen brauchen ausreichend Arbeitsspeicher und einen eigenen Praxistest. |
| Topografische Informationen | Die in CoMaps enthaltene Gelände-/Outdoor-Darstellung und Höhenlinien. Das Archiv ist keine Sammlung vollständiger Rohhöhenmodelle oder Satellitenbilder. |
| Aktuelle Position | Benötigt einen unter Linux funktionierenden, offline nutzbaren GNSS-Empfänger. Ein ThinkPad oder Raspberry Pi erhält durch die Installation kein GPS. |
| Sprachführung | Für die Linux-Desktopversion wird keine verfügbare Sprachführung zugesagt. Die mobilen Funktionslisten sind kein Nachweis für Desktop-TTS. |
| Aktuelle Sperrungen und Verkehr | Ohne Internet stehen nur die bereits gespeicherten Kartendaten zur Verfügung. |

Die Desktopversion von CoMaps besitzt noch nicht alle Funktionen der mobilen
Anwendungen. Die Freigabe eines konkreten OfflineWerk-Abbilds muss deshalb einen
realen Offline-Start, Darstellung, Suche und Routen auf der vorgesehenen Hardware
umfassen. Profile und automatische Tests ersetzen diesen Gerätetest nicht.

## Aktualisieren und wiederherstellen

OfflineWerk hält den bestehenden Kartenstand während eines Downloads nutzbar.
Ein neuer Stand wird vollständig geprüft und dann als Ganzes aktiviert. Die
vorherige Generation bleibt für eine Rückkehr erhalten. Dafür muss die Platte
zeitweise beide Generationen plus Reserve aufnehmen können.

Der monatliche Kartenlauf aktualisiert nur einen bereits eingerichteten
Weltbestand innerhalb der geprüften Kartenserie. Anwendung und Laufzeiten werden
mit einem gezielt gepflegten Systemabbild aktualisiert; ein Kartenupdate wechselt
sie nicht. Bei fehlender Platte oder Verbindung bleibt der alte Bestand erhalten.

Das Kartenarchiv ist zwischen den unterstützten PC- und ARM-Systemen nutzbar,
sofern ihre freigegebenen Profile dieselbe Kartenserie unterstützen. Die
Anwendungen selbst sind architekturabhängig und gehören zum jeweiligen
Systemabbild. Zur Wiederherstellung daher zusätzlich das passende vollständige
OfflineWerk-Abbild aufbewahren. Ein JSON-Profil allein enthält keine Programme.

## Herkunft und weitere Hinweise

CoMaps bleibt als unveränderte Drittanwendung mit seiner offiziellen App-ID
`app.comaps.comaps` erkennbar. CoMaps selbst steht unter Apache-2.0;
OpenStreetMap-Daten unter ODbL. Mitgelieferte Bibliotheken und zusätzliche Daten
haben eigene Lizenz- und Urheberhinweise.

- [CoMaps: offizieller Download](https://www.comaps.app/download/)
- [CoMaps auf Flathub](https://flathub.org/apps/app.comaps.comaps)
- [OfflineWerk: Weltkartenprüfung](WORLD_MAPS.de.md)
- [Technische Build-, Profil- und Quellpaketdokumentation](maintainers/COMAPS_BUILD.de.md)

Dokumentationsstand: 1. Dezember 2026. Die hier entwickelten Architekturprofile
wurden anhand kleiner signierter Paketmetadaten geprüft; vollständige Builds und
die Geräteabnahme werden im jeweiligen Release-Nachweis dokumentiert.
