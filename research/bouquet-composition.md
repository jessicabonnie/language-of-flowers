# Bouquet Composition: Choosing Flowers for Their Meaning and Rendering a Believable Bouquet

Compiled December 2026. This file is about how the app turns a user's message into (A) a set of flowers that says it and (B) a beautiful, physically plausible bouquet image. Sources are listed at the end. **[V]** marks a claim checked against the source page or file during this research. **[S]** marks one that comes only from search-result summaries or secondary reporting and should be re-checked before anyone relies on it.

---

## TL;DR: recommended v1 pipeline

```
user message
  │
  ▼
1. Intent parsing (local LLM, JSON-schema output)
     → list of sentiment concepts + polarity + "must avoid" concepts
  │
  ▼
2. Meaning retrieval (structured KB + embeddings over sentiment strings)
     → candidate (flower, color, meaning, source) records with consensus scores
  │
  ▼
3. Constraint solver / ranker (deterministic Python, not the LLM)
     → choose 1 focal + 1–3 secondary + filler + foliage
       • every chosen stem passes the negative-meaning lint
       • season, physical compatibility, color harmony, renderability
  │
  ▼
4. Layout planner (deterministic templates per bouquet style + small jitter)
     → bounding boxes / masks per stem group, and a structured prompt
  │
  ▼
5. Rendering (local, Apple Silicon, via mflux/MLX)
     Mode A: FLUX 3 Image Klein with bounding-box layout + per-species reference photos
     Mode B (fallback/high-fidelity): generate each species as RGBA cut-out (Qwen-Image-2.1),
             composite onto the layout, harmonize with low-strength img2img/edit
  │
  ▼
6. Verification (SAM 3 bloom masks → BioCLIP 2 closed-set species check + HSV color check
                 + Qwen3-VL yes/no questions)
     → on failure: regional inpaint the failing area with a reference image, max N retries
  │
  ▼
7. Explanation card (LLM writes prose *only* from the chosen KB records, with citations)
```

Core design decisions:

1. **The meaning knowledge base is the source of truth. The LLM never invents meanings.** The LLM turns the user's free text into sentiment concepts and writes the final prose. Selection itself is a deterministic, auditable ranker over the KB.
2. **Only offer flowers the image model can actually draw.** Before launch, give every (species, color) pair in the KB a measured `renderability` score. Victorian dictionaries are full of plants (moonwort, "Venus' car", mouse-eared scorpion grass) that diffusion models cannot draw recognisably. Exclude them in v1 or hand them to a LoRA/reference route.
3. **Layout comes before pixels.** Decide where each species goes (boxes or masks) before rendering, and use a model or method that enforces it. A plain text prompt listing five species reliably produces concept bleeding.
4. **Check that the image matches the meaning.** Color is meaning-bearing: in Greenaway, a red tulip is a "declaration of love" and a yellow tulip is "hopeless love" **[V]**. The verifier therefore checks color per bloom as well as species.

---

## Part A: Selecting flowers for meaning

### A1. Structured KB vs. pure LLM knowledge

Pure LLM knowledge is the wrong primary source here:

- **The dictionaries disagree, and an LLM blends them.** Wikipedia notes that "nearly every flower had multiple associations, listed in hundreds of floral dictionaries" **[V]**. An LLM returns a modern-blog consensus, often mixed with 20th-century florist marketing ("yellow roses = friendship"), with no source to show the user. Greenaway's *Language of Flowers* (Routledge, c.1884) gives **Rose, Yellow: "Decrease of love. Jealousy."** **[V]**. A modern LLM will often say "friendship".
- **The app's main promise is historically grounded explanations.** That needs citations down to the edition.
- **Small local LLMs (8–30B) hallucinate long-tail entries** much more than frontier models do.

So: **use a structured KB, with retrieval, and use the LLM only at the edges** (parsing intent, paraphrasing, and writing explanations limited to the retrieved records).

### A2. Proposed KB schema (SQLite in v1)

Make the basic unit a **claim**, not a flower. Each source-specific statement is its own row, so conflicts are kept as data instead of being averaged away.

```
taxon            (taxon_id, scientific_name, common_names[], family,
                  is_cultivated_cut_flower: bool)

variant          (variant_id, taxon_id, color, form_qualifier,         -- "yellow", "deep red", "bud",
                  label_as_in_source)                                   -- "withered", "full-blown", "single", "wild"

source           (source_id, author, title, edition, year, place, language,
                  tradition: {French, British, American, Ottoman-selam, ...},
                  url, reliability_notes)                               -- from the cataloguing agents' files

claim            (claim_id, variant_id, source_id, page_or_entry,
                  sentiment_text_original,  -- "Alas! for my poor heart."
                  sentiment_text_en,        -- translation if non-English
                  sentiment_concepts[],     -- normalized: [heartbreak, sorrow]
                  polarity: {positive, negative, ambivalent, neutral},
                  intensity 0–1,
                  addressed_to: {self, recipient, general})

combo_claim      (combo_id, source_id, variant_ids[], arrangement_note, sentiment_text, polarity)
                  -- e.g. Greenaway: "Rose, White and Red together — Unity";
                  --      "Marigold and Cypress — Despair";
                  --      "Rose, Full-blown, placed over two Buds — Secrecy"   [V]

horticulture     (variant_id, bloom_size_class {large, medium, small, spray},
                  form {mass, line, form, filler, foliage},
                  stem {woody, soft, hollow, wiry, vine},
                  season_months_NH[], available_year_round_commercially: bool,
                  vase_life_days, fragility, scent, toxicity_notes,
                  incompatibility_notes)          -- e.g. daffodil sap: condition separately

render           (variant_id, renderability_score, best_prompt_phrase,
                  reference_image_ids[], lora_id nullable, confusers[])
```

Notes:
- **Color variants are first-class.** Greenaway separates Carnation, Deep Red ("Alas! for my poor heart"), Striped ("Refusal") and Yellow ("Disdain"), and Rose has more than 30 sub-entries (Rose, Deep Red: "Bashful shame"; Rose, White: "I am worthy of you"; Rosebud, Red: "Pure and lovely") **[V]**.
- **Wild and garden forms differ.** Ranunculus is "You are radiant with charms", Garden Ranunculus is "You are rich in attractions", and Wild Ranunculus is "Ingratitude" **[V]**. Map florist "ranunculus" to the garden form only after a deliberate review.
- **Normalize `sentiment_concepts`** to a small controlled vocabulary (maybe 150–300 concepts: love-declared, love-secret, fidelity, remembrance, grief, gratitude, apology, hope, friendship, jealousy, refusal...). Draft them with the LLM, then **have a person review them**. This is the most valuable piece of curation in the project. The historical books' own reverse indices are a good seed: Greenaway's second half is sentiment→flower (e.g. "Adoration — Dwarf Sunflower") **[V]**.

### A3. Retrieval

1. **Intent parsing.** A local LLM gets the user's text and the controlled concept list, and returns JSON that matches a schema. Ollama supports this by passing a JSON schema in the `format` field **[V]**; MLX-LM and llama.cpp grammars can do the same. Output looks like `{"wanted":[{"concept":"apology","weight":1.0},{"concept":"enduring-love","weight":0.6}],"avoid":["farewell","grief"],"tone":"tender","occasion":"anniversary"}`.
2. **Hybrid retrieval.** Use (a) an exact concept-tag match on `claim.sentiment_concepts`, plus (b) embedding similarity between the user's phrasing and the *original sentiment text*, to catch nuance like "Thy smile I aspire to" (Rose, Daily). Any small local embedding model will do (for example the Qwen3-Embedding or EmbeddingGemma families via Ollama/MLX). The corpus is a few thousand short strings, so brute-force cosine in numpy is enough and no vector DB is needed.
3. **Score each variant**:
   `score = Σ_wanted w·match(concept) × consensus(variant, concept) − λ·negative_mass(variant) + small priors (renderability, availability)`
   where `consensus` is the share of sources in the active **source profile** that support the concept for that variant.

### A4. Conflicting meanings across sources

- **Source profiles.** Let the user (or a default) pick a frame: *"Victorian English (Greenaway/Ingram/Tyas)"*, *"American (Wirt/Hale/Osgood)"*, *"French origins (Cortambert/'Charlotte de la Tour' 1819)"*, or *"All sources"*. Consensus and lint are computed within that profile.
- **Show the disagreement instead of hiding it.** In the explanation: "Greenaway (1884) gives the yellow rose as *decrease of love, jealousy*; later American gift books give ..." This is part of the product's charm.
- **Consensus thresholds.** Use a variant as a *meaning carrier* (focal/secondary) only if its consensus for the wanted concept is at least about 0.5 within the profile, and no source in the profile gives it a strongly negative reading.

### A5. Avoiding accidental negative messages (the lint)

This needs to be an explicit, deterministic pass, because many everyday florist flowers carry negative Victorian meanings. From Greenaway alone **[V]**:

| Common bouquet flower | Greenaway sentiment |
|---|---|
| Yellow carnation | Disdain |
| Striped carnation | Refusal |
| Yellow rose | Decrease of love. Jealousy |
| Yellow tulip | Hopeless love |
| Hydrangea | A boaster. Heartlessness |
| Lavender | Distrust |
| Peony | Shame. Bashfulness |
| Basil | Hatred |
| Marigold (garden) | Grief; French marigold = Jealousy |
| Michaelmas daisy | Farewell (also "Afterthought") |
| Tall sunflower | Haughtiness (dwarf = Adoration) |

Lavender and hydrangea are among the most common fillers and "volume" flowers in modern bouquets. So **fillers and foliage must pass the lint too**, not only the focal flowers. Rules:

1. Reject any stem whose `negative_mass` within the active profile exceeds a threshold, **in every role**.
2. Allow **neutral, meaning-free fillers** (e.g. gypsophila/baby's breath and eucalyptus are not in Greenaway). Tag them `no_historical_meaning` and say so in the explanation ("included for texture; no Victorian meaning recorded").
3. Check **combo_claims**: a pair of individually fine flowers can make a negative combo (Greenaway: "Marigold and Cypress — Despair").
4. Run an **LLM "red-team reader"** as a second opinion, not as the authority: "A Victorian reader receives these flowers; list any unintended reading." Surface only findings that map to KB claims.

### A6. Compound messages ("reading" a bouquet)

The historical record supports a few compositional devices:
- **Combination entries** in the dictionaries themselves (see the combo_claims above) **[V]**.
- **Delivery conventions:** right hand = yes, left hand = no; the side the bow is tied on says whether the message is about the giver or the receiver **[V: Wikipedia "Language of flowers", "Nosegay"]**. Sources disagree on finer details such as the angle of a flower meaning "I" vs "you" **[S]**, so treat these as optional flourishes the app can mention, not as part of the image.
- **The Ottoman *sélam*** encoded messages through rhyme, not fixed meanings **[V: Wikipedia]**. That is a different mechanism, so leave it out of v1.

Practical v1 grammar: **focal = main clause, secondary = qualifiers, an optional "addressed-to" flower = vocative.** For example, red rosebud ("Pure and lovely") + forget-me-not ("True love") + ivy ("Fidelity. Marriage") reads as *"You are pure and lovely; my love is true and faithful."* The LLM writes this sentence **only from the selected claims' text**, and the UI shows each clause next to its flower and source.

### A7. Practical constraints

- **Seasonality:** keep two flags. One is `season_months` for a "historically authentic / in season now" mode; a Victorian posy in January would be hothouse or evergreen. The other is `available_year_round_commercially`, since modern imports make most florist stems available year-round. Default to the realistic modern mode, with "seasonal" as a toggle.
- **Physical compatibility:** the bloom-size hierarchy (large mass flower + medium + small spray) and stem strength for hand-ties (soft-stemmed tulips and hollow-stemmed flowers keep growing and flopping). Also florist conventions such as conditioning daffodils separately, because their sap shortens the vase life of other stems. Encode these as `incompatibility_notes` and treat them as soft penalties.
- **Plausible counts** (heuristics to encode as style templates, not hard science): Victorian posy/tussie-mussie: 1 focal bloom, 1–2 concentric rings of 5–12 small stems each, plus a foliage collar, roughly 12–30 stems in all. Hand-tied: 3–7 focal (odd numbers), 5–9 secondary, filler and foliage to taste. Cascade: 1–3 focal clusters + trailing line material (ivy suits it well: "Fidelity. Marriage" **[V]**). Garden style: asymmetric, 3–5 focal at varied heights.

---

## Part B: Composing a beautiful arrangement

### B1. Floristry principles to encode

Floral design is conventionally taught as **five elements** (line, color, form, space, texture) and **seven principles** (proportion, scale, balance, focal point, rhythm, harmony, unity). Flower types are **line, form, mass, filler** **[V: Wikipedia "Floral design"]**. Secondary horticultural sources give a common proportion rule: arrangement about **1.5–2× the container** height or width **[S]**.

How to encode them:

| Principle | Where it lives in the pipeline |
|---|---|
| Roles (focal / secondary / filler / foliage / line) | `horticulture.form` + role slots in each style template; the solver fills the slots |
| Focal point / emphasis | Layout template puts the focal box at the optical centre (posy: dead centre; hand-tied: slightly above centre; cascade: upper third) |
| Color harmony | Solver scores the palette in a perceptual space (OKLCH hue angles): monochromatic, analogous (±30°), complementary (~180°), triadic. Add a "Victorian palette" option (muted pinks, creams, deep reds, sage foliage) |
| Proportion / scale | Template sets box sizes by bloom-size class; the focal bloom is 1.5–2× the area of a secondary |
| Rhythm / repetition | Repeat each secondary species ≥2–3 times; template slots are mirrored or rotated, not unique |
| Texture | Penalize palettes where every stem has the same texture class (smooth/ruffled/spiky/airy) |
| Balance | Symmetric templates (posy, Biedermeier) vs asymmetric (garden, cascade) |
| Unity | A single foliage family and a single wrap/holder |

Bouquet styles for v1 templates:
- **Victorian posy / tussie-mussie:** round and dense. Concentric rings around a central bloom, a lace doily or paper collar, often in a conical silver posy holder **[V: Wikipedia "Nosegay"]**. This style suits the app best: it is historically on-theme, the geometry is simple, and the rings map directly onto "message clauses".
- **Biedermeier:** strict concentric rings, one species per ring. Very easy to lay out and to verify.
- **Hand-tied / garden style:** looser and asymmetric. More "modern Instagram"-looking and harder to verify.
- **Cascade:** trailing line material. Hardest to render plausibly. Leave it for later.

### B2. Why multi-species images are hard

Text-to-image models bind attributes poorly: species and colors leak between objects ("concept bleeding"), and some named objects go missing. Attend-and-Excite documented the missing-object problem ("catastrophic neglect") **[S]**. Asking for "a bouquet of yellow ranunculus, red roses, white lilac and forget-me-nots" typically returns red ranunculus-roses and blue lilac. Newer DiT models with VLM text encoders (FLUX.2 couples a Mistral-3 24B VLM to its transformer **[V]**; Qwen-Image-2.1 uses a Qwen3-VL 8B encoder **[V]**) are much better, but not reliable enough for 4–6 specified species *with specified colors*. Because the app's whole point is "this exact flower in this exact color means X", reliability matters more than in most uses.

### B3. Techniques, compared (status as of Dec 2026)

| Technique | What it does | Local on Apple Silicon? | Verdict for this app |
|---|---|---|---|
| **Newer models with built-in layout/reference** | **FLUX 3 Image Klein** (BFL, Oct 15 2026, 5.6B, FLUX Kommunity License: free commercial use under $5M revenue) supports "bounding boxes that control where elements are placed" and "multi-reference generation with up to 10 reference images" **[V: BFL page]**. mflux lists FLUX 3 Image Klein with "bounding-box layouts" and up to 10 references **[V: mflux README]** | Yes, via mflux (MLX) | **v1 primary.** Boxes come from our layout planner; references come from the image-data effort (one clean photo per species/color) |
| **Multi-reference edit models** | **Qwen-Image-2.1** (Sep 20 2026, 7B DiT + Qwen3-VL-8B encoder; up to 10 reference images; **native RGBA**; 2K output; **Qwen Research License**) **[V: README]**. mflux supports multi-reference, LoRA, RGBA, ControlNet Union for it **[V]** | Yes (mflux; also LightX2V-Mac-App for Turbo **[V]**) | **v1 compositing route** (RGBA cut-outs). Check the license before any commercial release |
| Other current open models | Z-Image (6B, ControlNet Union in mflux), Krea 2 (12B, depth ControlNet), FLUX.2 [dev] (32B, non-commercial), FLUX.2 [klein] 4B (Apache 2.0) **[V: mflux, BFL]**. Open-weights arena leaders in Dec 2026: Ming-Image-0.2-Design, MiniMax H3-Image, Qwen-Image-2.1, FLUX 3 Image Klein, Fibo 2.0 **[V: Artificial Analysis]**. That leaderboard measures preference, not prompt adherence. An adherence-focused business benchmark scores open models well below closed ones **[S]** | Mostly yes via mflux / Draw Things (Draw Things supports FLUX.2, Qwen Image, Z-Image **[S]**) | Z-Image + ControlNet Union is a good **depth/sketch-guided** alternative |
| **Regional prompting / attention masking** | Masks the joint attention so each region attends only to its own prompt. Training-free for FLUX.1 (Chen et al. 2024) **[V]**; built into 3DIS-FLUX's detail renderer **[V]** | Reference code is CUDA/diffusers, pinned to an old diffusers commit **[V]**. Porting to MPS or MLX is engineering work | Fallback / research. Superseded for us by native bbox support |
| **Layout-to-image adapters** | GLIGEN (2023), InstanceDiffusion (CVPR 2024; per-instance boxes/masks/points/scribbles **[V]**), MIGC/MIGC++ (CVPR 2024 / TPAMI; training code unreleased **[V]**), CreatiLayout (ICCV 2025), InstanceAssemble (NeurIPS 2025; LoRA for SD3-Medium & FLUX.1 **[S]**), Laytrol (Nov 2025) **[S]** | All built on SD1.5/SDXL/SD3/FLUX.1 PyTorch. Will run on MPS slowly at best | Useful ideas; not worth porting for v1 now that FLUX 3 Klein does boxes natively |
| **LLM → layout** | LLM-grounded Diffusion (TMLR 2024, training-free, LLM writes captioned boxes) **[V]**; LayoutGPT (NeurIPS 2023) **[V]** | n/a (concept) | Adopt the idea, but use **deterministic style templates** with LLM-free jitter. Bouquets are too regular to need an LLM planner |
| **ControlNet (depth / sketch / segmentation)** | Structural guidance from a depth map or sketch | Z-Image/Qwen ControlNet Union, Krea 2 depth in mflux **[V]** | Good with the 3D route (B5) |
| **Composite, then harmonize** | Generate each species alone (easy prompts, no bleeding), cut out, place on a template, then run low-denoise img2img / "relight & blend" edit | Yes. Qwen-Image-2.1 RGBA removes the matting step **[V]** | **v1 high-fidelity mode.** Species accuracy is highest; risk is a collage look and lighting seams, fixed by a 0.3–0.5 strength img2img plus edge inpainting |
| **Per-species LoRAs** | Teach rare species | Draw Things and mflux support LoRA training for FLUX.2 klein, Z-Image, Qwen Image **[V mflux / S Draw Things]** | Later. Several stacked LoRAs bleed into each other. Better used one per region during regional inpainting |
| **IP-Adapter-style references** | Image prompt conditioning | Largely superseded by native multi-reference (FLUX 3 Klein, Qwen-Image-2.1) | Use native multi-reference instead |

### B4. Concrete v1 rendering recipe

**Mode A, single shot (default):**
1. The layout planner emits boxes in canvas coordinates for each *group* of stems (e.g. "central focal: 1 deep-red rose", "ring 1, 6 boxes: forget-me-not clusters", "collar: ivy leaves", "holder: silver posy holder with lace doily"). Merge tiny stems into cluster boxes; box-conditioned models handle 6–12 boxes far better than 30.
2. The prompt is structured, with the global style first ("Victorian tussie-mussie, soft window light, dark wood table, photorealistic, 85mm") and then per-box captions with **explicit color + species + botanical cues** ("forget-me-not: tiny five-petaled sky-blue flowers with yellow eyes").
3. Pass 1 reference photo per *uncertain* species (`renderability < threshold`) as a reference image (≤10).
4. Generate 2–4 seeds and run the verifier on each. Keep the best.

**Mode B, composite & harmonize (fallback when Mode A fails verification twice, or for low-renderability species):**
1. For each species, generate isolated RGBA blooms (Qwen-Image-2.1) or use a pre-generated, pre-verified **sprite library** of blooms per (species, color) from multiple angles. A sprite library built offline and verified once is the most dependable way to guarantee species fidelity.
2. Composite back-to-front with simple 2.5D rules: the focal bloom on top, ring blooms with radial rotation, scale by ring distance, a little drop shadow.
3. Harmonize with FLUX 3 Klein / Qwen-Image-2.1 editing at low strength ("make this a single coherent photograph, unify lighting"), then **re-verify**. Harmonization can itself change species.

### B5. 3D / procedural route (later, or as a guidance generator)

Assemble 3D flower assets in Blender (Python API) on a posy template: a hemisphere with ring placements, collision-free jitter and stem bundling. Then render **depth + per-instance ID masks** (and optionally a clay render). Feed depth to a ControlNet (Z-Image Union / Krea 2 depth in mflux **[V]**) and use the ID masks as boxes/regions. This is the 3DIS idea of "depth layout first, then render detail" **[V]**. Asset sources: Infinigen's procedural vegetation (flowers included; Princeton, Blender-based **[V: paper]**; license given as GPL in the paper and BSD-3 on the site, so check **[S]**), or commercial Geometry-Nodes flower generators (geoFlowers, Flower Generator) **[S]**. Advantages: physically plausible geometry, exact counts, and free ground-truth masks for verification. Cost: a 3D asset per species (a big curation job) and a Blender dependency. **Recommend only after v1**, starting with the 10–20 most-used species.

### B6. Verification and repair loop

1. **Find blooms:** SAM 3 takes a noun-phrase prompt such as "flower" or "rose" and returns all instances **[V: Meta]**. Weights are under Meta's SAM License; a community MLX mirror and port exist **[S]**. With box layouts, also crop each layout box.
2. **Species check:** BioCLIP 2 (MIT, ViT-L/14, trained on TreeOfLife-200M, about 214M images / 952K taxa; 96.8% zero-shot on the PlantNet benchmark **[V]**). Run it **closed-set**: score each crop against {intended species + its known confusers in `render.confusers` + "other"}. Calibrate thresholds on *generated* images, since the card does not cover synthetic or out-of-distribution input **[V]**.
3. **Color check:** the median OKLCH hue/chroma inside each mask vs the intended color bucket (red/pink/white/yellow/orange/purple/blue). This is cheap, deterministic, and catches meaning-changing errors (yellow vs red carnation).
4. **Holistic VLM check:** Qwen3-VL (4B/8B/30B-A3B MLX builds; mlx-vlm with an OpenAI-compatible server **[V/S]**). Ask per-species yes/no questions in VQAScore style (P("Yes") to "Does this image show {X}?", Lin et al. 2024, `t2v_metrics` **[V]**), plus plausibility questions ("Is this a physically plausible hand-held bouquet? Any malformed flowers?").
5. **Repair:** for each failing region, inpaint/edit only that box with the species reference image and a stronger caption. After 2 failures, switch that species to a Mode B sprite. After N total retries, either substitute a KB alternative with the same meaning (re-run the solver with that species excluded) or tell the user honestly.
6. **Accept** only when all meaning-carrying stems pass both species and color checks. Fillers and foliage get a looser check.

Offline, run the same verifier on 20–50 generations per (species, color) to fill in `render.renderability_score` and `render.confusers`. That ties Part A to Part B.

---

## Recommended v1 stack (all local, Apple Silicon)

| Stage | Choice | Notes |
|---|---|---|
| LLM (intent + prose) | A Qwen3/3.5-class 8–30B instruct model via Ollama or MLX-LM, JSON-schema constrained | Never asked for meanings, only to map text to concepts and write prose from records |
| Embeddings | Small local embedding model; numpy cosine | Thousands of strings, so no vector DB |
| KB | SQLite (schema in A2) | Built from the cataloguing agents' sources; concepts reviewed by a person |
| Solver | Python (scoring + simple beam search or ILP via OR-Tools) | Deterministic and testable |
| Layout | Style templates (posy, Biedermeier, hand-tied) | Emits boxes + structured prompt |
| Image gen | mflux: FLUX 3 Image Klein (boxes + refs); Qwen-Image-2.1 (RGBA sprites, edits) | `uv tool install --upgrade mflux` **[V]**. Check both licenses |
| Verify | SAM 3 + BioCLIP 2 (open_clip, MPS) + Qwen3-VL via mlx-vlm | |

Hardware expectation (unverified, plan for it): 32 GB+ unified memory is comfortable for an 8B LLM, a ~5.6B image model plus its text encoder, and the verifier models, loaded one at a time. With 16 GB you would load and unload per stage and use quantized (4/8-bit) weights.

---

## What to try later

1. **Sprite library + 3D layout (B5)** for guaranteed fidelity on the core 20 species.
2. **Per-species LoRAs** for meaning-rich Victorian flowers that models draw poorly (e.g. heliotrope, mignonette, sweet william, columbine, auricula), applied per region during inpainting.
3. **Learned aesthetic reranking:** score candidates with an aesthetic predictor and the VLM's "would a florist approve" judgement, and tune template jitter on that.
4. **Cascade and garden styles** once verification is reliable on posies.
5. **Bidirectional reading:** the user uploads a photo of a real bouquet, and SAM 3 + BioCLIP 2 + the KB "read" it. This uses the same parts in reverse.
6. **Other languages and source profiles** (French/Cortambert, Ottoman sélam as a rhyme-based mode).

---

## Main risks

1. **Renderability vs meaning coverage.** Many meaning-rich Victorian plants are unrenderable or easily confused (e.g. garden vs wild ranunculus, sweet pea vs pea). Measure this early; it decides how big the usable vocabulary is.
2. **Verifier reliability on synthetic images.** BioCLIP 2's 96.8% is on real PlantNet photos. Cultivar-level and color-variant distinctions on generated, overlapping blooms will be much worse. The closed-set + color + VLM ensemble reduces this but needs a hand-labeled eval set (around 200 generated bouquets).
3. **Licenses.** Qwen-Image-2.1 is Research-licensed. FLUX 3 Image Klein's Kommunity license has a $5M revenue cap. FLUX.2 [dev] and klein 9B are non-commercial. SAM 3 is under the SAM License. These are fine for a local v1, but recheck before any release.
4. **Unverified tooling claims.** mflux's FLUX 3 Klein bbox support and Qwen-Image-2.1 RGBA support are documented in its README but were not run in this research. Speed on Apple Silicon (likely tens of seconds to minutes per image at 1–2 MP) is unmeasured.
5. **Curation load.** The concept vocabulary, polarity labels and combo rules need human review. LLM-only labeling would bring back the very hallucination problem the KB exists to prevent.
6. **The negative-meaning lint depends on the source profile.** "All sources" mode will flag almost everything, because some source somewhere says something negative. Threshold design and UI wording ("one 1850s American source reads this as...") need care.

---

## Sources

Floriography
- Kate Greenaway (ill.), *Language of Flowers*, George Routledge & Sons, c.1884. Project Gutenberg #31591. Downloaded and grepped for all entries quoted above **[V]**. https://www.gutenberg.org/ebooks/31591
- Wikipedia, "Language of flowers" **[V]**. https://en.wikipedia.org/wiki/Language_of_flowers
- Wikipedia, "Nosegay" **[V]**. https://en.wikipedia.org/wiki/Nosegay
- Project cataloguing files: `/Users/jessicabonnie/Projects/language-of-flowers/research/american-books.md` (and sibling files from other agents)

Floral design
- Wikipedia, "Floral design" (elements, principles, flower types, styles) **[V]**. https://en.wikipedia.org/wiki/Floral_design
- Proportion rule (1.5–2×), secondary extension/press sources found via search; WVU Extension PDF returned 403 **[S]**. https://extension.wvu.edu/files/d/09ceadb3-6814-4c2d-9e66-2a8816a84956/wlg-700-foral-design-bloom-room-digital.pdf , https://www.homesandgardens.com/living/how-to-arrange-flowers

Image models and tooling
- Black Forest Labs, "FLUX 3 Image Klein" (Oct 15 2026) **[V]**. https://bfl.ai/announcements/flux-3-image-klein
- Black Forest Labs, "FLUX.2" announcement **[V]**. https://bfl.ai/announcements/flux-2 ; FLUX.2 klein 4B card https://huggingface.co/black-forest-labs/FLUX.2-klein-base-4B **[S]**
- Qwen-Image-2.1 README (Sep 20 2026; RGBA; 10 refs; Qwen Research License) **[V]**. https://raw.githubusercontent.com/QwenLM/Qwen-Image-2.1/main/README.md
- Qwen-Image-Edit-2509 model card (multi-image editing, built-in ControlNet conditions) **[S]**. https://huggingface.co/Qwen/Qwen-Image-Edit-2509
- mflux (MLX-native image generation; supported models/features) **[V]**. https://github.com/filipstrand/mflux
- Artificial Analysis open-weights text-to-image leaderboard **[V]**. https://artificialanalysis.ai/image/leaderboard/text-to-image/open-weights
- AIMultiple text-to-image benchmark (adherence) **[S]**. https://aimultiple.com/text-to-image-models
- Draw Things (App Store listing / downloads) **[S]**. https://apps.apple.com/us/app/draw-things-offline-ai-art/id6444050820 , https://drawthings.ai/downloads/

Layout / multi-instance control
- Chen et al., "Training-free Regional Prompting for Diffusion Transformers" (arXiv 2411.02395) and repo **[V]**. https://arxiv.org/abs/2411.02395 , https://github.com/antonioo-c/Regional-Prompting-FLUX
- Zhou et al., 3DIS-FLUX (arXiv 2501.05131) **[V]**. https://arxiv.org/abs/2501.05131
- Li et al., GLIGEN (arXiv 2301.07093, CVPR 2023). https://arxiv.org/abs/2301.07093
- Wang et al., InstanceDiffusion (CVPR 2024) **[S]**. https://github.com/frank-xwang/InstanceDiffusion
- Zhou et al., MIGC (arXiv 2402.05408) / MIGC++ (arXiv 2407.02329) **[S]**. https://github.com/limuloo/MIGC
- Zhang et al., CreatiLayout (ICCV 2025, arXiv 2412.03859) **[S]**. https://arxiv.org/abs/2412.03859
- Xiang et al., InstanceAssemble (NeurIPS 2025, arXiv 2509.16691) **[S]**. https://huggingface.co/FireRedTeam/InstanceAssemble
- Laytrol (arXiv 2511.07934) **[S]**; OverLayBench (arXiv 2509.19282) **[S]**.
- Lian et al., LLM-grounded Diffusion (TMLR 2024, arXiv 2305.13655) **[V]**. https://arxiv.org/abs/2305.13655
- Feng et al., LayoutGPT (NeurIPS 2023, arXiv 2305.15393) **[V]**. https://arxiv.org/abs/2305.15393
- Zhang et al., ControlNet (arXiv 2302.05543); Ye et al., IP-Adapter (arXiv 2308.06721); Chefer et al., Attend-and-Excite (arXiv 2301.13826). Standard references, not re-fetched.

Verification
- BioCLIP 2 model card (MIT; TreeOfLife-200M; PlantNet 96.8% zero-shot) **[V]**. https://huggingface.co/imageomics/bioclip-2 ; repo https://github.com/Imageomics/bioclip-2
- Meta, SAM 3: Segment Anything with Concepts **[V: blog summary via search]**. https://ai.meta.com/blog/segment-anything-model-3 ; arXiv 2511.16719
- Lin et al., "Evaluating Text-to-Visual Generation with Image-to-Text Generation" (VQAScore; arXiv 2404.01291; t2v_metrics) **[V]**. https://arxiv.org/abs/2404.01291
- mlx-vlm / Qwen3-VL MLX builds **[S]**. https://huggingface.co/collections/mlx-community/qwen3-vl , https://huggingface.co/lmstudio-community/Qwen3-VL-8B-Instruct-MLX-8bit
- Ollama structured outputs (JSON schema in `format`) **[V]**. https://docs.ollama.com/capabilities/structured-outputs

3D / procedural
- Raistrick et al., Infinigen (CVPR 2023, arXiv 2306.09310) **[V: abstract via search]**. https://infinigen.org/
- geoFlowers / Flower Generator (Blender Geometry Nodes, commercial) **[S]**. https://superhivemarket.com/products/geoflowers
