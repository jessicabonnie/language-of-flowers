# Image and Text Data Sources for Species-Accurate Flower Generation

*Research compiled 2026-12-11. Scope: where to get species-labelled flower photos, botanical illustrations, and morphological text to fine-tune or condition a **local** (macOS / Apple Silicon) image-generation model, and how to combine them.*

> **Verification legend.** Items marked **[verified]** were checked against the source or its API during this research. Items marked **[unverified]** come from secondary sources or memory and should be checked before you rely on them, especially anything about licensing. None of this is legal advice. Whether training a model on CC-licensed images is allowed, and on what terms, is unsettled law in most places.

---

## TL;DR

1. **Primary photo source: the iNaturalist Open Data bucket on AWS S3**, filtered to CC0, CC-BY and (optionally) CC-BY-SA photos. It is free, needs no API key, gives per-photo licence and attribution, and has images up to 2048 px. **Big catch:** iNat's "research grade" excludes cultivated plants, and most floriography flowers (garden roses, carnations, tulips, peonies, chrysanthemums, camellias, hyacinths) exist mainly as cultivated observations. You will need the "casual / captive-cultivated" pool too, and you will have to verify species yourself (BioCLIP 2 can do this).
2. **Fill the gaps with Wikimedia Commons**, which has many photos of named cultivars, plus targeted photography of your own for rare Victorian staples such as mignonette, heliotrope and old garden roses.
3. **Public-domain botanical plates (BHL / Curtis's Botanical Magazine, Redouté via c82.net CC0, NYPL, Smithsonian CC0)** are excellent for a *separate* "Victorian botanical illustration" style LoRA, for structural reference, and for ControlNet line-art. They should not go into the photo-realism training set unless they carry a distinct caption tag.
4. **Text:** use Wikidata (CC0) for names and IDs, World Flora Online (backbone CC0, descriptions mostly CC-BY) and POWO (reported CC-BY) for morphology, USDA PLANTS text (not copyrighted), and Wikipedia (CC BY-SA). Turn the morphology into structured fields, then into captions. Don't paste copyrighted flora text (FNA/eFloras, RHS) into the training data.
5. **Base model licence matters as much as data licence.** Apache-2.0 bases that run and train on a Mac: **FLUX.2 [klein] 4B**, **Z-Image (Turbo)**, **Qwen-Image**, and FLUX.1 [schnell] (inference only). FLUX.1/FLUX.2 [dev] and klein 9B are under BFL's non-commercial licence.
6. **Start with measurement before training.** Generate zero-shot images of each species, score them automatically with BioCLIP 2, and only build LoRA data for the species the base model gets wrong. Recent papers (TaxaAdapter, NeurIPS 2026) report that FLUX.1-dev substantially underperforms on fine-grained species identity, so expect many of the less common species to need help.

---

## 1. Photo sources with species-level labels

### 1.1 iNaturalist (recommended primary source)

| Aspect | Detail |
|---|---|
| Access | **AWS Open Data bucket `s3://inaturalist-open-data/`** [verified]. Monthly snapshot of tab-separated, gzipped tables: `observations`, `photos`, `taxa`, `observers`, `projects`, `observations_projects`. Images at `photos/<photo_id>/<size>.<ext>`, with sizes `original` (max 2048 px), `large` (1024), `medium` (500), `small` (240), `thumb`, `square`. Download with `aws s3 cp --no-sign-request` or plain HTTPS from `inaturalist-open-data.s3.amazonaws.com`. |
| What's in the bucket | Only photos under open licences. The README names CC0, CC-BY and CC-BY-NC. All-rights-reserved photos are not in the bucket. Tables can drift out of sync with the images (deleted or moved photos). [verified] |
| Licences | Licences are **per photo**. The iNat default is **CC-BY-NC** [verified, iNat help]. An old iNat tally of about 350k photos found roughly 63% CC-BY-NC, 11% CC-BY and under 0.1% CC0 [secondary, old]. In practice, **only about 8–15% of research-grade observations have a CC0, CC-BY or CC-BY-SA photo** (see the species table in section 5, which comes from live API counts). |
| Attribution | Required format: "© [observer name or login], some rights reserved (CC-BY)". CC0: "[name], no rights reserved (CC0)". [verified] |
| Quality grades | **Research Grade requires a *wild* organism. Captive/cultivated observations are "Casual" and can never become Research Grade** [verified, iNat help]. iNat can also auto-mark an observation "not wild" when 80% or more of nearby observations of that genus are cultivated. |
| Implication for this project | Garden and florist flowers are under-represented in research grade. For example, the live counts show *Chrysanthemum × morifolium* with 90 research-grade vs 7,547 captive observations, *Camellia japonica* with 898 vs 18,129, *Tulipa gesneriana* with 1,125 vs 27,327, and *Hydrangea macrophylla* with 3,474 vs 41,534. The cultivated pool is large but has fewer identifications checking it. Some of it is ID'd only to genus, and **cultivar names are rarely recorded**. |
| Image quality | Variable: phone photos, mixed framing (whole plant, leaves, fruit, bud), cluttered backgrounds, some blur. Expect to keep perhaps 20–40% after filtering for clean bloom close-ups (an estimate, not a measured figure). Upside: real-world colour, natural lighting and variety. |
| API | `api.inaturalist.org/v1` is good for counts and discovery. Don't bulk-download images through the API or website. Use the S3 bucket, which exists for that purpose. (The API recommended-practices page returned 403 to our fetch, so we didn't confirm current rate limits. About 1 request/second is the commonly cited norm [unverified].) |

**iNat competition datasets (iNat2021 etc.)**: 2.7M training images across 10,000 species, of which **4,271 are plant species** (about 1.15M images), with a **maximum dimension of 500 px** [verified]. The terms say **"non-commercial research and educational purposes only"** and no redistribution of images [verified]. The resolution is too low for high-fidelity generation, and the licence is restrictive. **Not recommended** except for experiments.

### 1.2 GBIF (Global Biodiversity Information Facility)

- An aggregator: it **does not host originals** and links out to publishers (iNat, Pl@ntNet, herbaria, museums) [verified, GBIF techdocs].
- Occurrence-record licences are restricted to CC0, CC-BY and CC-BY-NC. **Media licences are parsed per file and may differ from the record's licence** [verified, GBIF data blog].
- **Caveat for cultivated flowers:** GBIF image-bearing records for these species are dominated by **herbarium specimens (pressed, brown, flattened)**. Live GBIF API check [verified]: *Dianthus caryophyllus* had 3,118 image records, of which 2,995 were preserved specimens. *Tulipa gesneriana*: 1,485 of 3,172. *Camellia japonica*: 1,582 of 2,358. Herbarium sheets are useless for colour and texture. They may help a little with leaf shape, but mostly they should be filtered out (`basisOfRecord != PRESERVED_SPECIMEN`).
- **Use:** a discovery layer and a source of extra publishers (e.g. national flora photo projects, Pl@ntNet observations). For iNat content, go straight to the S3 bucket.

### 1.3 Pl@ntNet

- App and API. **Contributor images are generally CC BY-SA** (the terms reference CC BY-SA 2.0) [verified via Pl@ntNet API docs/terms summary]. The free API tier gives 500 identifications per day; commercial use beyond that is paid (about €1,000 for 200k requests a year) [verified].
- Bulk observations are published to GBIF as the "Pl@ntNet observations" dataset [verified it exists]. The `identify.plantnet.org/open_data` page sits behind a captcha.
- **Pl@ntNet-300K** (Zenodo 10.5281/zenodo.5645731): **306,146 images, 1,081 species, CC BY 4.0, 31.7 GB** [verified]. It is built from Pl@ntNet observations, so it is mainly **wild European flora** with a long-tailed class distribution. It is useful for some floriography species (violets, primroses, daisies, poppies) and poor for florist flowers.
- **PlantCLEF 2025** training set: about 1.4M images, **7,806 species, south-western European flora**, around 281 GB [verified via the overview paper]. **The dataset licence was not confirmed** (the CLEF papers are CC BY, but that covers the papers). Treat it as research-only until checked.
- Use the identification API as a **second-opinion verifier** when cleaning data, within the 500/day free quota.

### 1.4 Wikimedia Commons and Wikidata

- **Commons:** every file has its own licence, commonly **CC BY-SA 3.0/4.0, CC BY, CC0 or public domain**. Get the licence programmatically with the Action API (`prop=imageinfo&iiprop=extmetadata`, which returns `LicenseShortName`, `Artist`, `AttributionRequired` and related fields) [verified that the API exposes this]. Category-based bulk download tools exist (e.g. `CommonsDownloader`), and Wikimedia Enterprise offers a Multimedia Metadata Dataset.
- **Why it matters here:** Commons is the **best open source of named-cultivar photos** (e.g. category trees like *Category:Rosa 'Madame Hardy'*, carnation and tulip cultivars, old garden roses). Many are good-quality photos from botanical gardens. It also hosts **scans of historical plates** (Curtis, Redouté, Jacquin), many tagged "PD-old" or "PD-US-expired".
- **Wikidata (CC0)** [general knowledge]: maps taxon to common names in many languages, Commons category (P373), representative image (P18), and external IDs (iNat taxon ID P3151, GBIF P846, POWO/IPNI P961, WFO P7715). Use it as the **join key** between sources.
- **CC BY-SA caveat:** share-alike obligations for training-derived models and outputs are legally unclear. For commercial plans, prefer CC0, CC-BY and public domain, and keep CC-BY-SA in a separate, tagged pool.

### 1.5 USDA PLANTS

- **Text, distribution maps and lists are not copyrighted. Images need checking individually.** The current conditions document says "use of most images at PLANTS requires permission." Images marked no-copyright are public domain but still need full credit [verified].
- Coverage is US flora and naturalised plants, with modest image counts per species. **Low priority for images.** Useful for text facts.

### 1.6 Missouri Botanical Garden, Kew, other gardens

- **Missouri Botanical Garden:** its biggest open contribution is **digitised literature via BHL / Botanicus**. Many Curtis's Botanical Magazine volumes on Internet Archive were scanned by MBG [verified]. Tropicos specimen and field images have mixed or restrictive terms [unverified]. For photos, prefer iNat or Commons.
- **Kew:** POWO pages show images from contributors, each with its own licence [unverified detail]. The Kew Library and Art collections (including originals of Curtis's plates) are generally copyrighted reproductions with licensing through Kew [unverified]. Kew's POWO terms page returned 403 to our fetch.
- **RHS** (Royal Horticultural Society): strong cultivar coverage, but the RHS terms say its sites are "not designed for automated data-mining" and large-data requests should go through them [verified for RHS Collections terms]. **Do not scrape.**

### 1.7 Academic flower datasets

| Dataset | Size | Floriography coverage | Licence | Verdict |
|---|---|---|---|---|
| **Oxford 102 Flowers** | 102 classes, 40–258 images per class (about 8,189 total) | Has rose (171), carnation (52), sweet pea (56), foxglove (162), camellia (91), magnolia (63), sunflower (61), daffodil (59), wild pansy (85), wallflower (196), bearded iris (54), sweet william (85), primula (93), corn poppy (41), snapdragon, petunia, etc. **Missing: violet, lily of the valley, forget-me-not, hydrangea, peony, tulip (only "siam tulip", which is a ginger)** [verified from the category page] | **No licence stated**. The images were gathered from the web. | Low resolution, unclear rights. Use only for benchmarking or evaluation, not training. |
| **Pl@ntNet-300K** | 306k images, 1,081 species | Wild European species | CC BY 4.0 [verified] | OK for wild species. Images are often small. |
| **iNat2021** | 2.7M images (plants: 4,271 species) | Mostly wild | Non-commercial research only, no redistribution [verified] | Avoid for a product. |
| **PlantCLEF 2024/2025** | about 1.4M images, 7.8k species | SW European wild flora | Unconfirmed | Research-only until checked. |
| **TreeOfLife-200M** (BioCLIP 2 training set) | about 214M images, about 952k taxa [verified] | Huge. Built from GBIF, EOL, BIOSCAN and FathomNet | Mixed per-image licences [unverified details] | Don't train on it directly. **Use the BioCLIP 2 model** as a species verifier or evaluator. |
| **Kaggle "Flowers Recognition"** and similar | 5 classes (daisy, dandelion, rose, sunflower, tulip) | Tiny | Scraped from Flickr etc. | Not useful. |

### 1.8 Cut-flower, florist and stock imagery

- Florist catalogues (e.g. wholesale auction catalogues, retailer sites) and stock libraries are **all-rights-reserved**. Many stock-licence agreements now explicitly prohibit using images to train AI [general knowledge; check each provider's terms]. **Do not scrape.**
- **This is the main gap:** there is no large, openly licensed dataset of *cut stems and arranged bouquets* labelled to species. Workable options:
  - Use the open data for **individual species fidelity** and rely on the base model's existing knowledge of "bouquet / arrangement / vase / tussie-mussie" for composition.
  - **Commission or shoot your own** bouquet photos. A few hundred photos of known-composition arrangements is very valuable, and you own the rights. Victorian-style posies and tussie-mussies are cheap to assemble.
  - Ask florists or flower farms for a licence (a short written grant for AI training).

---

## 2. Botanical illustrations and historical plates

| Source | What | Rights | Resolution and access | Notes |
|---|---|---|---|---|
| **Biodiversity Heritage Library (BHL)** + **BHL Flickr** | Millions of scanned pages. The Flickr stream has extracted illustrations: "over 2 million images" (2017 figure), with over 250k earlier | BHL states all its Flickr images are public domain. Because Flickr has no PD option, many are labelled **CC BY** or "No known copyright restrictions" [verified via BHL blog / guides] | Flickr gives the original upload size (often 2–4k px). BHL has an API and IIIF; full-volume downloads go through Internet Archive | Machine tags often hold taxon names (`taxonomy:binomial=`), though not always. Expect noisy labels. |
| **Curtis's Botanical Magazine** (1787–) | Hand-coloured plates, typically 1 species per plate with a text description | Pre-1931 volumes are public domain in the US. Scans are on BHL (bibliography 706) and Internet Archive (MBG scans) [verified locations] | IA JP2/PDF scans, usually 2–5k px per page [typical, unverified per volume] | **Ideal pairing:** every plate comes with an expert Latin/English description, so you get image, species and morphology text in one place. The plates are period-correct for Victorian-era cultivars. |
| **Redouté**: *Les Liliacées*, *Les Roses* | 655 plates (lilies, irises, amaryllids, tulips, and about 170 roses) | **c82.net restored scans are released CC0 1.0** [verified]. Rawpixel labels many Redouté images "public domain", but it is not always clear they are CC0 | High-res restorations | *Les Roses* shows **exactly the old garden roses (gallica, damask, centifolia, moss, China) of the 19th century**, so it is a key reference for "Victorian" rose forms. |
| **NYPL Digital Collections** | **298k+ public-domain items** (2016 release about 180k) [verified via the NYPL about page] | "No known US copyright restrictions". Credit requested, not required | Hi-res downloads per item, plus an API | Includes botanical books and Victorian floriography gift books (useful for style). |
| **Smithsonian Open Access** | Millions of items (2.8M at the 2020 launch) | **CC0** for marked assets [verified] | JPG/TIFF plus IIIF, API via api.data.gov | Botanical holdings include Smithsonian Libraries' botanical illustration books. Filter by subject. |
| **Wellcome Collection** | Historical images, including herbals and botanical drawings | **Mixed: Public Domain Mark, CC BY 4.0, some CC BY-NC**, per item [verified] | IIIF | Check each item's licence. |
| **Rawpixel public domain** | Curated, cleaned-up PD scans (Redouté, Haeckel, Curtis, etc.) | Labelled "public domain". Some boards say CC0 explicitly. Rawpixel's site terms for bulk scraping are unverified | Good | Convenient for picking a style. For bulk work, go to the source (BHL/IA/c82). |
| **Wikimedia Commons** | Many plates uploaded per species | PD-old / PD-US-expired tags | Varies | Easiest per-species lookup through Commons categories. |

**How useful are illustrations for training?**

- **For photo-realism: limited, and risky if mixed in.** If plates are mixed with photos under the same species token, the model blends styles: flattened lighting, engraved hatching, plain white backgrounds. Recent fine-grained work (TaxaDiffusion, TaxaAdapter) trains on photographs.
- **Valuable for:**
  1. A **separate "Victorian botanical plate" style LoRA**, so the app can render bouquets in period style. This is very on-theme for a floriography app.
  2. **Structural ground truth:** plates show diagnostic structure (petal count, stamen arrangement, leaf shape, inflorescence) clearly and correctly, which cluttered phone photos often don't.
  3. **ControlNet / line-art conditioning:** extract edges (Canny or line-art) from a plate and render a photoreal flower that follows that structure.
  4. **Period-accurate cultivars:** Victorian roses, carnations (fringed, smaller, clove-scented "gillyflowers") and tulips ("broken" flamed tulips) look different from modern florist stock. Plates are often the only good evidence of what Victorians actually saw.
- If you do mix illustrations into one LoRA, **caption them explicitly** ("hand-coloured botanical engraving of *Rosa gallica*, white background") and caption photos as "photograph". Most trainers learn the medium distinction well when the captions say it.

---

## 3. Text descriptions (morphology for captions and prompts)

| Source | Content | Licence | Access | Use |
|---|---|---|---|---|
| **Wikidata** | Names (common names in many languages), taxon hierarchy, cross-IDs, sometimes flower colour | **CC0** | SPARQL, dumps | Master join table: iNat ID, GBIF, POWO, WFO, Commons category. |
| **World Flora Online (WFO)** | Taxonomic backbone plus descriptions contributed by floras | **Backbone CC0** [verified, Zenodo]. **Descriptive content: licence chosen per contributor, CC0 or CC BY recommended**. A third-party guide says portal content is CC BY 4.0 unless marked otherwise [partly verified] | Zenodo backbone releases each June and December, plus a portal API | Accepted names and synonyms. Descriptions where present. |
| **Plants of the World Online (POWO, Kew)** | Descriptions, distribution, images, often for cultivated genera too | Reported **CC BY** on the site. The terms page couldn't be fetched (403). **Verify the version** | Web, unofficial `pykew` client, WCVP downloads for names | Good concise morphology for many genera. |
| **Wikipedia** | Readable descriptions, cultivar history, *and* "in culture / language of flowers" sections | **CC BY-SA 4.0** | API, dumps | Good for captions if you **paraphrase or extract facts**. Share-alike applies to copied text. |
| **USDA PLANTS** | Characteristics (flower colour, conspicuousness, growth habit) as structured fields | **Text not copyrighted** [verified] | Downloadable | Structured attributes for US-relevant taxa. |
| **Flora of North America / eFloras** | Authoritative technical descriptions | **Copyrighted** (no open licence found) | Web | Read it to *extract facts* (petal number, colour range) into your own words or structured fields. Don't paste text verbatim. |
| **RHS Plant Finder / RHS Grow** | Cultivar names, flower colour by season, AGM | Copyrighted. No data mining | Web | Manual reference only. |
| **Curtis's / historical floras** (BHL) | Period descriptions alongside plates | Public domain | OCR via BHL API | Period-correct descriptions to pair with plates. OCR quality varies. |
| **Victorian floriography books** (the other agents' catalogue) | Meanings, colours specified ("red rose", "yellow rose") | Public domain | Being catalogued in `research/` | Drives *which* colour or variety needs to render correctly. |

**Recommendation:** don't put long free text into captions. Extract a **structured trait card** per species (and per colour variant where meaning depends on colour). For example:

```yaml
taxon: Dianthus caryophyllus
common: [carnation, clove pink, gillyflower]
flower_form: solitary or few, double in cultivation, petals fringed/toothed at the tip
petal_count: 5 (wild) / many (double cultivars)
colors_victorian: [red, white, pink, striped "flake" and "bizarre" types, yellow]
foliage: narrow, linear, glaucous blue-grey leaves; swollen stem nodes
calyx: long cylindrical calyx with epicalyx bracts
scale: bloom 3–5 cm (Victorian), 5–8 cm (modern florist)
meanings: {red: "alas for my poor heart", striped: "refusal", yellow: "disdain"}
sources: [POWO, Wikipedia, Curtis plate t.XXX]
```

Then render it into short natural-language caption fragments, and into prompt fragments at generation time.

---

## 4. Combining modalities: practical techniques (2024–2026 practice)

### 4.1 Pick the base model first (licence and Mac feasibility)

| Model | Licence | Mac inference | Mac LoRA training | Notes |
|---|---|---|---|---|
| **FLUX.2 [klein] 4B** | **Apache 2.0** [verified, BFL blog] | Yes (mflux, Draw Things, ComfyUI) | **Draw Things** (Apr 2026 release notes) [verified]. mflux lists FLUX.2 as trainable [verified] | Supports **multi-reference editing** in one model [verified]. Strong candidate. |
| **Z-Image (Turbo / Base)**, 6B | Turbo **Apache 2.0** [secondary sources agree]. Base licence: check | Yes | mflux and Draw Things [verified] | Training directly on the distilled Turbo checkpoint degrades few-step behaviour. Train on Base or use a training adapter. |
| **Qwen-Image / Qwen-Image 2.1** (20B), **Qwen-Image-Edit** | **Apache 2.0** [model cards] | Yes, but slow and memory-hungry | mflux lists Qwen Image 2.1 as trainable. Draw Things too | Excellent prompt adherence and editing. Heavy for a laptop. |
| FLUX.1 [schnell] | Apache 2.0 | Yes | Distilled, so awkward to train | Fine for drafts. |
| FLUX.1 [dev], Kontext [dev], FLUX.2 [dev], klein 9B | **FLUX Non-Commercial licence** [verified] | Yes | Yes | Outputs may be usable commercially under the licence text, but *running the model in a commercial product needs a BFL licence*. Avoid if the app may ever be sold. |

**Mac tooling:** **mflux** (MLX-native; LoRA fine-tuning for Z-Image, FLUX.2, Qwen Image 2.1 and others; also ControlNet, Redux, in-context editing, depth) [verified README]. **Draw Things** (GUI plus CLI; on-device LoRA training for FLUX.2 klein, Z Image and Qwen Image) [verified]. **ComfyUI** on MPS for flexible graphs. SimpleTuner's docs state Apple GPUs don't work for Flux training [verified, though possibly dated], so prefer mflux or Draw Things. Plan for **32 GB or more of unified memory**, with 64 GB+ comfortable for Qwen-scale models [rough guidance, unverified].

### 4.2 Measure first: automated species-fidelity evaluation

- **BioCLIP 2** (NeurIPS 2025; trained on TreeOfLife-200M, about 214M images and 952k taxa) [verified] gives zero-shot species classification. Use it to:
  1. **Triage:** generate 16–32 images per species zero-shot with the candidate base model, classify each with BioCLIP 2, and record top-1 and top-5 accuracy. Species scoring above a threshold (e.g. sunflower, rose, tulip, daisy) may need **no** fine-tuning. Low scorers (expect mignonette, heliotrope, myrtle, *Lilium candidum* vs Easter lily, forget-me-not vs other boraginaceae, old roses) get LoRA data.
  2. **Clean training data:** drop iNat or Commons photos that BioCLIP 2 doesn't place in the top-k for the labelled taxon. This is especially important for the **cultivated/casual pool**.
  3. **QA bouquets:** detect each flower in a generated bouquet (open-vocabulary detector such as Florence-2, OWLv2 or GroundingDINO), crop it, classify it, and check that every requested species is present and recognisable.
- **Literature:** **TaxaDiffusion** (ICCV 2025) uses BioCLIP alignment as a metric and trains progressively down the taxonomy. **TaxaAdapter** (arXiv 2603.26128, NeurIPS 2026) injects BioCLIP-style taxonomy embeddings into a frozen T2I model through an adapter. It reports that zero-shot FLUX.1-dev substantially underperforms on species identity, and it proposes an MLLM trait-comparison metric [verified abstract]. These are the most relevant recent references. The adapter approach is a promising v2 path if code and weights are released.

### 4.3 Data cleaning for iNat and Commons photos

A suggested filter cascade, all of which runs locally on a Mac:

1. **Licence filter** from metadata (CC0 / CC-BY, optionally CC-BY-SA in its own pool).
2. **Resolution:** download the `original` size, keep short side ≥ 1024 px (or ≥ 768 for crops).
3. **Dedupe:** perceptual hash, plus several photos of the same observation counted as one source.
4. **Blur and exposure:** Laplacian variance and histogram checks.
5. **Content type classification** with CLIP or a small VLM. Prompt classes: "close-up of a single flower", "flower cluster / inflorescence", "whole plant", "leaves only", "bud", "seed head / fruit", "herbarium specimen", "illustration", "person or hand dominant", "text or sign". **Keep close-ups and inflorescences, plus about 10–20% foliage and whole-plant shots** so the model learns leaves and stems, which bouquets show.
6. **Crop to flower heads** with an open-vocabulary detector ("flower") and save padded crops at training resolution. This reframes cluttered field shots into usable close-ups.
7. **Species verification** with BioCLIP 2 (and the Pl@ntNet API as a second opinion for borderline cases).
8. **Aesthetic or quality score** (any local aesthetic predictor). Keep the top N per species and **balance across colours** where meaning depends on colour (red, white and yellow roses; red, striped and yellow carnations).
9. **Write a manifest** (photo ID, URL, licence, attribution string, observer) to drive an in-app or website credits page.

### 4.4 Captioning: combining text facts and visual description

The current consensus for T5/LLM-encoder models (FLUX, Qwen-Image, Z-Image) is natural-language captions, not tag soup. Keep the **subject identifier consistent** and **caption what varies** (background, angle, lighting, colour, growth stage) so the model attributes the invariant appearance to the species name [BFL klein training guide; community guides].

A recipe for each image:

```
[medium] [species phrase] [visible-state description] [context]
"Photograph of a carnation (Dianthus caryophyllus), a fully open double bloom with
fringed crimson petals and a long green calyx, narrow blue-grey leaves visible below,
shallow depth of field, garden background, daylight."
```

- **Species phrase:** both the common name and the binomial, used consistently. In a multi-species LoRA the binomial acts as the "trigger". There's no need for made-up tokens; real names transfer the model's prior knowledge.
- **Visible-state description:** generated by a **local VLM** (e.g. Qwen2.5-VL / Qwen3-VL 7B through `mlx-vlm`, Florence-2, or JoyCaption). Give the VLM the **trait card in its prompt** ("This is *Dianthus caryophyllus*. Typical traits: … Describe only what is visible: colour, flower count, stage, angle, background.") so it uses correct botanical vocabulary without inventing traits that aren't shown.
- **Medium tag:** "photograph" vs "hand-coloured botanical engraving / watercolour botanical plate". This keeps illustrations and photos separable.
- **Human spot-check** of 5–10% of captions per species. Auto-captions are a starting point (community consensus).

### 4.5 Using illustrations for structure and photos for colour and texture

- **ControlNet from line drawings:** Canny or line-art from a plate drives a photoreal render. mflux supports Canny ControlNet for FLUX.1, Union ControlNet for Z-Image and Qwen-Image 2.1, and depth for Krea 2 [verified README]. ComfyUI has wider options. This works well for single-flower "specimen" renders and as **references** for the bouquet stage. It is less useful for whole-bouquet layout.
- **Reference-image conditioning:** use **FLUX.2 multi-reference editing**, **FLUX Redux**, or **Qwen-Image-Edit** (Apache 2.0) to pass 1–4 curated reference photos of a species ("species cards") at generation time. This is a **training-free fallback** for rare species: no LoRA needed if a few good reference photos exist. IP-Adapter is the SDXL-era equivalent.
- **Generate-then-correct loop:** generate the bouquet, detect and crop each flower, verify with BioCLIP 2, then **inpaint failing regions** with a species reference or species LoRA. In practice this is more reliable than hoping one prompt renders eight species correctly.

### 4.6 How many images, and what LoRA structure?

- **Per-species LoRA:** BFL's official FLUX.2 klein guide recommends **20–40 images**, saying fewer than 20 generalises poorly [verified]. Community guides say 15–40 for a subject.
- **Per-species LoRAs vs one multi-species fine-tune:**
  - Per-species LoRAs are simple and debuggable, but **bouquets need 5–12 species at once**. Stacking many LoRAs causes interference and concept bleed ("rose-ified" carnations), and memory and latency grow.
  - **Recommended: one multi-species LoRA** (or a small number grouped by family), trained on about **40–150 curated images per species**, balanced, with binomial-named captions plus **some multi-flower images** (mixed borders, your own bouquet photos) so the model learns to keep species distinct side by side. Use higher rank (e.g. 32–64) for many concepts. Hold out a validation prompt set per species and track BioCLIP accuracy across checkpoints.
  - Keep a **separate style LoRA** (Victorian botanical plate) that can be switched on.
  - Fall back to **per-species LoRA or reference images + inpainting** for the stubborn few.
- **Colour or variety variants that carry meaning** (red vs yellow rose, striped carnation) should appear as **separate, balanced caption phrases** within the species, not as separate concepts.

---

## 5. Recommended starter pipeline

```
0. Taxon table    Wikidata SPARQL → species list with iNat/GBIF/POWO/WFO IDs, Commons category,
                  common names; attach floriography meanings from the source catalogue.
1. Baseline       For each candidate base model (FLUX.2 klein 4B, Z-Image, Qwen-Image):
                  generate 24 imgs/species zero-shot → BioCLIP 2 top-1/top-5 → triage list.
2. Acquire        iNat S3 metadata (monthly snapshot) → filter taxon (incl. descendants),
                  licence ∈ {CC0, CC-BY} (+CC-BY-SA pool) → research-grade + captive/casual
                  → download 'original' from S3 (no-sign-request).
                  + Wikimedia Commons categories for cultivars (extmetadata licence filter).
                  + PD plates: Curtis (BHL/IA), Redouté (c82.net CC0), BHL Flickr, NYPL, SI.
3. Clean          dedupe → blur/res → content-type classifier → flower-head crop →
                  BioCLIP 2 species verify → aesthetic rank → balance by colour → manifest.
4. Describe       Build trait cards (POWO/WFO/Wikipedia/USDA/Curtis text, in own words) →
                  VLM captions (Qwen-VL via mlx-vlm) seeded with trait card → spot-check.
5. Train          Multi-species photo LoRA (mflux or Draw Things) on Apache-2.0 base;
                  separate Victorian-plate style LoRA from PD illustrations.
6. Compose        Prompt with species list + meanings-driven colours → generate bouquet →
                  detect/crop/verify each flower → inpaint failures using species reference
                  images (FLUX.2 multi-ref / Qwen-Image-Edit) or species LoRA.
7. Credit         Ship attribution manifest for every CC-BY image used in training.
```

Start with steps 0–1 for about 10 species. They take a day and tell you how much training you actually need.

### 5.1 Initial species list and data availability

Live counts come from the iNaturalist API on **2026-12-11** [verified].

- **RG** = research-grade observations.
- **RG-open** = research-grade observations with at least one CC0, CC-BY or CC-BY-SA photo.
- **Captive** = captive/cultivated observations with photos (Casual grade, includes many cultivars).

Counts are *observations*, not photos (typically 1–4 photos each). Meanings are the common Victorian ones (e.g. Greenaway 1884). **Confirm them against the floriography source catalogue**, because meanings vary by book.

| # | Flower | Taxon (iNat) | Typical Victorian meaning | RG | RG-open | Captive | Data notes |
|---|---|---|---|---|---|---|---|
| 1 | Rose (genus) | *Rosa* | love (red); jealousy (yellow); silence/purity (white) | 293,450 | 29,683 | 238,368 | Abundant, but RG is mostly **wild roses** (5 single petals). Garden roses sit in the captive pool, mostly modern hybrids. |
| 2 | Damask rose | *Rosa × damascena* | brilliant complexion | 32 | 5 | 132 | **Very sparse.** Use Redouté *Les Roses* (CC0), Commons cultivar categories and your own photos of old roses. |
| 3 | Cabbage rose | *Rosa × centifolia* | ambassador of love | 4 | 0 | 114 | **Very sparse.** Redouté plus Commons. |
| 4 | Gallica rose | *Rosa gallica* | (old garden rose; parent of many) | 893 | 71 | 426 | Modest. Plates are plentiful. |
| 5 | Carnation | *Dianthus caryophyllus* (complex) | red: alas for my poor heart; striped: refusal | 2,299 | 287 | 3,351 | OK. Modern florist carnations differ from Victorian types. Curtis has period plates. GBIF images are mostly herbarium sheets. |
| 6 | Tulip | *Tulipa gesneriana* | red: declaration of love | 1,125 | 118 | 27,327 | Use the **captive** pool. Genus *Tulipa* has 60k captive observations. "Broken" tulips: Commons plus plates. |
| 7 | Madonna lily | *Lilium candidum* | purity, majesty | 536 | 50 | 465 | Sparse. Risk of confusion with *L. longiflorum* (1,489 RG). Plates (Redouté *Liliacées*) help. |
| 8 | Lily of the valley | *Convallaria majalis* | return of happiness | 69,070 | 7,978 | 4,563 | Excellent. |
| 9 | Sweet violet | *Viola odorata* | modesty | 31,435 | 4,804 | 1,091 | Excellent. |
| 10 | Pansy / heartsease | *Viola × wittrockiana* | thoughts | 1,274 | 231 | 17,903 | Use the captive pool. Wild *V. tricolor* is also plentiful. |
| 11 | Forget-me-not | *Myosotis scorpioides* / *sylvatica* | true love | 15,748 / 17,943 | 2,148 / 2,732 | 217 / 1,145 | Excellent. Tiny flowers, so crop. |
| 12 | Daisy | *Bellis perennis* | innocence | 154,629 | 18,734 | 2,475 | Excellent. |
| 13 | Ivy | *Hedera helix* (complex) | fidelity, marriage | 117,410 | 16,255 | 11,621 | Excellent (foliage). |
| 14 | Myrtle | *Myrtus communis* | love | 8,509 | 1,023 | 3,296 | Good. Likely weak zero-shot, so a LoRA candidate. |
| 15 | Rosemary | *Salvia rosmarinus* | remembrance | 18,479 | 1,535 | 41,661 | Good. |
| 16 | Sweet pea | *Lathyrus odoratus* | departure; blissful pleasure | 1,019 | 55 | 868 | **Few open-licence photos.** Commons plus your own photos. Oxford-102 has 56 (eval only). |
| 17 | Lavender | *Lavandula angustifolia* | distrust | 1,354 | 221 | 20,557 | Use the captive pool. |
| 18 | Daffodil | *Narcissus pseudonarcissus* | regard | 6,961 | 723 | 11,691 | Good. Many garden hybrids sit under *Narcissus* sp. |
| 19 | Poet's narcissus | *Narcissus poeticus* | egotism | 7,773 | 683 | 3,364 | Good. |
| 20 | Iris | *Iris × germanica* | message | 2,943 | 202 | 2,397 | OK. Huge cultivar variety. Redouté *Liliacées* covers irises. |
| 21 | Peony | *Paeonia lactiflora* | shame, bashfulness | 929 | 169 | 6,594 | Captive pool. Strong zero-shot prior likely. |
| 22 | Camellia | *Camellia japonica* | white: perfected loveliness; red: excellence | 898 | 123 | 18,129 | Captive pool. Many period plates (camellia mania era). |
| 23 | Gardenia | *Gardenia jasminoides* | refinement / secret love (varies) | 4,569 | 227 | 9,104 | OK. |
| 24 | Hyacinth | *Hyacinthus orientalis* | sport, play; purple: sorrow | 6,483 | 375 | 13,614 | OK. |
| 25 | Honeysuckle | *Lonicera periclymenum* | bonds of love | 15,609 | 3,098 | 1,572 | Excellent. |
| 26 | Jasmine | *Jasminum officinale* | amiability | 207 | 23 | 1,415 | **Sparse.** Commons plus plates. |
| 27 | Orange blossom | *Citrus × aurantium* | bridal festivities; chastity | 653 | 77 | 11,451 | Captive pool. Filter to flowering photos (many show fruit). |
| 28 | Chrysanthemum | *C. × morifolium* | red: I love; white: truth | 90 | 8 | 7,547 | Captive pool only. Genus: 24.9k captive. |
| 29 | Marigold | *Calendula officinalis* | grief, despair | 11,376 | 1,155 | 10,174 | Good. Note: Victorian "marigold" is usually *Calendula*, not *Tagetes*. |
| 30 | Corn poppy | *Papaver rhoeas* | consolation | 50,745 | 5,522 | 3,705 | Excellent. |
| 31 | Snowdrop | *Galanthus nivalis* | hope | 39,892 | 4,946 | 4,385 | Excellent. |
| 32 | Primrose | *Primula vulgaris* | early youth | 38,876 | 6,123 | 4,717 | Excellent. |
| 33 | Heliotrope | *Heliotropium arborescens* | devotion | 270 | 33 | 1,828 | **Sparse.** Weak zero-shot likely, so a LoRA plus reference candidate. |
| 34 | Lilac | *Syringa vulgaris* | first emotions of love | 17,875 | 1,583 | 32,148 | Excellent. |
| 35 | Foxglove | *Digitalis purpurea* | insincerity | 99,713 | 11,086 | 6,491 | Excellent. |
| 36 | Zinnia | *Zinnia elegans* | thoughts of absent friends | 10,636 | 378 | 25,330 | Good (captive). |
| 37 | Mignonette | *Reseda odorata* | your qualities surpass your charms | **18** | **3** | **20** | **Critical gap.** Hugely popular with Victorians and almost absent from open photo data. Needs plates, Commons and your own photography (easy to grow from seed). |
| 38 | Hydrangea | *Hydrangea macrophylla* | boastfulness, heartlessness | 3,474 | 398 | 41,534 | Captive pool. |
| 39 | Magnolia | *Magnolia grandiflora* | love of nature, dignity | 23,831 | 1,662 | 42,053 | Excellent. |
| 40 | Sunflower | *Helianthus annuus* | haughtiness (tall) | 42,003 | 3,966 | 18,707 | Excellent. Strong zero-shot prior. |
| 41 | Yellow acacia / mimosa | *Acacia dealbata* | secret love | 20,391 | 1,929 | 2,615 | Good. |
| 42 | Maidenhair fern | *Adiantum capillus-veneris* | discretion | 24,828 | 3,074 | 1,264 | Good. Bouquet greenery. |
| 43 | Bluebell | *Hyacinthoides non-scripta* | constancy | 13,668 | 3,033 | 678 | Excellent. |

**Patterns:**

- **Wild or naturalised European flora** (violet, primrose, snowdrop, daisy, forget-me-not, poppy, foxglove, lily of the valley, honeysuckle, ivy, bluebell) has **thousands of open-licence research-grade photos**. Data is not the bottleneck.
- **Garden and florist flowers** (tulip, carnation, peony, camellia, chrysanthemum, hydrangea, lavender, pansy, orange blossom) are mostly **captive/casual**. Use that pool with BioCLIP verification, plus Commons for cultivars.
- **Victorian-specific taxa** (old garden roses, mignonette, heliotrope, jasmine, Madonna lily, sweet pea) are **sparse**. Plan on PD plates for structure, Commons, reference-image conditioning, and **your own photography**. These are also the species most likely to fail zero-shot, which is where the effort pays off.

---

## 6. Key caveats (especially licensing)

1. **"Openly licensed" isn't the same as "cleared for AI training."** CC licences don't mention ML training. Whether training is fair use or falls under a TDM exception differs by jurisdiction (US fair-use litigation is ongoing; the EU has a TDM exception with opt-outs). The conservative approach: **CC0, PD and CC-BY only, with full attribution kept**.
2. **CC-BY-NC is the iNat default and the most common photo licence.** It's fine for a personal or research prototype, but **risky for any monetised app**. Tag the licence on every image so the NC pool can be dropped and the model retrained later.
3. **CC-BY-SA** (Wikimedia, Pl@ntNet): share-alike may arguably attach to derived works. Keep it in a separable pool.
4. **iNat competition datasets and Oxford 102:** research-only or unclear. Don't ship models trained on them.
5. **"Public domain" labels are jurisdiction-specific** (NYPL: "no known *US* copyright restrictions"). Faithful scans of 2D PD art are generally not copyrightable in the US. The UK and EU position has mostly converged (EU DSM Art. 14), but check institutional terms (Kew, Wellcome per item).
6. **Base-model licence:** FLUX [dev]-family weights are non-commercial. Choose Apache-2.0 bases (FLUX.2 klein 4B, Z-Image, Qwen-Image) if the app could ever be commercial.
7. **Don't scrape** RHS, florist sites, stock libraries, or the iNat website/API for images. Use the S3 bucket.
8. **Unverified items to check before relying on them:** POWO's exact licence version, the PlantCLEF dataset licence, Kew and Tropicos image terms, Rawpixel bulk-use terms, Z-Image Base licence, eFloras/FNA terms, Mac memory requirements for training each model.
9. **Botanical accuracy vs historical accuracy:** modern florist cultivars (hybrid tea roses, large spray carnations) aren't what Victorians had. Decide per species whether the app renders "botanically correct today" or "period-correct". Plates are the main evidence for the latter.

---

## Sources

- iNaturalist Open Data (S3 bucket README): https://github.com/inaturalist/inaturalist-open-data
- iNaturalist Research Grade / captive rules: https://help.inaturalist.org/en/support/solutions/articles/151000169936
- iNaturalist licensing help: https://help.inaturalist.org/en/support/solutions/articles/151000173511 ; tally: https://www.inaturalist.org/posts/30692-tech-tip-tuesday-understanding-licensing
- iNaturalist API (live counts, 2026-12-11): https://api.inaturalist.org/v1/observations
- iNat2021 competition terms: https://github.com/visipedia/inat_comp/tree/master/2021
- GBIF multimedia publishing: https://techdocs.gbif.org/en/data-publishing/multimedia-publishing ; licence processing: https://data-blog.gbif.org/post/gbif-occurrence-license-processing/ ; GBIF API (live counts): https://api.gbif.org/v1/occurrence/search
- Pl@ntNet-300K: https://zenodo.org/records/5645731
- Pl@ntNet API pricing/terms: https://my.plantnet.org/pricing , https://my.plantnet.org/terms_of_use , https://my.plantnet.org/doc/references/using-images
- PlantCLEF 2025 overview: https://arxiv.org/abs/2509.17602 ; https://www.imageclef.org/PlantCLEF2025
- Oxford 102 Flowers: https://www.robots.ox.ac.uk/~vgg/data/flowers/102/ ; categories: https://www.robots.ox.ac.uk/~vgg/data/flowers/102/categories.html
- BioCLIP 2 / TreeOfLife-200M: https://arxiv.org/abs/2505.23883
- TaxaDiffusion (ICCV 2025): https://arxiv.org/abs/2506.01923
- TaxaAdapter (NeurIPS 2026): https://arxiv.org/abs/2603.26128
- BHL Flickr: https://www.flickr.com/people/biodivlibrary ; https://guides.library.illinois.edu/BHL/flickr ; https://blog.biodiversitylibrary.org/2012/03/flickr-bhls-unexpected-success-story/
- Curtis's Botanical Magazine on BHL: https://www.biodiversitylibrary.org/bibliography/706
- Redouté CC0 restorations: https://www.c82.net/redoute/about
- NYPL public domain: https://digitalcollections.nypl.org/about ; https://publicdomainreview.org/collections/nypl-release-187k-public-domain-images-in-hi-res
- Smithsonian Open Access: https://www.si.edu/openaccess ; https://www.si.edu/openaccess/devtools
- Wellcome Collection image copyright: https://docs.wellcomecollection.org/collections-information/lQ0fMyP8xr8hWWJiQkfl/enquiries/images-and-copyright/copyright-images
- USDA PLANTS conditions of use: https://plants.usda.gov/assets/docs/ConditionsofImageandDataUse.pdf
- World Flora Online backbone: https://zenodo.org/records/7460932/latest ; FAQ: https://about.worldfloraonline.org/faqs
- POWO about: https://powo.science.kew.org/about
- RHS Collections terms: https://collections.rhs.org.uk/terms-of-use
- Wikimedia Commons metadata API: https://www.mediawiki.org/wiki/Extension:CommonsMetadata/en
- mflux: https://github.com/filipstrand/mflux
- Draw Things release notes: https://releases.drawthings.ai/
- FLUX.2 klein licence/capabilities: https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence ; BFL non-commercial licence: https://bfl.ai/legal/non-commercial-license-terms
- FLUX.2 klein training guide (20–40 images): https://docs.bfl.ai/flux_2/flux2_klein_training_example
- Qwen-Image: https://github.com/QwenLM/Qwen-Image ; Z-Image: https://arxiv.org/abs/2511.22699 , https://huggingface.co/blog/kelseye/training-strategies-of-z-image-turbo
- SimpleTuner FLUX quickstart (Apple GPU note): https://raw.githubusercontent.com/bghira/SimpleTuner/main/documentation/quickstart/FLUX.md
