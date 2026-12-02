# Content and first-aid expansion plan

English | [Deutsch](CONTENT_PLAN.de.md)

**Status: proposal, not an implemented or clinically approved capability.**
Research reviewed on **1 December 2026**. The dates and permissions below describe
the sources inspected for this plan; they are not publisher agreements or proof
that a content package is ready to ship. No medical professional has approved
this document or the proposed workflows. No anatomy payload has been imported,
and no performance or accessibility acceptance test has been completed.

This plan defines content applications for OfflineWerk: first aid, preparedness,
outdoor knowledge, repairs and related practical reference material. It contains
no treatment procedures, hazardous construction instructions or dosing advice.
Implementation, content acquisition and public redistribution require the gates
specified below. The priorities, architecture and review process are design
recommendations; cited statements about external providers are research findings.

Related plans: [platform architecture and delivery](PLATFORM_PLAN.md) and
[cloud connectors and offline copies](CLOUD_PLAN.md).

## 1. Product scope and delivery principles

The initial audience is ordinary households preparing for interrupted internet,
power or services, including families using an older ThinkPad or a supported
Raspberry Pi. Outdoor learning is useful, but a household preparedness library
should not be displaced by spectacular survival material.

Each application should offer three clearly labelled kinds of material:

- **Reviewed guidance:** deliberately selected, versioned and approved for a
  stated audience, language and region.
- **Reference library:** original manuals and background publications, with
  their intended readership and limitations visible.
- **Personal or community material:** user imports and unreviewed contributions,
  clearly separated from reviewed emergency guidance.

An official publisher is evidence of provenance, not proof that every document
is appropriate for every user. A clinician's manual, historical field handbook
or local instruction must retain that context. Search results should display
review status, source date and audience before opening the item. Download date
must never be presented as the date of medical or scientific verification.

Packages should be useful without accounts, analytics, external fonts, online
media or a remote search service. Printable summaries and ordinary document
formats provide an additional access route. Neither offline storage nor an
unchanging operating system guarantees that guidance remains current.

## 2. Prioritized practical curriculum

P0 is the first proposed release scope, P1 follows after its acceptance, and P2
is optional expansion. These priorities describe a development sequence, not a
ranking of people or individual emergencies.

| Priority and application | Planned curriculum | Suitable interaction and boundary |
|---|---|---|
| P0 — First aid | Recognizing urgent situations, organizing help, injuries, sudden illness, environmental emergencies and psychological first aid | Reviewed short views and a separate learning area; no diagnosis from a body image |
| P0 — Water, hygiene and sanitation | Storage and supply planning, water-quality risks, limits of treatment methods, hand hygiene, interrupted sanitation, waste and household cleanliness | Checklists, labelled diagrams and explanatory comparisons; technical publications remain a separate reference tier |
| P0 — Food and household supplies | Stock rotation, dietary needs, disrupted refrigeration, food contamination, safe preparation and household inventory | Local inventory, dates and printable lists; no automated declaration that an item is safe to eat |
| P0 — Shelter and weather | Suitable shelter by hazard, evacuation versus remaining in place, cold, heat, wet conditions, accessibility and household meeting arrangements | Scenario cards, packing lists and maps; no claim that a mapped building is currently safe or open |
| P0 — Energy, warmth and fire safety | Power budgets, lighting, battery care, equipment documentation, carbon-monoxide risks, fire prevention and escape planning | Simple calculators and equipment-specific manuals; no improvised mains wiring or unverified heating instructions |
| P0 — Communication, documents and family | Offline contacts, meeting points, document copies, trusted information, children, dependants, disability needs and pets | Private local plans and printable cards; the application must not imply it can place a call or receive live warnings |
| P1 — Outdoor skills, fire and temporary shelter | Weather awareness, route preparation, legal and environmental constraints, equipment selection, shelter principles and controlled practical training | Reviewed illustrations and short demonstrations where licensed; region-specific restrictions retain their date and cannot be guaranteed current offline |
| P1 — Navigation | Understanding map coverage, positioning limits, route planning, interpreting terrain and orientation without a network | Integration with downloaded maps and saved routes; no automatic assurance of access, passability or rescue availability |
| P1 — Repair and maintenance | Clothing, bicycles, tools, domestic equipment and selected water or energy equipment | Exploded views, part lists and model-specific manuals; activities requiring professional competence are identified |
| P1 — Nature and wildlife | Local ecology, hazards, observing animals and plants, seasonal information and responsible conduct | Regional field guides and identification comparisons; uncertain identification must not become an edibility or treatment recommendation |
| P2 — Longer-term practical knowledge | Gardening, preservation, basic craft, community organization and selected engineering references | Curated courses and reference collections; specialist topics receive their own reviewers and prerequisites |

The German [BBK preparedness programme](https://www.bbk.bund.de/DE/Warnung-Vorsorge/Vorsorge/vorsorge_node.html)
is a useful subject framework: it explicitly covers protection, health and
hygiene, fire safety, power outages and natural hazards. Its current materials
include several languages, easy-language resources and downloadable German Sign
Language videos. This availability does not establish redistribution permission.

For source selection, CDC provides specific material on
[emergency water](https://www.cdc.gov/water-emergency/about/index.html),
[food after an emergency](https://www.cdc.gov/food-safety/foods/keep-food-safe-after-emergency.html)
and [power-outage hazards](https://www.cdc.gov/natural-disasters/response/what-to-do-protect-yourself-during-a-power-outage.html).
The [WHO drinking-water compendium of 2025](https://www.who.int/publications/i/item/9789240113992)
addresses engineers, planners and practitioners; it belongs in the technical
reference tier rather than being presented as a short household tutorial.

## 3. First-aid curriculum and audience boundaries

Use the [ERC Guidelines 2025](https://www.erc.edu/science-research/guidelines/guidelines-2025/)
as the European resuscitation reference and the
[IFRC Guidelines 2025](https://www.ifrc.org/sites/default/files/2026-03/IFRC%20International%20First%20Aid%2C%20Resuscitation%20and%20Education%20Guidelines%202025.pdf)
as a wider programme-design reference. IFRC addresses programme designers and
trainers; its guidelines are a foundation for educational products, not a
ready-made replacement for a layperson's manual.

The proposed curriculum has eight modules: preparation and personal safety;
recognition and communication; responsiveness and breathing; resuscitation and
AED learning; bleeding and other injuries; sudden illness; environmental
emergencies; and psychological first aid. Content selection, wording and
sequencing remain subject to clinical and educational review.

Adult, child and infant material must be explicitly distinguished. Pregnancy,
older adults, disability, communication barriers and relevant local conditions
require reviewed adaptations or clearly stated coverage gaps. Emergency
childbirth, medicines, poisoning and other specialist material must not acquire
procedural detail merely because a source publication contains it.

Psychological first aid should cover supportive communication, practical needs,
privacy, personal limits and access to help. It must not be presented as
psychotherapy or automated mental-health diagnosis. Real emergency guidance
must not be generated by an open-ended chatbot.

Practical training remains part of the learning plan. The
[DRK course programme](https://www.drk.de/hilfe-in-deutschland/kurse-im-ueberblick/rotkreuzkurs-erste-hilfe/)
includes practical instruction; the
[DRK Krefeld online-guide description](https://www.drk-krefeld.de/angebote/erste-hilfe.html)
explicitly distinguishes its reference guide from a first-aid course. OfflineWerk
must not issue a recognized qualification or imply course equivalence.

The [WHO-ICRC Basic Emergency Care programme](https://www.who.int/publications/i/item/9789241513081)
targets first-contact healthcare providers. It is a possible separate professional
reference collection, not the default public curriculum. The provider also lists
updated teaching material, illustrating why a downloaded original manual alone
does not establish that the whole programme is current.

## 4. Emergency access, learning and accessibility

The proposed **emergency view** should open directly into short, reviewed
information. A user must not pass a quiz, account screen, onboarding sequence or
3D loading screen first. Regional emergency-contact information and a clear way
back to the overview remain visible. OfflineWerk must distinguish displaying a
number from actually making a call, and never assume a working telephone network.

Use large controls, predictable navigation, plain language and one focused view
at a time. Text and static illustrations must contain the essential information;
audio and video are optional alternatives. An uncertain answer should not force
the user into a falsely precise category. The clinical reviewers must approve
every branch, exception and exit of any interactive flow.

The **learning view** can provide explanations, source notes, demonstrations,
practice questions and revision reminders. It should make visible which skills
need supervised practice. Saved progress belongs to the individual application,
and does not certify competence. Avoid competition, rewards or distracting
animations in the emergency view.

A front/back 2D body diagram and a keyboard-accessible topic list are the baseline
for body-region navigation. The same topics must remain available when images,
WebGL, sound or a pointing device are unavailable. Optional 3D should support
orientation, labels and layers in learning mode, with reduced-motion and static
alternatives.

Use [WCAG 2.2](https://www.w3.org/TR/wcag/) AA as the proposed acceptance target.
Test text alternatives, contrast, focus, keyboard interaction, zoom, subtitles,
transcripts and understandable labels. Conformance is not claimed until tested;
not all users' needs are captured by a checklist. Include representative users
and actual low-performance devices in acceptance work.

## 5. Anatomy assets and the limits of 3D

**BodyParts3D is the preferred first candidate.** Its official
[license page](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html) states
CC BY 4.0. A [notice dated 26 November 2026](https://dbarchive.biosciencedbc.jp/update_histories/180)
explicitly confirms that this license supersedes obsolete BY-SA-2.1-Japan
comments in some OBJ files. Preserve that notice as part of the rights evidence.

The official [download inventory](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html)
lists OBJ archives of approximately 62 MB with 1,258 entries and 136 MB with
2,234 entries. These are provider figures, not measurements made for OfflineWerk.
The [database description](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/desc.html)
describes an adult male reference body. It does not establish valid pediatric,
pregnancy-specific or patient-specific geometry. Recent licensing clarification
does not mean the underlying anatomy was newly produced.

Select only necessary structures, preserve source identifiers and create reviewed
GLB derivatives during a reproducible content build. Record transformations and
attribution under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Published download hashes, selected release identity and actual device budgets
remain to be established; do not invent them.

The [HuBMAP Human Reference Atlas library](https://humanatlas.io/3d-reference-library)
and its [source repository](https://github.com/hubmapconsortium/ccf-3d-reference-object-library)
are useful supplementary candidates for GLB organs, including male and female
variants. The [HuBMAP FAQ](https://docs.hubmapconsortium.org/faq.html) distinguishes
CC-BY-4.0 reference data from software licenses. Select and record each object's
version and provenance; a viewer's code needs its own license review.

**Do not approve Z-Anatomy as a blanket bundle yet.** The official
[model attribution file](https://github.com/Z-Anatomy/Models-of-human-anatomy/blob/master/License.txt)
lists noncommercial inner-ear and kidney models among materials described as
references or included/adapted assets, alongside its broader BY-SA-4.0 declaration.
Their exact inclusion and applicable permissions remain unresolved. The
[Unity project](https://github.com/Z-Anatomy/Unity-app_Z-Anatomy)
also references separate licensing material. Reconcile included components before
adoption; this is an unresolved question, not a conclusion that adoption is
impossible.

An anatomical model is not a validated first-aid animation. Motion, contact
points, camera position, body diversity and explanatory wording require separate
authorship and review. Prefer accurate static illustrations over an impressive
but misleading animation. Benchmark selected assets on both target platforms;
do not infer suitability from archive size alone.

## 6. Source rights and acquisition decisions

The following register records research findings as of the review date. A link,
free download, open-access label or permission for an individual participant does
not itself authorize redistribution in a public image. Software licenses also do
not automatically cover bundled photographs, text, translations or models.

| Provider | Observed terms | Proposed adoption decision |
|---|---|---|
| [ERC Download Centre](https://www.erc.edu/download-centre) | Free educational use is stated; commercial use requires agreement | Use as a scientific reference; establish rights for the exact reproduced assets and adaptations |
| IFRC 2025 PDF linked above | Noncommercial copying with acknowledgment is allowed; the [library record](https://ifrc.soutron.net/public/catalogue/en-GB/RecordView/Index/32924) is more restrictive | Preserve the publication-specific notice; resolve translation, adaptation and distribution scope before packaging |
| [DRK handbook, 2025 edition](https://www.drk-intern.de/fileadmin/Bilder_und_Videos/Marketingforen/DRKS-Verlag/Bilder_und_Dokumente/HB/KV_Berlin_Schoeneberg.pdf) | Participant download permission coexists with restrictions on copying, translation and distribution | No public bundle without the required permission; personal access is not a project license |
| [WHO copyright policy](https://www.who.int/about/policies/publishing/copyright) | Many publications use CC BY-NC-SA 3.0 IGO, with exceptions and third-party material | Check each publication, attribution, adaptation notice and commercial scope |
| [BBK imprint](https://www.bbk.bund.de/DE/Service/Impressum/impressum.html) | Website text and images generally require permission for reproduction or distribution | Find a specific applicable grant or obtain permission; do not assume public-authority status means unrestricted reuse |
| [CDC agency-material policy](https://www.cdc.gov/other/agencymaterials.html) | Much content is reusable, with attribution, nonendorsement requirements and exceptions, including third-party and international rights | Inspect each selected asset and preserve its applicable rights statement |
| [iFixit licensing](https://about.ifixit.com/Info/Licensing) | Content uses CC BY-NC-SA 3.0; commercial permission is separate | An optional repair collection needs a compatible distribution model or explicit permission |

WHO's [open-access policy](https://www.who.int/about/policies/publishing/open-access)
does not retroactively relicense all older publications. Do not copy the license
of a newer document onto an earlier manual. Likewise, a translation or an
interactive adaptation may need rights beyond unchanged reproduction.

Prefer material that can be legally redistributed and adapted under the intended
public distribution model. Keep restricted reference acquisitions separately
identified. A user-initiated download is not a workaround for missing permission.
No agreement, publisher partnership or commercial clearance has been obtained.

## 7. Independent application data and strict HDD storage

Every content application should have an independent SQLite state database and
versioned, read-only curated packs. Proposed app IDs include `first-aid`,
`survival`, `field-nature`, `repair` and `navigation-learning`. These are planned
identifiers, not existing interfaces.

Under the registered HDD, a proposed layout is
`apps/<app-id>/state/state.sqlite` for bookmarks, progress and settings, and
`apps/<app-id>/packs/<pack-id>/<version>/` for immutable content. A pack may
contain its own read-only `content.sqlite`, documents, images and media.
Downloaded media, derived indexes, thumbnails, temporary extraction and rollback
generations also belong on that HDD. Runtime binaries remain on the system disk.

Track `app_version`, `db_schema_version`, `pack_version` and
`content_schema_version` separately. Declare compatible reader versions before
activation. Back up state before migrations; runtime rollback must account for
state-schema compatibility. One application's update must not rewrite another's
database. A shared dashboard or search index should use supported read interfaces
and rebuildable indexes, not take ownership of application state.

Personal notes, inventories and health-related preferences must remain outside
signed curated packs. They need a separate backup and privacy policy. Community
imports receive their own namespace and cannot become authoritative simply by
appearing in search or being copied to a reviewed pack's directory.

**Default: all content stays on the HDD.** If the drive is disconnected, report
unavailability accurately. Do not silently cache emergency content on the SSD.
An **optional minimal emergency core on the SSD** is a separately approved
exception requiring explicit user consent, a declared size and content scope,
clear update behaviour and a way to remove it. Only a selected reviewed core
would be eligible; personal records and large media remain on the HDD. Until
that option is approved and implemented, it must not be advertised as available.

## 8. Editorial lifecycle, language pairs and withdrawal

Each proposed pack manifest should record identity, edition, source URLs,
retrieval dates, exact file hashes and sizes, audience, region, languages,
license, attribution, adaptation history and compatibility requirements.
Archive the applicable source and rights evidence when permitted, preserving
upstream identity separately from OfflineWerk's derived artifact. Where source
archiving is not permitted, retain permitted metadata and evidence and record
the reproducibility limitation. Never invent upstream signatures or contracts.

Medical and other safety-relevant packs need named responsible reviewers,
review dates, review scope, unresolved issues and a next-review date. Require
appropriate medical and first-aid educational expertise; pediatric or specialist
content requires corresponding expertise. This plan names roles, not appointed
reviewers. Technical checks cannot supply those signatures.

English and German form a frozen release pair. Give translations stable content
IDs and an explicit shared revision. Review meaning, quantities, units, labels,
images and branching together. Machine translation can prepare a draft but
cannot approve it. For a new source revision, dependent translations require
fresh approval. The retained approved generation stays bound to its earlier
source snapshot and remains usable unless subject to a safety withdrawal.
Release the matching pair atomically, or keep the last approved pair and clearly
report that the update awaits translation review.

The updater may detect upstream changes and stage candidates independently of
application updates. It must not auto-promote a medical source revision. Verify
integrity, rights, compatibility and human approvals before activation. Ordinary
download failure preserves the active approved generation.

Distinguish a review deadline from a known harmful or invalid release. An overdue
review should be visible without automatically removing the only available
guidance. A signed withdrawal notice should identify affected packs, the reason,
replacement or safe fallback, and handling of existing installations. Withdrawn
content leaves the recommended path; retain audit evidence as permitted and
prevent rollback from reactivating a prohibited version. An offline device cannot
learn about a newly issued withdrawal until it receives an authenticated update.

## 9. Adoption and release gates

No package becomes a default recommendation merely because it downloads or
renders. Require a recorded decision for each gate:

1. **Purpose and audience:** define the supported use, users, regions, ages and
   exclusions. Assess patient-specific decision functions before implementation.
   [MDCG 2019-11 Rev. 1](https://health.ec.europa.eu/system/files/2025-06/mdcg_2019_11_en.pdf)
   discusses software qualification by intended purpose; offline execution is
   not a blanket exemption. Obtain an appropriate assessment, not an assumed
   legal conclusion from this plan.
2. **Rights and provenance:** approve exact assets, permissions, notices,
   redistribution scope, modifications and source evidence. Mixed-license
   components must be resolved individually.
3. **Content review:** obtain competent editorial and subject-matter approval,
   including every interactive branch, visual and translation. Separate
   authoritative references from community suggestions.
4. **Artifact integrity:** validate manifests, checksums, media formats,
   dependency closure and local links; reject remote dependencies and malformed
   packages. Retain the previous usable generation during failed updates.
5. **Application compatibility:** verify the declared reader and schema matrix,
   migration recovery, independent databases and rollback behaviour.
6. **Offline resilience:** test absent internet, absent HDD, interrupted updates,
   insufficient space, damaged media and unavailable optional renderers. Show
   truthful availability rather than a misleading green readiness indicator.
7. **Usability and accessibility:** test emergency-topic discovery, wrong-choice
   recovery, keyboard and screen-reader access, readable diagrams and media
   alternatives with representative users.
8. **Hardware and operating cost:** measure startup, memory, rendering and disk
   use on the X270 and supported Pi configurations. Set budgets from evidence.
9. **Operations and withdrawal:** assign maintainers, change monitoring,
   correction handling and review ownership; rehearse a defective-pack rollback
   and a safety withdrawal as different operations.

## 10. Delivery sequence and outstanding decisions

**Stage 1:** establish the source and rights register, application boundaries,
HDD-only storage and review responsibilities. Produce small prototype packs with
clearly nonclinical placeholder content to test packaging and access patterns.

**Stage 2:** develop and obtain review for P0 household material and a small
first-aid curriculum. Deliver text, 2D navigation, printing and essential
accessibility before adding heavy media. Demonstrate complete offline use and
update recovery on target hardware.

**Stage 3:** add approved audiovisual teaching, selected BodyParts3D structures
and P1 applications. Accept each feature only when it improves a stated learning
task and preserves the baseline access path.

**Stage 4:** expand specialist or regional libraries after their separate rights,
expertise and maintenance needs are funded and assigned.

Decisions still required include the intended medical scope, responsible human
reviewers, rights for selected publications, the optional SSD exception, chosen
anatomy release and transformations, practical performance budgets and a funded
review/withdrawal process. Research completeness and bilingual documentation are
planning deliverables; they do not establish clinical approval, publisher
permission, implementation or release readiness.
