# Learn and practise with OfflineWerk

English | [Deutsch](INSTRUCTIONS.de.md)

The apps contain 13 practical guides for preparedness, outdoor activities and equipment, plus twelve European species profiles. Steps, supplies, questions, illustrations and references are available locally. The [fieldbook](FIELD_GUIDES.md) explains the features and limits of the illustrations.

## Install the guides on your data drive

1. Connect the registered data drive and prepare application data under
   **Data drive**. See [installation](INSTALL.md).
2. Open **Preparedness**, **Outdoors**, **Repair and energy** or the **European nature fieldbook** in the dashboard.
3. Select **Install bundled practice guides**. This copies the four supplied
   packs to your data drive. It needs no internet connection and downloads
   nothing.
4. Open a lesson. Select English or German using the dashboard language control.
   Both languages are included in each edition.

Installation is explicit. Opening a guide page does not install packs or create
replacement personal data on the system SSD. Installing the bundled guides
again preserves your records and an already installed newer edition.

## What you can practise

| Application | Included lessons |
| --- | --- |
| Preparedness | A household outage plan; contact cards and meeting points; an inventory with stock rotation; planning household drinking-water reserves. |
| Outdoors | Choosing a permitted shelter site; tent and low tarp setup; an overhand-knot table exercise; preparation, lighting and complete extinguishing of a small permitted campfire; route and return plans. |
| Repair and energy | Light and warmth without improvised combustion; safe exterior equipment inspection and service records; a small-device energy estimate using watts and watt-hours; inspecting a bag zipper. |
| European nature fieldbook | Twelve species profiles covering herbs, fruit, fungi and medicinal plants, with visible features and dangerous lookalikes. |

The 13 practical guides contain 78 steps. They are original learning material with
independent specialist review still pending. Completing a checklist records your
practice; it is not a qualification, a guarantee that a structure is safe, or
permission to light a fire at a particular place today.

Before each exercise, read **Before you practise** and the material list. Use
your equipment's own instructions. Keep knot practice on a table: it does not
authorize climbing, rescue, restraints, lifting or securing a critical load.

The fire lesson requires an explicitly permitted established fire ring,
suitable current conditions, responsible adult supervision and sufficient
extinguishing water before ignition. Unknown current restrictions or weather
mean that the exercise stays unlit. No indoor or tent combustion and no liquid
accelerants form part of the exercise. Its safety constraints refer to the
[National Park Service](https://www.nps.gov/articles/campfires.htm),
[Smokey Bear](https://smokeybear.com/campfire-safety) and
[CPSC generator and carbon-monoxide guidance](https://www.cpsc.gov/Safety-Education/Safety-Guides/Carbon-Monoxide-Home/Generators-and-Engine-Driven-Tools).

## Read, search and save your progress

Search within the current application using words from the lesson, such as
`tarp`, `contacts`, `battery` or their German equivalents. Search is local and
includes the practical text.

Open a lesson and work through its numbered steps. In learning mode you can
mark steps you practised, check the review items and answer the knowledge check.
The answer explanation appears immediately. Add observations in **Your personal
note**, then select **Save practice record**. Save before switching views or
languages; the page identifies unsaved changes.

Each edition has its own progress. Updating a guide starts a new practice
record for the new text. It preserves your previous notes. Open **Saved notes
and earlier practice records** on the application page to read them. Your
personal records are separate from immutable guide content, so they do not
change when a content pack is replaced.

If another view saved the same record first, OfflineWerk refuses to overwrite
it silently. Reload the current record and reconcile your note. A missing or
changed data drive stops reads and writes until the correct drive returns.

## Optional 3D illustrations

Where available, select **Show optional 3D illustration**. **Focus illustration**
moves the diagram to the relevant inspection step. The shelter and knot models
are schematic aids; they do not assess your real materials, installation,
weather or load. The body orientation model labels a schematic body and does
not provide diagnosis or treatment instructions.

These illustrations use the locally installed 3D viewer. No model or script is
loaded from an external website. If the viewer or graphics support is missing,
the complete text, checklists and notes remain usable. Close the illustration
or leave the view to release its graphics resources.

## First aid: learning and emergency information

**First aid** has separate **Learning** and **Emergency information** views.
No approved clinical pack is bundled. A clinical edition becomes usable only
after its exact content and language versions pass the required independent
clinical, editorial and translation approval checks. A statement inside a
downloaded file saying it was reviewed does not meet that requirement.

The emergency-information card remains available without the data drive. It
states that 112 is the emergency number throughout the European Union and
directs you to a working telephone and the emergency operator. Outside that
area, use the local emergency number. The PC cannot guarantee a call when
telephone networks are unavailable. The number and scope are based on the
[European Commission's 112 information](https://digital-strategy.ec.europa.eu/en/policies/112).

A future approved emergency lesson displays its full sequence directly; you do
not need to finish a quiz to reveal the next instruction. Schematics and your
own notes do not count as clinical approval. Keep the system clock correct so
review dates can be checked.

## Updates, withdrawn editions and sources

Guide packs can be updated through [component updates](COMPONENT_UPDATES.md)
independently of a complete distribution image. An active edition has a fixed
version and verified file hashes. Modified content is unavailable until a valid
edition is restored. A known withdrawn edition is blocked, even if its files
remain on the drive. A clinical edition with expired or revoked review evidence
is also blocked. Your personal notes remain accessible separately.

OfflineWerk can only enforce withdrawals that have reached the device. While
offline, it cannot discover a new withdrawal or confirm current weather, local
restrictions or third-party source changes. The guide shows its edition, source
check dates, review state and references so that you can judge those limits.

Open **Edition, sources and reuse rights** within a lesson for its full license
notice and references. The original supplied text is distributed under the MIT
license. Credits for the bundled historical plates and reference anatomy are listed in the [fieldbook](FIELD_GUIDES.md). External reference pages remain with their publishers;
their links need a connection if you choose to open them. All steps necessary
for the supplied exercise are already in the offline guide.

## Keep guides and notes together

Guide versions live below `apps/<app>/packs/` on the registered data drive.
Notes and progress live in the separate database
`apps/<app>/state/state.sqlite`. Back up the entire registered library to a
second device to preserve both. See [data-drive recovery](STORAGE_LIFECYCLE.md).

Automated checks use real local content generations, SQLite databases and
cryptographic signatures. They cover interrupted installation, changed bytes,
withdrawals, missing drives, preserved notes, bilingual search and independent
approval rejection. The review signatures in tests are generated test fixtures.
They are not real clinical approval, outdoor instruction certification or
hardware acceptance. Practise suitable exercises under safe conditions before
depending on your own equipment during an outage.
