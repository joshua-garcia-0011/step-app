# New Testament Lexicon Display Filter Mechanism

**Investigation date:** 2026-07-22  
**Codebase:** STEPBible (`stepbible/step`)  
**Question:** Why does raw Greek lexicon source contain Abbott-Smith (`@AS_Def`) meanings with apocryphal references, while the live NT lexicon UI does not show them?

---

## Verdict (short)

There is **no runtime filter that strips apocryphal references from AS meanings for NT display**.

The live app never displays `@AS_Def` at all.

1. **Root cause:** `@AS_Def` (Abbott-Smith) is present in raw `lexicon_greek.txt` but is **not mapped** in `definition.properties`, so Lucene indexing **silently drops** it at install time.
2. **What NT UI shows instead:** Mounce / Teknia fields (`@MounceShortDef`, `@ShortDef`, `@MounceMedDef`) as the Meaning panel, plus optional collapsed LSJ (`@FLsjDefs`).
3. **Why apocrypha disappears:** Apocryphal Tob/Sir/Wis/1Ma/… citations live almost entirely in `@AS_Def`. Mounce medium defs have essentially none. So swapping the display source (AS → Mounce) removes those descriptors without any apocrypha-specific scrubber.

**AS means Abbott-Smith**, not “Alternative Sense” / “Ancient Source”.

---

## End-to-end data flow

```
lexicon_greek.txt  (+ lexicon_hebrew.txt)
        │
        │  Loader.loadLexiconDefinitions()
        │  HeadwordLineBasedLoader parses @Field=\tvalue
        │  EntityIndexWriterImpl keeps ONLY fields mapped in definition.properties
        ▼
Lucene "definition" index
        │
        ├─ REST GET /rest/module/getInfo/...     → VocabInfo (full sidebar, includeAllInfo=true)
        ├─ REST GET /rest/module/getQuickInfo/... → VocabInfo (hover popup, includeAllInfo=false)
        ├─ Static JSON /html/lexicon/{G####}.json  (built by getVocab.py from getInfo)
        └─ InterlinearProviderImpl (glosses on passage text)
                │
                ▼
UI: view_quick_lexicon.js / view_sidebar.js / step.util.js
```

Raw source path:

`step-core-data/src/main/resources/com/tyndalehouse/step/core/data/create/lexicon/lexicon_greek.txt`

Configured in `step-core/src/main/resources/step.core.properties`:

```
test.data.path.lexicon.definitions.greek=lexicon/lexicon_greek.txt
test.data.path.lexicon.definitions.hebrew=lexicon/lexicon_hebrew.txt
```

Loader:

```320:348:step-core/src/main/java/com/tyndalehouse/step/core/data/create/Loader.java
    int loadLexiconDefinitions() {
        ...
        HeadwordLineBasedLoader lexiconLoader = new HeadwordLineBasedLoader(writer,
                this.coreProperties.getProperty("test.data.path.lexicon.definitions.greek"));
        ...
```

---

## Mechanism 1 (primary): Field allowlist at Lucene index time

### What is mapped

File: `step-core/src/main/resources/com/tyndalehouse/step/core/data/definition.properties`

| Lucene field | Raw source tag(s) | Role in NT UI |
|---|---|---|
| `strongNumber` | `@dStrNo` | Lookup key (includes augment letter, e.g. `G0001G`) |
| `stepGloss` | `@StepGloss` | Short gloss |
| `briefDefinition` | `@BriefDef` | Brief meaning |
| `shortDefinition` | `@ShortDef` | Short meaning |
| `shortDefinitionMounce` | `@MounceShortDef` | Mounce short |
| `mediumDefinition` | `@MounceMedDef` \| `@BdbMedDef` | **Primary medium meaning** (Greek = Mounce, Hebrew = BDB) |
| `lsjDefinition` | `@FLsjDefs` | Collapsible longer def (LSJ; sometimes Abbott-Smith fallback text) |
| `popularity` / `popularityList` | `@StrFreq` / `@StrFreqList` | Occurrence counts |
| `SearchResultRange` | `@SearchResultRange` | Occurrence span display |
| `STEP_DetailLexicalTag` | `@STEP_DetailLexicalTag` | Related lexical-group JSON |
| `stopWord` | `@StopWord` | Exclude from related/search |
| language defs | `@es_*`, `@zh_*`, `@vi_*`, `@km_*` | Non-English gloss/defs |

### What is **not** mapped (and therefore never indexed)

| Raw field | Content | Indexed? |
|---|---|---|
| **`@AS_Def`** | Full Abbott-Smith definition (often with `[in LXX: … Tob … Sir …]` notes) | **No** |
| **`@AS_MT#`** | Abbott-Smith Masoretic Text cross-refs | **No** |
| `@MLsjDefs` | Alternate LSJ material | **No** |
| Various other STEP meta tags without `entity.fields.*` lines | — | **No** |

### Drop logic

Unmapped `@` fields are skipped silently:

```192:196:step-core/src/main/java/com/tyndalehouse/step/core/data/entities/impl/EntityIndexWriterImpl.java
        final List<FieldConfig> fieldConfigs = this.luceneFieldConfigurationByRaw.get(fieldName);
        if (fieldConfigs == null || fieldConfigs.size() == 0) {
            LOGGER.trace("Skipping field: [{}]", fieldName);
            return;
        }
```

**Parameters / toggles:** none. This is a compile-time / config allowlist. There is no `showAS`, `includeApocrypha`, or similar flag.

**This is the mechanism that explains “raw has AS apocrypha, UI does not.”**

---

## Mechanism 2: NT UI Meaning panel uses Mounce / Teknia, not AS

File: `step-web/src/main/webapp/js/backbone/views/view_sidebar.js` (`_createWordPanel`)

Meaning assembly order for English lexicon:

1. `shortDefMounce` (`@MounceShortDef`)
2. `shortDef` (`@ShortDef`), if not duplicate
3. `mediumDef` (`@MounceMedDef` for Greek)
4. Attribution tooltip for NT: **"based on Teknia Greek"**
5. Optional collapsed `lsjDefs` labeled Liddell-Scott-Jones (`@FLsjDefs`)

```924:974:step-web/src/main/webapp/js/backbone/views/view_sidebar.js
            if (typeof mainWord.shortDefMounce === "string" ...
            ...
            if (typeof mainWord.mediumDef === "string" ...
            ...
                else if (isOTorNT === "NT")
                    message = "based on Teknia Greek";
            ...
            if (mainWord.lsjDefs) {
                ... style="display:none" ... mainWord.lsjDefs ...
```

DTO mapping (`VocabInfo`) also has **no AS field** — only `shortDef`, `shortDefMounce`, `mediumDef`, `lsjDefs`, etc.:

```65:119:step-web/src/main/java/com/tyndalehouse/step/models/info/VocabInfo.java
        this.shortDef = d.get("shortDefinition");
        this.shortDefMounce = d.get("shortDefinitionMounce");
        ...
        this.mediumDef = d.get("mediumDefinition");
        ...
        if (includeAllInfo) {
            this.lsjDefs = d.get("lsjDefinition");
```

Static JSON keys (`step.util.js` `vocabKeys`) likewise omit any AS field:

`shortDef`, `mediumDef`, `lsjDefs`, `shortDefMounce`, `briefDef`, …

Quick lexicon popup (`view_quick_lexicon.js`) renders `mediumDef` / language defs only — never AS.

---

## Empirical evidence from raw Greek lexicon

Source file counts (approx., scanned 2026-07-22):

| Field | Total entries | Entries with apocryphal book tokens\* |
|---|---|---|
| `@AS_Def` | **5,827** | **~1,357** |
| `@MounceMedDef` | (Greek entries) | **~12** |
| `@FLsjDefs` | (Greek entries) | **~767** (mostly classical / LXX notes in LSJ, not full AS LXX lists) |

\*Tokens matched: Tob, Jdt, Wis, Sir, Bar, 1Ma–4Ma, 1Es, 2Es, Bel, Sus, PrAzar, EpJer, AddEsth, PrMan.

### Concrete example: `G0015` (ἀγαθοποιέω)

**Mounce (what UI shows as Meaning):**

> to do good, to do right … do well; to do what is morally correct … (1Pet. 2:15, 20)

**Abbott-Smith `@AS_Def` (in raw file only; never indexed):**

> … [in LXX: Num.10:32, Jdg.17:13 A, Zep.1:12 … **Tob.12:13** B, **1Ma.11:33**, **2Ma.1:2** * ;] …

**Further AS-only apocrypha examples:**

| Strong | AS apocrypha | Mounce shown instead |
|---|---|---|
| G0017 | Sir.42:14 | “doing good / a well-doer” (1Pet. 2:14) |
| G0022 | 4Ma.16:9 | “unmarried” (1Cor. 7) |
| G0023 | Wis.5:22; 12:27, Bel, 4Ma.4:21 | “to be indignant” (Mk/Lk) |

So the “filter” is **source selection**, not string scrubbing of Tob/Sir/etc. out of AS text.

---

## Mechanism 3: `includeAllInfo` gates LSJ (secondary)

| Endpoint | Controller | `includeAllInfo` | Effect |
|---|---|---|---|
| `/rest/module/getInfo/...` | `ModuleController.getInfo` | `true` | Includes `lsjDefs`, related words, detail lexical tags, search range |
| `/rest/module/getQuickInfo/...` | `ModuleController.getQuickInfo` | `false` | Omits `lsjDefs` entirely |

Even when LSJ is returned to the full sidebar, it starts **collapsed** (`display:none`).

Some `@FLsjDefs` values say `(From Abbott-Smith. LSJ has no entry)` — those are **copied into `@FLsjDefs` in the source**, not read from `@AS_Def` at runtime. Only a tiny subset of those fallbacks keep Tob/Sir-style refs.

---

## REST / UI parameters that dictate *which* lexicon entry is shown

These parameters select the Strong document and language presentation. **None of them filter apocryphal text inside a definition.**

### Request shape

```
GET /rest/module/getInfo/{version}/{reference}/{vocabIdentifiers}/{morphIdentifiers}/{userLanguage}?lang={lang}
GET /rest/module/getQuickInfo/{version}/{reference}/{vocabIdentifiers}/{morphIdentifiers}/{userLanguage}?lang={lang}
GET /html/lexicon/{G####}.json
```

Defined in `step-web/.../js/step_constants.js` as `MODULE_GET_INFO` / `MODULE_GET_QUICK_INFO`.

| Parameter | Typical values | Effect on lexicon content |
|---|---|---|
| `vocabIdentifiers` | `G0025`, `G0007H`, `strong:G25`, multi | **Primary key** — which Lucene definition doc(s) |
| Strong augment suffix | `A`…`Z` (esp. `A`, `G`, `H`) | Distinct senses / docs |
| `userLanguage` / `lang` | `en`, `es`, `zh`, `zh_tw`, `vi`, `km` | Which language gloss/def fields kept |
| `version` | `ESV`, `SBLG_TH`, `LXX`, … | Context for UI / freq / JSON default augment; **not used to filter definition text server-side** |
| `reference` | `John.3.16`, `Matt.1.1` | Client OT/NT labeling & frequency context; **not used to filter senses in `VocabularyServiceImpl`** |
| `morphIdentifiers` | Robinson / SB / TOS morph codes | Morphology panel only |
| `includeAllInfo` | hardcoded `true`/`false` per endpoint | Whether `lsjDefs` + related extras are attached |

Server Strong fallback: if miss, retry suffix **`A`** then **`G`** (`ModuleController` ~159–169 / 238–248).

Padding: `G1` → `G0001` in `VocabularyServiceImpl.getKeys` / `padStrongNumber`.

### Client click / hover collection

From `step.util.js` (`showDef`, handlers):

- DOM attrs: `strong`, `morph`, `var`
- Plus verse `reference`, Bible `version`, optional word-order suffix

Sidebar default model: `strong: 'H0001'` (`model_sidebar.js`).

---

## Mechanism 4: Augmented Strong = sense selection (not AS text filter)

Sense differentiation is **which Strong document** you load (`G1234` vs `G1234A` vs `G1234G`), not filtering lines inside one AS entry.

Sources:

- Raw `@dStrNo` keys in lexicon
- `augmented_strongs.txt` → `StrongAugmentationServiceImpl` maps verse ordinals → default augment
  - `@References=` + `G*` → NT Greek map
  - `@LXXRefs=` + `G*` → OT Greek / LXX map
  - `H*` → Hebrew OT map
- Static JSON `defaultDStrong` markers: `*` = normal default, `L` = LXX default

Client pick order (`getVocabMorphInfoFromJson` in `step.util.js`):

1. Exact augmented Strong match
2. Else entry marked `*`
3. Else `L` if version is LXX, or ABEN/ABGK with an OT passage
4. Else index `0`

This can change *which* Mounce/LSJ definition you see for a Greek word in LXX vs NT context. It does **not** read or filter `@AS_Def`.

---

## Mechanism 5: Testament / canon parameters (display & corpus scope only)

These affect labels, frequency scopes, and book pickers — **not** AS meaning text.

| Name | Location | Default / value | Role |
|---|---|---|---|
| `old_testament_range` | `InteractiveBundle.properties` | `Gen-Mal` | Protestant OT (excludes deuterocanon) |
| `new_testament_range` | same | `Mat-Rev` | NT range |
| `whole_bible_range` | same | `Gen-Rev` | 66-book Protestant Bible |
| JS book order | `search_selection.js` / `step.util.js` | indices 0–38 OT, 39–65 NT | `bookOrder > 38` ⇒ NT for sidebar attribution |
| `$testament` in `3_getWordFreq.pl` | prep tooling | OT→`reference=Gen-Mal`, NT→`Matt-Rev` | Builds `@StrFreqList` only |
| `DivisionName.BIBLE.contains(book)` | JSwordMetadata / ReferenceSuggestion | Gen–Rev vs other | Tags books as `BIBLE_BOOK` vs `APOCRYPHA` in pickers |
| `JSwordUtils.allNT` / `allOT` | Java HashSets | 27 NT / 39 OT OSIS ids | Module coverage classification (`N`/`O`/`B`) |

Sidebar OT vs NT attribution:

```250:255:step-web/src/main/webapp/js/backbone/views/view_sidebar.js
        // getTestamentAndPassagesOfTheReferences → hasOT?
        // OT → "based on abridged Brown-Driver-Briggs"
        // else NT → "based on Teknia Greek"
```

---

## Mechanism 6: Related-word / suggestion filters (not meaning text)

| Filter | Where | Effect |
|---|---|---|
| `stopWord == "true"` | `VocabularyServiceImpl` related words; `OriginalWordUtils` Greek/Hebrew suggestion filters | Hide from related / search suggestions |
| `popularity == "0"` | related words | Skip |
| Greek vs Hebrew Lucene prefix | `OriginalWordUtils` `G` / `H` filters | Suggestion language space only |
| `suppressHighlight` / `strongsNotToDisplay` | `step.util.js` / quick lexicon | Hide common particles (e.g. G3588) from multi-strong popup noise |
| Related already in `STEP_DetailLexicalTag` | `view_sidebar.js` `_relatedNosNotDisplayed` | Avoid duplicate related rows |

None of these strip Tob/Sir/etc. from definition strings.

---

## Mechanism 7: Apocrypha skip elsewhere (not lexicon)

`TranslationTipsServiceImpl` hard-skips tip lines starting with Wis/Sir/Bar/Tob/1Macc/… etc.

```38:44:step-core/src/main/java/com/tyndalehouse/step/core/service/impl/TranslationTipsServiceImpl.java
                    if (data.startsWith("Wis ") || data.startsWith("Sir ") || ...
                            data.startsWith("Tob ") || data.startsWith("Bel "))
                        continue;
```

**This is Translation Tips only**, not lexicon meanings. Documented here so it is not mistaken for the AS filter.

Lectionary “exclude deuterocanonicals” UI and book-picker APOCRYPHA sections are similarly unrelated to vocab definition rendering.

---

## Mechanisms investigated and **not** found

| Candidate | Result |
|---|---|
| Runtime regex stripping Tob/Sir/Wis/1Ma from lexicon defs | **None** |
| Flags `includeApocrypha` / `showApocrypha` / `excludeApocrypha` on vocab APIs | **Do not exist** |
| Server filter of senses whose `<ref>` verses are outside NT / Protestant canon | **None** — `<ref>` tags are linked, not validated for canon |
| Query-time drop of `@AS_Def` | N/A — field never indexed |
| Separate NT-only lexicon module that excludes AS | **No** — one Lucene `definition` entity; G vs H by Strong prefix |
| Prep scripts (`1_`…`6_` under `scripts_to_prep_lexicon_augmented_strong/`) scrubbing AS apocrypha | **They do not touch `@AS_Def`** (freq, detail tags, search ranges, aug-strong merge only) |
| TBESG naming in this repo | **Not found** |

---

## Exhaustive parameter cheat sheet

### Controls **which document / sense** is loaded

| Parameter | Values | Layer |
|---|---|---|
| `vocabIdentifiers` / Strong number | `G####` + optional augment letter | REST + Lucene key |
| Augment default `*` / `L` | JSON / aug-strong maps | Client + install data |
| `version` = LXX / ABEN / ABGK + OT passage | triggers `L` default | Client JSON pick |
| Suffix fallback `A` then `G` | controller retry | Server |

### Controls **which fields are returned / shown**

| Parameter / config | Values | Layer |
|---|---|---|
| `entity.fields.*` in `definition.properties` | allowlist of raw `@` tags | **Install-time index** ← AS excluded here |
| `includeAllInfo` | `true` (getInfo) / `false` (getQuickInfo) | REST → VocabInfo |
| `userLanguage` | `en`/`es`/`zh`/… | Field language pruning |
| Strong first letter `G` vs `H` | Greek vs Hebrew layout | UI |
| Passage `reference` book order | OT vs NT attribution label | UI only |
| `stopWord`, `popularity` | related/search filtering | Server |

### Controls **corpus labels / frequencies** (not AS text)

| Parameter | Values |
|---|---|
| `old_testament_range` | `Gen-Mal` |
| `new_testament_range` | `Mat-Rev` |
| `@StrFreqList` / `freqList` | per-version OT/NT counts |
| `@SearchResultRange` | occurrence span string |

---

## What to change if you want AS (with apocrypha) in the UI

Minimum wiring (not implemented today):

1. Add to `definition.properties`, e.g.  
   `entity.fields.asDefinition=@AS_Def,YES,NO`
2. Rebuild / reinstall Lucene `definition` index (`Loader.loadLexiconDefinitions`).
3. Add field to `VocabInfo` + `step.util.js` `vocabKeys` + `getVocab.py` static JSON packing.
4. Render in `view_sidebar.js` / `view_quick_lexicon.js` (and decide collapsed vs primary vs replace Mounce).

Until then, AS apocryphal descriptors cannot appear in the live product, regardless of NT/OT passage context.

---

## Key file index

| Concern | Path |
|---|---|
| Raw Greek lexicon (includes `@AS_Def`) | `step-core-data/.../lexicon/lexicon_greek.txt` |
| Field allowlist (AS omitted) | `step-core/.../data/definition.properties` |
| Skip unmapped fields | `step-core/.../EntityIndexWriterImpl.java` |
| Load Greek+Hebrew into Lucene | `step-core/.../create/Loader.java` |
| Vocab lookup / language prune / related filters | `step-core/.../VocabularyServiceImpl.java` |
| Augmented Strong maps | `step-core/.../StrongAugmentationServiceImpl.java` |
| REST getInfo / getQuickInfo | `step-web/.../ModuleController.java` |
| DTO | `step-web/.../VocabInfo.java` |
| Sidebar Meaning / LSJ UI | `step-web/.../view_sidebar.js` |
| Quick lexicon UI | `step-web/.../view_quick_lexicon.js` |
| Client params / JSON unpack / testament helpers | `step-web/.../js/step.util.js` |
| URL constants | `step-web/.../js/step_constants.js` |
| OT/NT ranges | `step-core/.../InteractiveBundle.properties` |
| Prep scripts (freq/range/tags; no AS scrub) | `step-tools/.../scripts_to_prep_lexicon_augmented_strong/` |
| Translation Tips apocrypha skip (unrelated) | `step-core/.../TranslationTipsServiceImpl.java` |

---

## Summary diagram

```
Raw @AS_Def ──(has Tob/Sir/Wis/1Ma…)──┐
                                       │
Raw @MounceMedDef ──(NT refs only)─────┼──► definition.properties allowlist
Raw @FLsjDefs ──(LSJ / rare AS copy)───┘              │
                                                      │ keeps Mounce + FLsj
                                                      │ DROPS @AS_Def
                                                      ▼
                                              Lucene definition
                                                      │
                          ┌───────────────────────────┼───────────────────────────┐
                          ▼                           ▼                           ▼
                   getQuickInfo                 getInfo                    /html/lexicon/*.json
                 includeAllInfo=false      includeAllInfo=true
                   mediumDef only         mediumDef + lsjDefs(collapsed)
                          │                           │
                          └─────────────┬─────────────┘
                                        ▼
                              NT Meaning UI = Teknia/Mounce
                              (apocryphal AS text never present)
```
