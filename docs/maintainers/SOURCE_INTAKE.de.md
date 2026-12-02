# Annahme korrespondierender Quellen

[English](SOURCE_INTAKE.md) | Deutsch

Ein Vorschau-Image kann gebaut werden, bevor alle externen Quellarchive gesammelt wurden; die öffentliche Freigabe bleibt jedoch gesperrt. `metadata/source-closure.json` hält den tatsächlichen Stand fest. Eine Projekt-URL, ein Quelltag oder ein erfolgreicher Binärdownload ist kein bereitgestelltes Quellarchiv.

## Was bereits gesammelt wird

Der Komponentenbuilder erzeugt das genaue `offlinewerk-components-source.tar.xz` für alle 17 Pakete, mit Dateihashes, Quellversion und Hash des Quellbaums. Der Imageexport prüft jede installierte Komponente gegen diesen Nachweis und kopiert das tatsächliche Archiv.

Die APT-Sammlung lädt die genauen Quellpaketversionen zu den installierten Debian-/Raspberry-Pi-Paketen und bewahrt deren Copyright-Hinweise auf. Nur ausdrücklich deklarierte OfflineWerk-Binärpakete werden von der APT-Sammlung ausgenommen; dafür ist ihr genauer eigener Quellnachweis erforderlich. Ein unbekanntes Paket kann diese Ausnahme nicht mit einem `offlinewerk-`-Präfix beanspruchen.

Die enthaltenen Three.js-Dateien behalten Herstellerlizenz und Herkunftsnachweis. Das vollständige festgelegte Herstellerarchiv wird zusätzlich bei der Quellannahme verlangt.

## Externe Quellen vorbereiten

Nachdem ein tatsächlicher Vorschaubau den verifizierten CoMaps-Installationsnachweis erzeugt hat, lege in einem getrennten Quelleingabeverzeichnis einen Entwurf an:

```bash
mkdir -p /srv/offlinewerk/runtime-sources
python3 scripts/runtime-source-bundle.py template \
  --runtime-receipt /srv/offlinewerk/preview/metadata/comaps-installed.json \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --output /srv/offlinewerk/runtime-sources/receipt.json
python3 scripts/runtime-source-bundle.py fetch-three \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --output /srv/offlinewerk/runtime-sources/three-0.180.0.tgz
```

Der Download akzeptiert ausschließlich die versionierte npm-Archiv-URL und deren SHA-256-Festlegung. Seine Ausgabe liefert die geprüfte Bytelänge für den Entwurf. Ein Quelldownload gilt weder als Laufzeit- noch als Hardwaretest.

Sammle für **jede** App-/Runtime-Ref und den genauen OSTree-Commit unter `runtime_sources` die korrespondierenden Quellarchive, Herstellerlizenzhinweise und Bauanleitungen. Nutze das festgelegte CoMaps-Baumanifest/Source-Lock und die genauen Bauangaben der Runtime-Hersteller; bewahre erforderliche Patches, Eingaben für generierte Quellen und sonstiges nach den jeweiligen Lizenzen benötigtes Material auf. Erfasse HTTPS-Quelladressen als Herkunft. Dies verlangt eine inhaltliche Prüfung: Ein passender Dateiname oder deklarierter Commit belegt noch keine ausreichenden korrespondierenden Quellen.

Alle bereitgestellten Dateien liegen unmittelbar im Quelleingabeverzeichnis und verwenden einfache Dateinamen. Jeder Eintrag unter `archives`, `licenses` und `build_instructions` besitzt diese Form:

```json
{"file":"actual-source.tar.xz","sha256":"<actual SHA-256>","bytes":12345}
```

Ersetze Beispielhash und Bytelänge durch tatsächliche Werte. Archive müssen nichtleere lesbare tar-/ZIP-Dateien sein; Lizenzhinweise und Bauanleitungen lesbarer UTF-8-Text. Ein Archiv kann ausdrücklich mehreren Refs zugeordnet werden, wenn die Prüfung diese Abdeckung belegt. Nichts wird ausgeführt oder in das System entpackt.

Ergänze `archive.bytes` für das festgelegte Three.js aus dem Downloadergebnis und ändere den `status` des Entwurfs in `ready-for-review`. Behalte `semantic_review_required: true`. Der ursprüngliche Entwurf enthält leere Quellenlisten und kann nicht bestehen.

## Prüfen und einbinden

```bash
python3 scripts/runtime-source-bundle.py verify \
  --runtime-receipt /srv/offlinewerk/preview/metadata/comaps-installed.json \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --receipt /srv/offlinewerk/runtime-sources/receipt.json \
  --source-dir /srv/offlinewerk/runtime-sources

sudo python3 scripts/build-distribution.py --target pc-amd64 \
  --workdir /srv/offlinewerk/rebuild-work \
  --output /srv/offlinewerk/rebuild-download \
  --runtime-sources /srv/offlinewerk/runtime-sources
```

Beide Bauziele müssen neu oder leer sein. Die bereitgestellten Quellen müssen zum tatsächlichen Installationsnachweis dieses Builds einschließlich Architektur passen. Der Exporter prüft Bytelängen und Hashes beim Kopieren erneut, nimmt Quellarchive/Lizenzhinweise/Bauanleitungen unter `sources/runtime/` auf und bindet Annahmenachweis und Prüfbericht in die Metadaten ein.

Baue und prüfe für Docker zuerst den passenden nativen Builder und binde anschließend die Quelleingaben beim Start seines Controllers schreibgeschützt ein:

```bash
docker compose -f docker-compose.build.yml run --rm --no-deps \
  --volume /srv/offlinewerk/runtime-sources:/runtime-sources:ro \
  builder build --runtime-sources /runtime-sources
```

Verwende für einen Pi-Build die vorhandene Ziel-/Plattformkonfiguration; ein amd64-Quellnachweis deckt keine arm64-Runtime-Commits ab. Der Controller übergibt die ausdrückliche Eingabe an denselben Distributionsexporter.

Ohne diese Eingaben bleibt die Quellabdeckung `incomplete`, mit den Sperrgründen `comaps-flatpak-sources` und `three-corresponding-source`. Erfolgreiche Annahme setzt die Byte-/Identitätsabdeckung auf `complete`; sie ersetzt keine unabhängige Prüfung korrespondierender Quellen, Lizenzen und Bauanleitungen.

## Grenze der öffentlichen Freigabe

Der Exporter setzt stets `public_release_ready: false`. Der Prüfer für Freigabenachweise verlangt zusätzlich vertrauenswürdige Prüfersignaturen und tatsächliche Zielgerätenachweise, gebunden an die genauen Bytes des fertigen Bündels. Unvollständige Quellabdeckung sperrt dieses Gate auch dann, wenn die Bescheinigungen ansonsten gültig sind. Vorlagen, Quelltest-Fixtures, reine Browsertests und Imageformatprüfungen können keine tatsächliche Hardwareabnahme erfüllen.

Ein Neubau oder eine Änderung des Freigabebündels verändert seine Nachweisbindung. Halte finales Image, Komponenten, Quellartefakte, Metadaten und Belege während der Prüfung unverändert. Siehe [Komponentenpakete](COMPONENT_PACKAGES.de.md) und die mit dem Projekt gelieferte Maintainer-Anleitung für Freigabenachweise.
