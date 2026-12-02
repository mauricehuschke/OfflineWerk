# Ausbauplan für Inhalte und Erste Hilfe

[English](CONTENT_PLAN.md) | Deutsch

**Status: Vorschlag, keine implementierte oder medizinisch freigegebene Funktion.**
Recherche geprüft am **1. Dezember 2026**. Die folgenden Datums- und
Rechteangaben beschreiben die für diesen Plan eingesehenen Quellen. Sie sind
weder Vereinbarungen mit Herausgebern noch ein Nachweis, dass ein Inhaltspaket
ausgeliefert werden darf. Keine medizinische Fachperson hat dieses Dokument
oder die vorgeschlagenen Abläufe freigegeben. Es wurden keine Anatomiedaten
importiert und keine Abnahmetests zu Leistung oder Barrierefreiheit abgeschlossen.

Dieser Plan beschreibt Inhaltsanwendungen für OfflineWerk: Erste Hilfe, Vorsorge,
Outdoorwissen, Reparaturen und verwandte praktische Nachschlagewerke. Er enthält
keine Behandlungsabläufe, gefährlichen Bauanleitungen oder Dosierungshinweise.
Umsetzung, Beschaffung der Inhalte und öffentliche Weiterverteilung benötigen
die unten festgelegten Freigaben. Prioritäten, Architektur und Prüfverfahren sind
Gestaltungsvorschläge; belegte Aussagen über externe Anbieter sind
Rechercheergebnisse.

Ergänzende Pläne: [Plattformarchitektur und Bereitstellung](PLATFORM_PLAN.de.md)
und [Cloud-Anbindungen und Offlinekopien](CLOUD_PLAN.de.md).

## 1. Produktumfang und Grundsätze der Bereitstellung

Die erste Zielgruppe sind gewöhnliche Haushalte, die sich auf Ausfälle von
Internet, Strom oder Dienstleistungen vorbereiten, einschließlich Familien mit
einem älteren ThinkPad oder unterstützten Raspberry Pi. Outdoorwissen ist
nützlich; spektakuläre Survivalthemen sollten eine Bibliothek zur Haushaltsvorsorge
jedoch nicht verdrängen.

Jede Anwendung sollte drei eindeutig gekennzeichnete Arten von Material anbieten:

- **Geprüfte Anleitung:** bewusst ausgewählte, versionierte und für eine
  festgelegte Zielgruppe, Sprache und Region freigegebene Inhalte.
- **Nachschlagebibliothek:** Originalhandbücher und Hintergrundpublikationen mit
  sichtbar ausgewiesener Zielgruppe und ihren Grenzen.
- **Persönliches oder gemeinschaftlich beigetragenes Material:** Nutzerimporte
  und ungeprüfte Beiträge, klar von geprüften Notfallinformationen getrennt.

Ein offizieller Herausgeber belegt die Herkunft, aber nicht die Eignung jedes
Dokuments für jeden Nutzer. Ein medizinisches Fachhandbuch, historisches
Feldhandbuch oder eine örtliche Anweisung muss diesen Kontext behalten.
Suchergebnisse sollten Prüfstatus, Quellenstand und Zielgruppe bereits vor dem
Öffnen zeigen. Das Download-Datum darf niemals als Zeitpunkt einer medizinischen
oder wissenschaftlichen Prüfung dargestellt werden.

Pakete sollten ohne Benutzerkonten, Nutzungsanalyse, externe Schriftarten,
Onlinemedien oder entfernten Suchdienst brauchbar sein. Druckbare Zusammenfassungen
und gewöhnliche Dokumentformate bieten einen zusätzlichen Zugang. Weder die
Offlinespeicherung noch ein unverändertes Betriebssystem garantieren, dass
Anleitungen aktuell bleiben.

## 2. Priorisiertes praktisches Curriculum

P0 ist der Umfang der ersten vorgeschlagenen Veröffentlichung, P1 folgt nach
deren Abnahme und P2 ist eine optionale Erweiterung. Diese Prioritäten beschreiben
die Entwicklungsreihenfolge, keine Rangfolge von Menschen oder einzelnen Notfällen.

| Priorität und Anwendung | Geplantes Curriculum | Geeignete Interaktion und Grenze |
|---|---|---|
| P0 — Erste Hilfe | Dringliche Situationen erkennen, Hilfe organisieren, Verletzungen, plötzliche Erkrankungen, umweltbedingte Notfälle und psychologische Erste Hilfe | Geprüfte Kurzansichten und ein eigener Lernbereich; keine Diagnose aus einem Körperbild |
| P0 — Wasser, Hygiene und Sanitärversorgung | Vorrats- und Versorgungsplanung, Risiken der Wasserqualität, Grenzen von Aufbereitungsverfahren, Handhygiene, unterbrochene Sanitärversorgung, Abfall und Sauberkeit im Haushalt | Checklisten, beschriftete Abbildungen und erklärende Vergleiche; technische Publikationen bleiben eine eigene Nachschlageebene |
| P0 — Lebensmittel und Haushaltsvorräte | Vorratsrotation, Ernährungsbedürfnisse, unterbrochene Kühlung, Lebensmittelverunreinigung, sichere Zubereitung und Haushaltsbestand | Lokaler Bestand, Datumsangaben und druckbare Listen; keine automatische Erklärung, dass ein Lebensmittel sicher verzehrbar sei |
| P0 — Schutz und Wetter | Geeigneter Schutz je Gefahrenlage, Evakuieren oder vor Ort bleiben, Kälte, Hitze, Nässe, Barrierefreiheit und Treffpunkte des Haushalts | Situationskarten, Packlisten und Kartenmaterial; keine Behauptung, ein kartiertes Gebäude sei aktuell sicher oder geöffnet |
| P0 — Energie, Wärme und Brandschutz | Energiebudgets, Beleuchtung, Akkupflege, Gerätedokumentation, Kohlenmonoxidrisiken, Brandvorsorge und Fluchtplanung | Einfache Rechner und gerätespezifische Handbücher; keine improvisierten Netzstrominstallationen oder ungeprüften Heizanleitungen |
| P0 — Kommunikation, Dokumente und Familie | Offlinekontakte, Treffpunkte, Dokumentkopien, vertrauenswürdige Informationen, Kinder, betreuungsbedürftige Personen, Bedürfnisse bei Behinderung und Haustiere | Private lokale Pläne und druckbare Karten; die Anwendung darf keine Fähigkeit zum Telefonieren oder Empfang aktueller Warnungen vortäuschen |
| P1 — Outdoorfertigkeiten, Feuer und vorübergehende Unterkunft | Wetterverständnis, Tourenvorbereitung, rechtliche und ökologische Grenzen, Ausrüstungswahl, Schutzprinzipien und kontrolliertes praktisches Training | Geprüfte Illustrationen und kurze Demonstrationen bei vorhandenen Rechten; regionale Einschränkungen behalten ihren Stand und können offline nicht als aktuell garantiert werden |
| P1 — Navigation | Kartenabdeckung verstehen, Grenzen der Positionierung, Routenplanung, Geländeverständnis und Orientierung ohne Netz | Anbindung heruntergeladener Karten und gespeicherter Routen; keine automatische Zusicherung von Zugang, Passierbarkeit oder verfügbarer Rettung |
| P1 — Reparatur und Wartung | Kleidung, Fahrräder, Werkzeuge, Haushaltsgeräte sowie ausgewählte Wasser- oder Energieausrüstung | Explosionszeichnungen, Teilelisten und modellspezifische Handbücher; Tätigkeiten mit erforderlicher Fachkunde werden gekennzeichnet |
| P1 — Natur und Tierwelt | Örtliche Ökologie, Gefahren, Tier- und Pflanzenbeobachtung, jahreszeitliche Informationen und verantwortliches Verhalten | Regionale Bestimmungsbücher und Merkmalsvergleiche; eine unsichere Bestimmung darf nicht zur Verzehr- oder Behandlungsempfehlung werden |
| P2 — Längerfristiges praktisches Wissen | Gartenbau, Haltbarmachung, grundlegendes Handwerk, gemeinschaftliche Organisation und ausgewählte technische Nachschlagewerke | Kuratierte Kurse und Nachschlagesammlungen; Fachthemen erhalten eigene Prüfverantwortliche und Voraussetzungen |

Das deutsche [Vorsorgeprogramm des BBK](https://www.bbk.bund.de/DE/Warnung-Vorsorge/Vorsorge/vorsorge_node.html)
ist ein geeigneter thematischer Rahmen: Es behandelt ausdrücklich Schutz,
Gesundheit und Hygiene, Brandschutz, Stromausfälle und Naturgefahren. Zu den
aktuellen Materialien gehören mehrere Sprachen, Leichte Sprache und
herunterladbare Videos in Deutscher Gebärdensprache. Diese Verfügbarkeit belegt
keine Erlaubnis zur Weiterverteilung.

Für die Quellenauswahl bietet die CDC konkrete Materialien zu
[Wasser in Notlagen](https://www.cdc.gov/water-emergency/about/index.html),
[Lebensmitteln nach einem Notfall](https://www.cdc.gov/food-safety/foods/keep-food-safe-after-emergency.html)
und [Gefahren bei Stromausfall](https://www.cdc.gov/natural-disasters/response/what-to-do-protect-yourself-during-a-power-outage.html).
Das [WHO-Trinkwasserkompendium von 2025](https://www.who.int/publications/i/item/9789240113992)
richtet sich an Ingenieure, Planungsverantwortliche und Fachpraktiker. Es gehört
in die technische Nachschlageebene und sollte nicht als kurze Haushaltsanleitung
präsentiert werden.

## 3. Erste-Hilfe-Curriculum und Grenzen der Zielgruppe

Die [ERC-Leitlinien 2025](https://www.erc.edu/science-research/guidelines/guidelines-2025/)
sollten als europäische Referenz für Wiederbelebung und die
[IFRC-Leitlinien 2025](https://www.ifrc.org/sites/default/files/2026-03/IFRC%20International%20First%20Aid%2C%20Resuscitation%20and%20Education%20Guidelines%202025.pdf)
als breitere Grundlage für die Programmentwicklung dienen. Die IFRC richtet
sich an Programmentwickler und Ausbildende. Ihre Leitlinien sind eine Grundlage
für Lehrprodukte, kein fertiger Ersatz für ein Laienhandbuch.

Das vorgeschlagene Curriculum hat acht Module: Vorbereitung und Eigenschutz;
Erkennen und Kommunikation; Bewusstsein und Atmung; Wiederbelebung und
AED-Lernen; Blutungen und weitere Verletzungen; plötzliche Erkrankungen;
umweltbedingte Notfälle; psychologische Erste Hilfe. Auswahl, Formulierung und
Reihenfolge der Inhalte unterliegen weiterhin der medizinischen und didaktischen
Prüfung.

Material für Erwachsene, Kinder und Säuglinge muss ausdrücklich unterschieden
werden. Schwangerschaft, ältere Menschen, Behinderung, Kommunikationsbarrieren
und relevante örtliche Bedingungen benötigen geprüfte Anpassungen oder klar
benannte Lücken. Notgeburt, Medikamente, Vergiftungen und andere Fachthemen dürfen
nicht allein deshalb Verfahrensdetails erhalten, weil eine Quellpublikation
solche enthält.

Psychologische Erste Hilfe sollte unterstützende Kommunikation, praktische
Bedürfnisse, Privatsphäre, persönliche Grenzen und den Zugang zu Hilfe behandeln.
Sie darf nicht als Psychotherapie oder automatische Diagnose psychischer
Erkrankungen dargestellt werden. Anleitungen für reale Notfälle dürfen nicht
von einem frei antwortenden Chatbot erzeugt werden.

Praktische Ausbildung bleibt Teil des Lernplans. Das
[DRK-Kursprogramm](https://www.drk.de/hilfe-in-deutschland/kurse-im-ueberblick/rotkreuzkurs-erste-hilfe/)
beinhaltet praktische Ausbildung; die
[Beschreibung des Online-Ratgebers beim DRK Krefeld](https://www.drk-krefeld.de/angebote/erste-hilfe.html)
unterscheidet das Nachschlageangebot ausdrücklich von einem Erste-Hilfe-Kurs.
OfflineWerk darf keine anerkannte Qualifikation ausstellen oder Gleichwertigkeit
mit einem Kurs suggerieren.

Das [WHO-ICRC-Programm Basic Emergency Care](https://www.who.int/publications/i/item/9789241513081)
richtet sich an medizinische Erstversorgungskräfte. Es kommt als gesonderte
Fachbibliothek infrage, nicht als allgemeines Standardcurriculum. Der Anbieter
führt auch aktualisierte Lehrmaterialien auf. Das zeigt, warum ein
heruntergeladenes Originalhandbuch allein nicht die Aktualität des gesamten
Programms belegt.

## 4. Notfallzugang, Lernen und Barrierefreiheit

Die vorgeschlagene **Notfallansicht** sollte unmittelbar kurze, geprüfte
Informationen öffnen. Davor dürfen weder Quiz noch Anmeldung, Einführung oder
3D-Ladebildschirm liegen. Regionale Notfallkontakte und ein eindeutiger Rückweg
zur Übersicht bleiben sichtbar. OfflineWerk muss das Anzeigen einer Rufnummer
vom tatsächlichen Telefonieren unterscheiden und darf kein funktionierendes
Telefonnetz voraussetzen.

Große Bedienelemente, vorhersehbare Navigation, einfache Sprache und jeweils eine
klar umrissene Ansicht sind vorzusehen. Text und statische Abbildungen müssen die
wesentlichen Informationen enthalten; Audio und Video sind optionale
Alternativen. Eine unsichere Antwort darf Nutzer nicht in eine scheinbar präzise
Kategorie zwingen. Die medizinisch Prüfenden müssen jede Verzweigung, Ausnahme
und jeden Ausstieg eines interaktiven Ablaufs freigeben.

Die **Lernansicht** kann Erklärungen, Quellenhinweise, Demonstrationen,
Übungsfragen und Wiederholungserinnerungen anbieten. Sie sollte sichtbar machen,
welche Fertigkeiten angeleitete Praxis benötigen. Gespeicherter Lernfortschritt
gehört zur jeweiligen Anwendung und bescheinigt keine Kompetenz. Wettbewerb,
Belohnungen oder ablenkende Animationen gehören nicht in die Notfallansicht.

Eine 2D-Körperansicht von vorn und hinten sowie eine per Tastatur erreichbare
Themenliste bilden die Grundlage der Navigation nach Körperregion. Dieselben
Themen müssen auch ohne Bilder, WebGL, Ton oder Zeigegerät erreichbar bleiben.
Optionales 3D sollte im Lernmodus Orientierung, Beschriftungen und Ebenen
unterstützen, ergänzt durch reduzierte Bewegung und statische Alternativen.

[WCAG 2.2](https://www.w3.org/TR/wcag/) AA dient als vorgeschlagenes Abnahmeziel.
Zu prüfen sind Textalternativen, Kontrast, Fokus, Tastaturbedienung,
Vergrößerung, Untertitel, Transkripte und verständliche Beschriftungen.
Konformität wird erst nach Prüfung behauptet; eine Checkliste erfasst nicht alle
Bedürfnisse. Repräsentative Nutzer und tatsächliche leistungsschwache Geräte
gehören zur Abnahme.

## 5. Anatomiedaten und Grenzen von 3D

**BodyParts3D ist der bevorzugte erste Kandidat.** Die offizielle
[Lizenzseite](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html) nennt
CC BY 4.0. Eine [Mitteilung vom 26. November 2026](https://dbarchive.biosciencedbc.jp/update_histories/180)
bestätigt ausdrücklich, dass diese Lizenz veraltete
BY-SA-2.1-Japan-Kommentare in einigen OBJ-Dateien ersetzt. Diese Mitteilung ist
als Teil des Rechtenachweises aufzubewahren.

Die offizielle [Downloadübersicht](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html)
nennt OBJ-Archive von ungefähr 62 MB mit 1.258 Einträgen beziehungsweise 136 MB
mit 2.234 Einträgen. Das sind Anbieterangaben, keine für OfflineWerk erhobenen
Messwerte. Die [Datenbankbeschreibung](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/desc.html)
beschreibt einen erwachsenen männlichen Referenzkörper. Daraus folgt keine
Gültigkeit für Kinder, Schwangerschaft oder individuelle Patienten. Eine aktuelle
Lizenzklarstellung bedeutet nicht, dass die zugrunde liegenden Anatomiedaten neu
erstellt wurden.

Nur benötigte Strukturen auswählen, Quellkennungen erhalten und geprüfte
GLB-Ableitungen in einem reproduzierbaren Inhaltsbuild erzeugen. Veränderungen
und Namensnennung nach [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
dokumentieren. Veröffentlichte Download-Prüfsummen, die Identität des gewählten
Releases und tatsächliche Ressourcenbudgets der Geräte müssen noch ermittelt
werden; sie dürfen nicht erfunden werden.

Die [HuBMAP Human Reference Atlas Library](https://humanatlas.io/3d-reference-library)
und ihr [Quellrepository](https://github.com/hubmapconsortium/ccf-3d-reference-object-library)
sind geeignete ergänzende Kandidaten für GLB-Organe, einschließlich männlicher
und weiblicher Varianten. Die [HuBMAP-FAQ](https://docs.hubmapconsortium.org/faq.html)
unterscheidet Referenzdaten unter CC BY 4.0 von Softwarelizenzen. Version und
Herkunft jedes Objekts müssen ausgewählt und festgehalten werden; der Code eines
Viewers benötigt eine eigene Lizenzprüfung.

**Z-Anatomy noch nicht pauschal als Gesamtpaket freigeben.** Die offizielle
[Attributionsdatei der Modelle](https://github.com/Z-Anatomy/Models-of-human-anatomy/blob/master/License.txt)
führt neben ihrer allgemeinen BY-SA-4.0-Erklärung Innenohr- und Nierenmodelle mit
nichtkommerziellen Bedingungen unter Materialien auf, die als Referenzen oder
enthaltene beziehungsweise bearbeitete Inhalte beschrieben werden. Ihre genaue
Einbindung und die geltenden Erlaubnisse bleiben ungeklärt. Das
[Unity-Projekt](https://github.com/Z-Anatomy/Unity-app_Z-Anatomy)
verweist ebenfalls auf gesonderte Lizenzunterlagen. Die enthaltenen Komponenten
müssen vor einer Übernahme geklärt werden. Das ist eine offene Frage, keine
Feststellung, dass eine Übernahme unmöglich sei.

Ein anatomisches Modell ist keine validierte Erste-Hilfe-Animation. Bewegungen,
Kontaktpunkte, Kameraposition, körperliche Vielfalt und erklärender Text
benötigen gesonderte Erstellung und Prüfung. Korrekte statische Abbildungen sind
einer beeindruckenden, aber irreführenden Animation vorzuziehen. Die ausgewählten
Daten auf beiden Zielplattformen messen; ihre Eignung nicht allein aus der
Archivgröße ableiten.

## 6. Quellenrechte und Entscheidungen zur Beschaffung

Das folgende Verzeichnis hält Rechercheergebnisse zum Prüfdatum fest. Ein Link,
kostenloser Download, Open-Access-Hinweis oder eine Erlaubnis für einzelne
Teilnehmende berechtigt für sich genommen nicht zur Weiterverteilung in einem
öffentlichen Abbild. Auch Softwarelizenzen decken beigefügte Fotos, Texte,
Übersetzungen oder Modelle nicht automatisch ab.

| Anbieter | Festgestellte Bedingungen | Vorgeschlagene Übernahmeentscheidung |
|---|---|---|
| [ERC Download Centre](https://www.erc.edu/download-centre) | Kostenlose Bildungsnutzung ist genannt; kommerzielle Nutzung benötigt eine Vereinbarung | Als wissenschaftliche Referenz verwenden; Rechte für die konkreten übernommenen Inhalte und Bearbeitungen klären |
| Oben verlinkte IFRC-PDF von 2025 | Nichtkommerzielle Kopien mit Quellenangabe sind gestattet; der [Bibliotheksdatensatz](https://ifrc.soutron.net/public/catalogue/en-GB/RecordView/Index/32924) ist restriktiver | Den publikationsbezogenen Hinweis bewahren; Übersetzung, Bearbeitung und Verteilungsumfang vor dem Packaging klären |
| [DRK-Handbuch, Ausgabe 2025](https://www.drk-intern.de/fileadmin/Bilder_und_Videos/Marketingforen/DRKS-Verlag/Bilder_und_Dokumente/HB/KV_Berlin_Schoeneberg.pdf) | Download-Erlaubnis für Teilnehmende besteht neben Einschränkungen für Kopie, Übersetzung und Verbreitung | Kein öffentliches Paket ohne erforderliche Erlaubnis; persönlicher Zugang ist keine Projektlizenz |
| [WHO-Urheberrechtsrichtlinie](https://www.who.int/about/policies/publishing/copyright) | Viele Publikationen verwenden CC BY-NC-SA 3.0 IGO, mit Ausnahmen und Drittmaterial | Jede Publikation, Namensnennung, Bearbeitungshinweise und kommerziellen Nutzungsumfang prüfen |
| [BBK-Impressum](https://www.bbk.bund.de/DE/Service/Impressum/impressum.html) | Website-Texte und -Bilder benötigen für Vervielfältigung oder Verbreitung grundsätzlich Zustimmung | Eine konkret anwendbare Freigabe finden oder Erlaubnis einholen; Behördenstatus nicht mit unbegrenzter Nachnutzung gleichsetzen |
| [CDC-Richtlinie für Behördenmaterial](https://www.cdc.gov/other/agencymaterials.html) | Viele Inhalte sind nachnutzbar, mit Quellenangabe, Anforderungen gegen den Anschein einer Empfehlung und Ausnahmen, einschließlich Dritt- und internationaler Rechte | Jedes ausgewählte Element prüfen und den dafür geltenden Rechtehinweis erhalten |
| [iFixit-Lizenzierung](https://about.ifixit.com/Info/Licensing) | Inhalte verwenden CC BY-NC-SA 3.0; kommerzielle Erlaubnis ist gesondert geregelt | Eine optionale Reparatursammlung benötigt ein kompatibles Verteilungsmodell oder ausdrückliche Erlaubnis |

Die [Open-Access-Richtlinie der WHO](https://www.who.int/about/policies/publishing/open-access)
lizenziert nicht rückwirkend alle älteren Publikationen neu. Die Lizenz eines
neueren Dokuments darf nicht auf ein älteres Handbuch übertragen werden.
Ebenso kann eine Übersetzung oder interaktive Bearbeitung weitergehende Rechte
als die unveränderte Wiedergabe benötigen.

Material bevorzugen, das im vorgesehenen öffentlichen Verteilungsmodell
rechtmäßig weitergegeben und bearbeitet werden kann. Eingeschränkt nutzbare
Nachschlagewerke gesondert kennzeichnen. Ein vom Nutzer angestoßener Download
umgeht keine fehlende Erlaubnis. Es wurden keine Vereinbarungen,
Herausgeberpartnerschaften oder kommerziellen Freigaben eingeholt.

## 7. Unabhängige Anwendungsdaten und strikte HDD-Speicherung

Jede Inhaltsanwendung sollte eine unabhängige SQLite-Zustandsdatenbank und
versionierte, nur lesbare kuratierte Pakete besitzen. Vorgeschlagene App-IDs sind
`first-aid`, `survival`, `field-nature`, `repair` und `navigation-learning`.
Dies sind geplante Kennungen, keine vorhandenen Schnittstellen.

Unterhalb der registrierten HDD ist
`apps/<app-id>/state/state.sqlite` für Lesezeichen, Fortschritt und Einstellungen
sowie `apps/<app-id>/packs/<pack-id>/<version>/` für unveränderliche Inhalte
vorgesehen. Ein Paket kann eine eigene nur lesbare `content.sqlite`, Dokumente,
Bilder und Medien enthalten. Heruntergeladene Medien, abgeleitete Suchindizes,
Vorschaubilder, temporär entpackte Daten und Rückkehrversionen gehören ebenfalls
auf diese HDD. Ausführbare Laufzeitkomponenten bleiben auf dem Systemdatenträger.

`app_version`, `db_schema_version`, `pack_version` und `content_schema_version`
getrennt führen. Vor der Aktivierung kompatible Leserversionen deklarieren.
Zustandsdaten vor Migrationen sichern; bei einer Rückkehr der Laufzeit muss die
Kompatibilität des Zustandsschemas berücksichtigt werden. Ein Update einer
Anwendung darf nicht die Datenbank einer anderen umschreiben. Ein gemeinsames
Dashboard oder ein gemeinsamer Suchindex sollte unterstützte Leseschnittstellen
und wiederaufbaubare Indizes verwenden, ohne die Hoheit über Anwendungszustände
zu übernehmen.

Persönliche Notizen, Vorratsbestände und gesundheitsbezogene Einstellungen bleiben
außerhalb signierter kuratierter Pakete. Sie benötigen ein eigenes Sicherungs-
und Datenschutzkonzept. Community-Importe erhalten einen eigenen Namensraum und
werden nicht dadurch maßgeblich, dass sie in der Suche erscheinen oder in das
Verzeichnis eines geprüften Pakets kopiert werden.

**Standard: Alle Inhalte bleiben auf der HDD.** Bei abgezogenem Laufwerk die
Nichtverfügbarkeit wahrheitsgemäß anzeigen. Notfallinhalte nicht stillschweigend
auf der SSD zwischenspeichern. Ein **optionaler minimaler Notfallkern auf der SSD**
ist eine gesondert zu genehmigende Ausnahme. Er benötigt ausdrückliche
Nutzerzustimmung, einen angegebenen Größen- und Inhaltsumfang, klares
Updateverhalten und eine Möglichkeit zum Entfernen. Nur ein ausgewählter
geprüfter Kern käme infrage; persönliche Daten und große Medien bleiben auf der
HDD. Solange diese Option nicht genehmigt und implementiert ist, darf sie nicht
als verfügbar beworben werden.

## 8. Redaktioneller Lebenszyklus, Sprachpaare und Rückzug

Jedes vorgeschlagene Paketmanifest sollte Identität, Ausgabe, Quell-URLs,
Abrufdaten, genaue Dateiprüfsummen und -größen, Zielgruppe, Region, Sprachen,
Lizenz, Namensnennung, Bearbeitungshistorie und Kompatibilitätsanforderungen
festhalten. Geltende Quellen- und Rechtenachweise im erlaubten Umfang archivieren;
die Upstream-Identität von der OfflineWerk-Ableitung getrennt erhalten. Ist eine
Quellenarchivierung nicht erlaubt, zulässige Metadaten und Belege bewahren und die
Grenze der Reproduzierbarkeit dokumentieren. Keine Upstream-Signaturen oder
Verträge erfinden.

Medizinische und andere sicherheitsrelevante Pakete brauchen namentlich benannte
Prüfverantwortliche, Prüfdatum, Prüfumfang, offene Punkte und einen nächsten
Prüftermin. Geeignete medizinische und Erste-Hilfe-didaktische Fachkunde ist
erforderlich; pädiatrische oder andere Fachinhalte benötigen entsprechende
Fachkunde. Dieser Plan benennt Rollen, keine eingesetzten Prüfpersonen.
Technische Prüfungen können deren Freigaben nicht ersetzen.

Englisch und Deutsch bilden ein festgeschriebenes Veröffentlichungspaar.
Übersetzungen erhalten stabile Inhaltskennungen und eine ausdrücklich gemeinsame
Revision. Bedeutung, Mengen, Einheiten, Beschriftungen, Bilder und Verzweigungen
zusammen prüfen. Maschinelle Übersetzung darf einen Entwurf vorbereiten, aber
nicht freigeben. Für eine neue Quellrevision benötigen die davon abhängigen
Übersetzungen eine erneute Freigabe. Die bisherige freigegebene Generation bleibt
an ihren früheren Quellstand gebunden und bis zu einem sicherheitsbedingten
Rückzug weiter nutzbar. Das passende Paar atomar
veröffentlichen oder das letzte freigegebene Paar erhalten und klar melden, dass
das Update auf Übersetzungsprüfung wartet.

Der Updater darf Upstream-Änderungen unabhängig von Anwendungsupdates erkennen
und Kandidaten vorbereiten. Eine medizinische Quellenrevision darf er nicht
automatisch freigeben. Vor der Aktivierung Integrität, Rechte, Kompatibilität und
menschliche Freigaben prüfen. Ein gewöhnlicher Downloadfehler erhält die aktive
freigegebene Generation.

Einen Prüftermin von einer bekanntermaßen schädlichen oder ungültigen
Veröffentlichung unterscheiden. Eine überfällige Prüfung soll sichtbar sein,
ohne automatisch die einzige verfügbare Anleitung zu entfernen. Ein signierter
Rückzugshinweis soll betroffene Pakete, Grund, Ersatz oder sichere Alternative
und die Behandlung bestehender Installationen benennen. Zurückgezogene Inhalte
verlassen den empfohlenen Zugang; zulässige Prüfbelege erhalten und eine
erneute Aktivierung gesperrter Versionen durch Rückkehr verhindern. Ein
Offlinegerät erfährt erst beim Empfang einer authentifizierten Aktualisierung
von einem neu ausgesprochenen Rückzug.

## 9. Freigabekriterien für Übernahme und Veröffentlichung

Ein Paket wird nicht allein durch erfolgreichen Download oder Darstellung zur
Standardempfehlung. Für jedes Kriterium ist eine dokumentierte Entscheidung
erforderlich:

1. **Zweck und Zielgruppe:** Unterstützte Nutzung, Nutzer, Regionen, Altersgruppen
   und Ausschlüsse festlegen. Patientenspezifische Entscheidungsfunktionen vor
   der Umsetzung bewerten.
   [MDCG 2019-11 Rev. 1](https://health.ec.europa.eu/system/files/2025-06/mdcg_2019_11_en.pdf)
   behandelt die Einordnung von Software nach ihrer Zweckbestimmung;
   Offlinebetrieb ist keine pauschale Ausnahme. Eine geeignete Bewertung
   einholen, keine vermeintliche rechtliche Schlussfolgerung aus diesem Plan.
2. **Rechte und Herkunft:** Konkrete Inhalte, Erlaubnisse, Hinweise,
   Weiterverteilungsumfang, Bearbeitungen und Quellenbelege freigeben.
   Komponenten mit unterschiedlichen Lizenzen einzeln klären.
3. **Inhaltliche Prüfung:** Kompetente redaktionelle und fachliche Freigabe
   einholen, einschließlich jeder interaktiven Verzweigung, Abbildung und
   Übersetzung. Maßgebliche Referenzen von Community-Vorschlägen trennen.
4. **Integrität des Artefakts:** Manifeste, Prüfsummen, Medienformate,
   Vollständigkeit der Abhängigkeiten und lokale Links validieren; entfernte
   Abhängigkeiten und fehlerhafte Pakete zurückweisen. Bei fehlgeschlagenen
   Updates die vorherige nutzbare Generation erhalten.
5. **Anwendungskompatibilität:** Deklarierte Leser- und Schemamatrix,
   Wiederherstellung nach Migrationen, unabhängige Datenbanken und
   Rückkehrverhalten überprüfen.
6. **Offline-Ausfallsicherheit:** Fehlendes Internet, fehlende HDD, unterbrochene
   Updates, Platzmangel, beschädigte Medien und nicht verfügbare optionale
   Darstellungen testen. Wahrheitsgemäße Verfügbarkeit statt einer irreführenden
   grünen Bereitschaftsanzeige darstellen.
7. **Bedienbarkeit und Barrierefreiheit:** Mit repräsentativen Nutzern das Finden
   von Notfallthemen, Korrekturen falscher Auswahl, Tastatur- und
   Screenreaderzugang, lesbare Abbildungen und Medienalternativen testen.
8. **Hardware und Betriebsaufwand:** Startzeit, Speicherbedarf, Darstellung und
   Laufwerksnutzung auf dem X270 und den unterstützten Pi-Konfigurationen messen.
   Budgets aus Nachweisen ableiten.
9. **Betrieb und Rückzug:** Verantwortliche, Änderungsbeobachtung,
   Korrekturbearbeitung und Prüfzuständigkeit festlegen. Rückkehr nach einem
   defekten Paket und einen sicherheitsbedingten Rückzug als unterschiedliche
   Vorgänge erproben.

## 10. Umsetzungsreihenfolge und offene Entscheidungen

**Stufe 1:** Quellen- und Rechteverzeichnis, Anwendungsgrenzen, ausschließliche
HDD-Speicherung und Prüfverantwortung festlegen. Kleine Prototyppakete mit
eindeutig nichtmedizinischen Platzhalterinhalten erstellen, um Packaging und
Zugriffswege zu testen.

**Stufe 2:** P0-Haushaltsinhalte und ein kleines Erste-Hilfe-Curriculum entwickeln
und prüfen lassen. Text, 2D-Navigation, Druck und grundlegende Barrierefreiheit
vor umfangreichen Medien liefern. Vollständigen Offlinebetrieb und
Wiederherstellung nach Updatefehlern auf der Zielhardware nachweisen.

**Stufe 3:** Freigegebene audiovisuelle Lehrinhalte, ausgewählte
BodyParts3D-Strukturen und P1-Anwendungen ergänzen. Jede Funktion nur abnehmen,
wenn sie einer benannten Lernaufgabe hilft und den grundlegenden Zugangsweg erhält.

**Stufe 4:** Fachliche oder regionale Bibliotheken erweitern, sobald ihre
gesonderten Rechte-, Fachkunde- und Pflegeanforderungen finanziert und
verantwortlich zugeordnet sind.

Offen sind der vorgesehene medizinische Umfang, verantwortliche menschliche
Prüfpersonen, Rechte an ausgewählten Publikationen, die optionale SSD-Ausnahme,
das gewählte Anatomie-Release und seine Bearbeitungen, praktische
Leistungsbudgets sowie ein finanziertes Prüf- und Rückzugsverfahren.
Vollständige Recherche und zweisprachige Dokumentation sind Planungsergebnisse.
Sie belegen weder medizinische Freigabe noch Herausgebererlaubnis,
Implementierung oder Veröffentlichungsreife.
