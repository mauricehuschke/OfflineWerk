# Google-Photos-Exporte offline aufbewahren

[English](PHOTO_IMPORT.md) | Deutsch

OfflineWerk importiert heruntergeladene Google-Takeout-Archive auf deine
Datenplatte. Du kannst einen vollständigen Ausgangsbestand importieren, spätere
Exporte ergänzen und gespeicherte Originale ohne Google oder Internetverbindung
öffnen. Jedes Importkonto hat eine eigene Datenbank, Originale und Metadaten.

Googles aktuelle Library API bietet keinen allgemeinen Zugriff auf eine
bestehende Fotobibliothek. Seit dem 31. März 2025 sind ihre Leseoperationen auf
Inhalte begrenzt, die von der anfragenden App erstellt wurden; die Picker API
gewährt Zugriff auf ausgewählte Elemente. OfflineWerk verwendet für diesen
Ablauf daher deine heruntergeladenen Takeout-Exporte. Siehe
[Googles API-Änderungen](https://developers.google.com/photos/support/updates).

## Vor dem ersten Import

1. Schließe deine OfflineWerk-Datenplatte an, registriere sie unter
   **Datenplatte** und bereite die Anwendungsdaten vor. Siehe
   [Installation](INSTALL.de.md).
2. Öffne bei bestehender Internetverbindung
   [Google Takeout](https://takeout.google.com/), wähle Google Photos und prüfe die
   enthaltenen Alben. Wähle für einen vollständigen Ausgangsbestand die gesamte
   Fotobibliothek. Notiere das gewählte Konto und den Umfang.
3. Fordere einen Export an, vorzugsweise ZIP oder TGZ. Lade **jeden nummerierten
   Archivteil** dieses Exports herunter. Notiere die von Google angezeigte
   Gesamtzahl.
4. Bewahre die Archive in einem eindeutig benannten Exportordner auf. Dieser
   kann auf deiner Datenplatte oder einem anderen eingehängten Laufwerk liegen.
   Vermische keine Teile verschiedener Exportdaten, Konten oder Albenauswahlen.
   Entpacke die enthaltenen Dateien nicht und benenne sie nicht um.
5. Plane Platz für die ursprünglichen Archive, importierte Originale, Metadaten
   und Arbeitsdateien ein. OfflineWerk verarbeitet während des Imports jeweils
   eine Datei zwischengespeichert und hält die Speicherreserve frei. Die Archive
   werden niemals automatisch gelöscht.

Google kann einen Export auf mehrere Archive verteilen. Während der Erstellung
vorgenommene Änderungen können im Export fehlen. Beachte die aktuellen
[Takeout-Downloadhinweise](https://support.google.com/accounts/answer/3024190?hl=en-GB)
und behalte den heruntergeladenen Export, bis du deinen lokalen Bestand geprüft
und eine unabhängige Sicherung erstellt hast.

## Einen Ausgangsbestand importieren

Öffne **Fotoimporte** im OfflineWerk-Dashboard, um **Google-Photos-Exporte** zu erreichen.

| Feld | Deine Eingabe |
| --- | --- |
| Importkonto-Kennung | Ein dauerhafter lokaler Name mit `photos-` am Anfang, beispielsweise `photos-personal`. Verwende für jedes Google-Konto eine eigene Kennung. |
| Exportkennung | Ein neuer Name für genau diesen Export, beispielsweise `takeout-20261201`. Verwende ihn nur beim Vervollständigen oder Wiederholen desselben Exports erneut. |
| Absolute Archivpfade | Ein vorhandener Archivpfad pro Zeile. Gemeint sind Pfade auf dem OfflineWerk-Rechner. |
| Vom Export angegebene Gesamtzahl der Teile | Die Gesamtzahl dieses Exports, einschließlich noch nicht heruntergeladener Teile. Lass sie bei unbekannter Zahl leer; die Abdeckung bleibt dann unvollständig. |
| Exportart | **Vollständiger Ausgangsbestand** für einen vollständigen ersten Export. |
| Gewählter Google-Photos-Umfang | **Gesamte Bibliothek gewählt** oder **Nur gewählte Alben**, passend zur Takeout-Auswahl. |
| Vorherige Exportkennung | Beim Ausgangsbestand leer lassen. |
| Umfangsbestätigung | Erst nach Prüfung des Umfangs und Download aller angegebenen Teile aktivieren. Sie ist anfangs nicht angekreuzt. |

Übliche nummerierte Dateinamen wie `takeout-20261201-001.zip` werden automatisch
erkannt. Enthalten deine Dateinamen keine Teilnummern, gib diese ausdrücklich an.
Ersetze diese Beispiele durch deine eigenen vorhandenen absoluten Pfade:

```text
1|/media/moe/OfflineData/exports/takeout-20261201-001.zip
2|/media/moe/OfflineData/exports/takeout-20261201-002.zip
```

Wähle **Gewählte Teile ansehen**, um Pfade, Größen und Nummerierung zu prüfen.
Diese Vorschau prüft die Archivinhalte noch nicht. Wähle anschließend
**Importieren und prüfen**. Während des Imports kannst du andere
Dashboard-Ansichten verwenden. Aktualisiere den Importstand, um das Ergebnis zu
sehen.

Der Importer liest Originale und Metadaten in begrenzten Blöcken. Unsichere
Pfade, Archivlinks, Spezialdateien, beschädigte Einträge und übermäßige
Entpackgrößen werden abgewiesen. Exportiertes HTML, Skripte oder andere
Archivinhalte werden nicht ausgeführt.

## Fehlende Teile oder spätere Exporte ergänzen

Behalte bei einem fehlenden Teil oder unterbrochenen Import dasselbe Importkonto,
dieselbe Exportkennung, Exportart und denselben Umfang bei. Gib die fehlenden
Archivteile an oder wiederhole die ursprüngliche Auswahl. Eine Wiederholung
prüft die angegebenen Bytes erneut und dedupliziert unveränderte Originale.
Dieselbe Teilnummer darf nicht unbemerkt andere Bytes erhalten. Gib einem neu
heruntergeladenen Ersatzexport eine neue Kennung.

Lege für einen späteren **vollständigen** Export eine neue Exportkennung an und
wähle erneut **Vollständiger Ausgangsbestand**. Bereits vorhandene identische
Originale teilen sich dieselbe gespeicherte Kopie. So lässt sich auch nach einer
Lücke am einfachsten ein neuer Ausgangspunkt herstellen.

Wähle bei einem Export mit **nur neuen oder aktualisierten Daten** die Exportart
**Folgeexport** und gib die unmittelbar vorherige Exportkennung an. Behalte
dasselbe Importkonto und denselben Umfang bei. Jeder frühere Export der
angegebenen Kette muss lokal geprüft sein. Fehlt ein dazwischenliegender Export,
importiere ihn zuerst oder erstelle einen neuen vollständigen Ausgangsbestand.
OfflineWerk kann einen nie angegebenen Export nicht selbst erkennen.

Google beschreibt eine Möglichkeit für geplante Google-Photos-Exporte mit neuen
oder aktualisierten Daten, wenn Google Photos das einzige ausgewählte Produkt
ist. Prüfe in den
[Takeout-Hinweisen](https://support.google.com/accounts/answer/3024190?hl=en-GB),
welche Möglichkeiten dein Konto tatsächlich anbietet. OfflineWerk importiert
von dir bereitgestellte Archive; dieser Importer meldet sich nicht bei Google
an, fordert keine Exporte an und lädt nicht jeden geplanten Export automatisch
herunter. Eine Cloudverbindung kann getrennt davon einen Bereitstellungsordner
herunterladen. Anschließend wählst du die heruntergeladenen Archive hier aus.
Siehe [Cloud- und NAS-Verbindungen](NAS_PROVIDERS.de.md).

## Das Ergebnis verstehen

**Deklarierter Export lokal geprüft** bedeutet, dass alle angegebenen Teile
gelesen, ihre Inhalte geprüft, der gewählte Umfang bestätigt und unterstützte
Medienmetadaten zugeordnet werden konnten. Bei einem Folgeexport muss auch die
angegebene Vorgängerkette diese Prüfungen bestehen. Das beweist **keine**
vollständige Sicherung des aktuellen Google-Kontos.

| Ergebnis oder Hinweis | Dein nächster Schritt |
| --- | --- |
| Archivteile fehlen | Lade die genannten Teilnummern herunter und importiere sie mit derselben Exportkennung. |
| Gesamtzahl unbekannt | Ermittle die Gesamtzahl des Exports und wiederhole den Import mit dieser Zahl. |
| Exportumfang unbestätigt | Prüfe vor der Bestätigung deine tatsächliche Takeout-Auswahl. |
| Metadaten müssen geprüft werden | Prüfe die ursprünglichen Archive auf fehlende, ungültige oder mehrdeutige JSON-Begleitdateien. Behalte die Archive; behandle den Stand nicht als vollständig. |
| Manchen Originalen fehlen zugeordnete Metadaten | Die Originale sind erhalten, ihre Metadatenabdeckung ist aber unvollständig. Prüfe, ob weitere Teile Begleitdateien enthalten. |
| Nicht unterstützte Dateien privat erhalten | Die Bytes sind außerhalb des Medienordners erhalten; ihre Bedeutung kann OfflineWerk nicht prüfen. |
| Vorheriger Export ist unvollständig | Vervollständige den früheren Export oder beginne mit einem neuen vollständigen Ausgangsbestand. |
| Import unterbrochen, abgebrochen oder fehlgeschlagen | Prüfe den Fehler, verbinde gegebenenfalls die richtige Platte erneut und wiederhole denselben Export. Fertige Originale bleiben erhalten. |

Der Abbruch erfolgt kooperativ: Wähle **Abbruch anfordern** und warte vor dem
Auswerfen eines Laufwerks auf das Ende der Aufgabe. Ein Plattenverlust stoppt
den Vorgang, statt persönliche Ersatzdaten auf der System-SSD anzulegen.
Wiederhole den Import nach dem erneuten Anschluss derselben registrierten
Datenplatte. Ein nicht abgeschlossener Lauf bleibt bis zur erfolgreichen
Wiederholung unvollständig.

## Originale, Zeitangaben und eigene Änderungen

Die ursprünglichen Medienbytes bleiben unverändert. Identische Originale aus
mehreren Alben, Teilen oder Exporten werden anhand von SHA-256 dedupliziert.
Verschiedene Dateien mit demselben Namen bleiben getrennt. Ursprüngliche
Dateinamen, Pfade innerhalb der Archive und Archivzeitangaben bleiben in der
Importdatenbank erhalten; rohe JSON-Begleitdateien werden getrennt aufbewahrt.

Google-Aufnahmezeitpunkte werden erfasst, wenn eine Begleitdatei eindeutig
zugeordnet werden kann. EXIF-Daten werden dabei nicht umgeschrieben.
TAR-Änderungszeiten werden übernommen, soweit sie darstellbar sind. ZIP-Köpfe
enthalten Datum und Uhrzeit ohne Zeitzone; OfflineWerk behält den Rohwert und
verwendet für die lokale Dateiänderungszeit eine Interpretation als UTC. Diese
lokale Dateizeit beweist weder Aufnahmezeitzone noch Aufnahmedatum.

Bearbeitest du ein gespeichertes Original, bewahrt ein späterer Import deine
bearbeitete Datei und speichert das unveränderte importierte Original getrennt.
Der Importstand zeigt erhaltene lokale Änderungen an. Keine Cloudlöschung
entfernt ein lokales Original. Album-Metadaten bleiben erhalten; dieser Importer
bildet jedoch nicht Googles gesamte Album-, Freigabe-, Gesichtserkennungs- oder
Bearbeitungsfunktionen nach.

Innerhalb deines registrierten Ordners `offlinewerk` verwendet jedes Importkonto:

| Speicherort | Inhalt |
| --- | --- |
| `apps/cloud/instances/photos-personal/files/` | Importierte Originalmedien für die Medienanwendung. |
| `apps/cloud/instances/photos-personal/metadata/` | Private Begleitdateien und erhaltene nicht unterstützte Exportdateien. |
| `apps/cloud/instances/photos-personal/state.sqlite` | Importverlauf, Hashes, Archivpfade, Zuordnungen und Abdeckung. |
| `apps/cloud/instances/photos-personal/staging/` | Temporäre Arbeit eines aktiven oder unterbrochenen Imports. |

Verwende das Dashboard für Importe und bearbeite die Datenbank nicht von Hand.
Sichere die gesamte registrierte Bibliothek auf ein zweites Gerät, damit
Originale, Metadaten und Datenbank zusammenbleiben. Beim Kopieren nur des
Medienordners gehen Importverlauf und Metadatenzuordnungen verloren.

## Unterstützte Formate und Grenzen

Unterstützte Container sind ZIP, TAR, TGZ, TAR.GZ und TAR.BZ2. Übliche
ZIP-Speicherung, Deflate und Bzip2 werden angenommen. Verschlüsselte Archive,
mehrteilige ZIP-Container, TAR.XZ, ZIP-LZMA, Links, Geräteeinträge und Sparse-TAR-
Dateien werden abgewiesen. Die getrennt nummerierten vollständigen ZIP-Dateien
von Takeout werden unterstützt; eine einzelne ZIP-Datei in `.z01`-Segmenten ist
ein anderes Format.

Aktuell gelten 1.000 ausgewählte Teile, 250.000 Dateieinträge und 2 TiB entpackte
Dateidaten pro Lauf, 32 GiB pro Eintrag, ein maximales Expansionsverhältnis von
1.000 mit einer Toleranz für kleine Dateien sowie Grenzen für Archivverzeichnisse
und Pfadlängen. Die JSON-Auswertung ist auf 2 MiB pro Begleitdatei begrenzt.
Größere Begleitdateien bleiben erhalten, aber ungeklärt. Sehr lange Folgeketten
benötigen nach 128 Vorgängerstufen einen neuen Ausgangsbestand. Freier Platz und
Speicherreserve der Datenplatte können einen Import früher stoppen.

Die Fotoerkennung umfasst übliche Endungen für JPEG, PNG, GIF, WebP, HEIC/HEIF,
AVIF, TIFF, BMP und Kamera-Rohdaten; die Videoerkennung umfasst übliche Endungen
für MP4, MOV, M4V, MKV, AVI, MTS/M2TS, WebM und 3GP. Die Erkennung erhält die
Bytes; die tatsächliche Wiedergabe hängt von installierter Mediensoftware und
unterstützten Codecs ab.

Automatische Prüfungen verwenden echte temporäre ZIP-/TAR-/PAX-/gzip-Archive,
echte SQLite-Datenbanken und Dateikopien. Sie prüfen das Vervollständigen
mehrteiliger Exporte, Wiederholungen und spätere Exporte, Namenskollisionen,
Begleitdateivarianten, lokale Änderungen, beschädigte und unsichere Archive,
Abbruch und simulierten Plattenverlust. Das ersetzt keine Prüfung mit deinem
eigenen heruntergeladenen Google-Export, echtem USB-Abziehen, Medienwiedergabe
oder einer vollständigen 2-TB-Bibliothek auf deiner Hardware.
