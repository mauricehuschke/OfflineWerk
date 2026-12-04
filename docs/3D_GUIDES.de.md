# Lokale 3D-Darstellungen und Panoramen erkunden

[English](3D_GUIDES.md) | Deutsch

Öffne **3D-Beispiele** im OfflineWerk-Dashboard, um einen schematischen Körper,
einen Unterstandsrahmen, einen Schnurverlauf oder ein Panorama zu betrachten.
Alles dafür Nötige wird mit OfflineWerk geliefert. Beim Betrachten werden keine
Modelle, Schriften, Decoder oder Grafikbibliotheken heruntergeladen.

Die Beispiele helfen dir, Formen und benannte Bestandteile zu betrachten. Sie
ersetzen keine geprüfte praktische oder medizinische Anleitung. Eine installierte
Anleitung kann denselben Betrachter für eine unterstützte Darstellung öffnen;
Quellen, Lizenz, Prüfstatus und Anweisungen bleiben Aufgabe der Anleitung.

Das [Offline-Feldbuch](FIELD_GUIDES.de.md) beschreibt 32 weitere Blender-Studien, die jedes praktische Thema, jeden Artensteckbrief und die sieben medizinischen Prüfentwürfe begleiten. Vier Studien verwenden zugeordnete anatomische Oberflächen eines erwachsenen Referenzkörpers. Drehe sie, betrachte die Unterseite und wähle bei diesen vier Modellen beschriftete Teile. Das gerenderte Bild bleibt ohne WebGL lesbar.

## Eine Darstellung auswählen

Verwende **Darstellung wählen** und anschließend eine der Schaltflächen unter
dem Bild. Der ausgewählte Bestandteil wird nach Möglichkeit hervorgehoben, die
Ansicht wechselt und die zugehörige Erklärung bleibt als Text verfügbar.

| Darstellung | Was du betrachten kannst | Grenzen |
|---|---|---|
| Orientierung am Körper | Vorder- und Rückseite, Kopf, Rumpf, Arme und Beine | Bewusst vereinfachte Proportionen. Keine Organe, Diagnose, Behandlung oder Wiederbelebungsanleitung; keine medizinische Prüfung. |
| Bestandteile eines Unterstands | A-Rahmen, Abdeckungsflächen und Grundfläche | Keine Maße, Tragfähigkeiten, Befestigungen, Standortbewertung, Wetterfestigkeit oder Baufreigabe. |
| Überhandknoten betrachten | Schematische unbelastete Schnur, Schlaufe, Kreuzung und Enden | Formenbetrachtung, keine Knüpfanleitung oder Sicherheitsprüfung. Nicht zum Sichern von Personen oder Lasten, Klettern, Retten oder Fesseln verwenden. |
| 360°-Panorama | Referenzkugel oder unterstütztes lokales Panoramafoto | Richtungen beziehen sich auf das Bild; sie sind keine Kompassrichtungen und kein Nachweis deines Standorts. |

Es läuft jeweils nur eine 3D-Ansicht. Beim Öffnen einer weiteren Darstellung
wechselt die vorherige zu Text und 2D zurück. Ihre Erklärung bleibt verfügbar.

## Die Ansicht bewegen

Ziehe das Bild zum Drehen oder verwende **Nach links drehen**, **Nach rechts
drehen**, **Nach oben schauen** und **Nach unten schauen**. **Vergrößern** und
**Verkleinern** ändern den Betrachtungsabstand beziehungsweise das Sichtfeld im
Panorama. **Ansicht zurücksetzen** stellt die erste Betrachtungsansicht wieder her.

Der Betrachter funktioniert auch mit der Tastatur. Fokussiere das Bild zuerst
mit Tab oder klicke es an.

| Taste | Aktion |
|---|---|
| Pfeiltasten | Nach links/rechts drehen oder nach oben/unten schauen |
| `+` / `-` | Vergrößern/verkleinern |
| Pos1 | Erste Ansicht wiederherstellen |
| Escape | Zu Text und 2D wechseln und **3D einschalten** fokussieren |

Jede Betrachtungsansicht ist zusätzlich über eine normale, mit der Tastatur
bedienbare Schaltfläche erreichbar. Das Bild dreht sich nie automatisch.
OfflineWerk zeichnet ein neues Bild, wenn du die Ansicht oder ihre Größe änderst,
statt eine unveränderte Darstellung ständig neu zu zeichnen.

## Ein eigenes 360°-Foto öffnen

1. Lege ein vollständiges equirektangulares Panorama in einem öffentlichen
   Medienordner deiner registrierten Platte ab, etwa
   `offlinewerk/library/pictures/`.
2. Indexiere diesen Ordner unter **Medien**, öffne das Bild und wähle
   **Panorama öffnen**.
3. Verwende die Richtungsschaltflächen oder ziehe die Ansicht. Mit **Text und 2D
   verwenden** siehst du das vollständige flache Bild.

Ein equirektangulares Panorama bildet die vollständige Kugel ab und hat ein
exaktes Verhältnis von Breite zu Höhe von 2:1, etwa 4096 × 2048 Pixel. Gewöhnliche
breite Fotos und unvollständige Panoramen werden nicht automatisch in eine
vollständige Kugel umgewandelt.

Unterstützt werden Originale als JPEG, PNG und WebP bis 64 MiB und 32 Millionen
Pixel. OfflineWerk erstellt eine JPEG-Kopie mit höchstens 2048 × 1024 Pixeln und
2 MiB. Die kleinere Größe begrenzt Grafikspeicherbedarf und Ladezeit. Feine
Details fallen deshalb geringer aus als in einem großen Original. Die
Originaldatei bleibt erhalten.

Die abgeleitete Kopie liegt unter
`offlinewerk/apps/media/cache/panoramas/` auf der registrierten Platte. Es wird
keine persönliche Panoramakopie auf die Systemplatte geschrieben. Dekodiertes
Bild und Grafiktextur sind vorübergehende Speicherinhalte und werden beim
Verlassen des Betrachters freigegeben. Wenn du 3D schließt und das flache Foto
offen lässt, wird die Grafiktextur freigegeben; das begrenzte flache Bild bleibt
verfügbar.

Auswählen lässt sich nur ein indexiertes lokales Bild. Der Betrachter akzeptiert
keine Webseitenadresse, keinen entfernten Panoramadienst und keine beliebige
Anwendungsdatei. Wenn du ein Original außerhalb von OfflineWerk ersetzt,
indexiere es erneut, bevor du sein Panorama öffnest. Fehlende oder geänderte
Dateien sowie eine nicht verfügbare Datenplatte stoppen den Vorgang.
[Medien](MEDIA.de.md) und [Dateien](FILES.de.md) erklären die Indexierung und
unterstützten Ordner.

## Text und 2D in jedem unterstützten Browser verwenden

**Text und 2D verwenden** schließt die Grafikansicht. Erklärung und beschriftetes
Schema bleiben nutzbar. Bei einem persönlichen Panorama wird stattdessen das
begrenzte flache Bild angezeigt. **3D einschalten** öffnet die Grafikansicht
erneut, sofern der Browser WebGL 2 bereitstellen kann.

Wenn WebGL 2 fehlt oder das Gerät die Grenzen des Betrachters nicht erfüllen
kann, zeigt OfflineWerk automatisch Text und 2D. Es wechselt nicht unbemerkt auf
einen anderen heruntergeladenen Renderer. Die mitgelieferten Schemata bleiben
ohne Datenplatte lesbar; deine eigenen Fotos benötigen diese Platte weiterhin.

Ein Grafiktreiber kann seinen Grafikkontext verlieren, etwa während eines
Geräte-Resets. OfflineWerk beendet das Zeichnen und zeigt Text und 2D. Wenn der
Browser den Kontext wiederherstellt, kehrt die aktuelle Betrachtungsansicht
zurück. Nutze bei wiederholten Fehlern Text und 2D oder versuche bewusst erneut
**3D einschalten**. Der Betrachter startet den Browser nicht neu und ändert keine
Treibereinstellungen.

## Leistung und Verfügbarkeit

Die Voreinstellungen berücksichtigen sparsame Laptops und Einplatinenrechner:
eine aktive Ansicht, keine Schatten oder Kantenglättung, höchstens 30 angeforderte
Bilder pro Sekunde während der Bedienung und ein Pixelverhältnis von 1. Die
Zeichenfläche ist auf 921.600 Pixel und 1.280 Pixel je Seite begrenzt. Pro Bild
gelten höchstens 64 Zeichenaufrufe und 30.000 Dreiecke; ein Panorama verwendet
höchstens eine Textur mit 2.097.152 Pixeln.

Dies sind durchgesetzte Softwaregrenzen, keine Garantie für eine bestimmte
Bildrate oder Akkulaufzeit. **Lokale Darstellung** zeigt die aktuellen
Zeichenzähler. Ein Browsertest mit Softwaregrafik prüfte lokales Zeichnen,
Tastatursteuerung, englische/deutsche Beschriftungen, Mobilansicht, tatsächlichen
Kontextverlust und Wiederherstellung, Ressourcenfreigabe, begrenzte Panoramen
und die Alternative ohne WebGL. Dabei gab es keine externen Anfragen. Physische
ThinkPad-/Pi-Grafik, Treiberstabilität, Energieverbrauch und ein Kaltstart ohne
Netz benötigen weiterhin die Abnahme auf dem Zielgerät.

Der Betrachter enthält Three.js in der festen Version 0.180.0 unter der
MIT-Lizenz. Lizenz und Herkunftsnachweise der Dateien gehören zur installierten
Laufzeit. Änderungen am Betrachter folgen dem OfflineWerk-Aktualisierungsweg
für Anwendungen; beim Öffnen einer Szene wird nicht im Internet nach einer
neuen Grafikbibliothek gesucht. Die Schemata sind eigens erstellte
OfflineWerk-Darstellungen ohne externe medizinische oder technische Freigabe.

Die Dokumentation des Originalprojekts erläutert ergänzend
[WebGL-2-Voraussetzungen](https://threejs.org/docs/pages/WebGLRenderer),
[Zeichnen bei Bedarf](https://threejs.org/manual/pages/rendering-on-demand.html)
und [Freigabe von Grafikressourcen](https://threejs.org/manual/pages/cleanup.html).
Diese Links sind optionale Online-Quellen; die Hinweise auf dieser Seite und
der mitgelieferte Betrachter sind offline nutzbar.
