# Search for three "not-found-online" sources (2026-12-11)

Catalogue entries searched: `bourne-flores-poetici`, `hooper-ladies-handbook-london`,
`gumley-house-catholic-language-of-flowers`. All three are cited from Elliott 2013, Table 2.
`catalogue.yaml` has not been edited; this file records what was found so the entries can be updated.

Methods: Internet Archive advancedsearch and full-text search (the `page_production` API with `service_backend=fts`),
IA item metadata and `_djvu.txt` downloads, the legacy Google Books feed (`google.com/books/feeds/volumes`), Google Books
`books?id=` pages (the API is over quota), the HathiTrust Bib API by OCLC number, Open Library search (for OCLC numbers),
the NDL Digital API, Wayback CDX, and web search.

Some sites were blocked and were not pushed past:
- HathiTrust catalog and full-text search returned 403.
- Jisc Library Hub Discover served a Cloudflare challenge.
- Google Books `output=text`/EPUB download served a CAPTCHA.
- The WorldCat search page is rendered by JavaScript, so it gave no OCLC numbers.

---

## 1. H. Bourne, *Flores Poetici: The Florist's Manual* (1833). FOUND, full view with OCR

**Correction:** the book was published in **Boston**, not London. The imprint is "Boston: Munroe and Francis; New-York: Charles S. Francis, 1833".
The copyright notice reads "Entered … 1833, by Hermon Bourne … district of Massachusetts". The author is Hermon Bourne (b. 1800), "late editor of the
'Literary Magazine'". viii, [9]-288 pp., 73 hand-coloured engravings. No London edition turned up in any catalogue
or full-text hit; every bibliographic citation found gives Boston. Elliott's "Bourne 1833" is presumably this book.
The catalogue entry's `country: United Kingdom` should probably be `United States`.

The book contains a real vocabulary. Front matter has an "Index to Coloured Flowers" with columns *Flowers / Genera /
Interpretations / Page*, e.g. "Geranium | Pelargonium | True Friendship | 94", "Harebell | Campanula | Grief | 92".
Each plate chapter is headed "THE EMBLEM OF …".

| Repository | Identifier | Copy | Status | OCR |
|---|---|---|---|---|
| Internet Archive | [`florespoetici00bour`](https://archive.org/details/florespoetici00bour) | Chicago Botanic Garden, Lenhardt Library (biodiversity collection; this is also the BHL copy, [BHL bibliography 213179](https://www.biodiversitylibrary.org/bibliography/213179)) | Public domain, 308 images, title page present | Yes: `florespoetici00bour_djvu.txt` (OCR good; index table is readable), hOCR, PDF |
| Internet Archive | [`floristsmanual00bost`](https://archive.org/details/floristsmanual00bost) | Library of Congress, catalogued as "Florist's manual .." [Boston] 1833, 288 p. | Public domain, 304 images; the OCR has no title-page text, so the title leaf may be missing | Yes: `_djvu.txt`, hOCR, PDF |
| HathiTrust | `nyp.33433006561470` (record 008595894, OCLC 5226972) | New York Public Library | Full view | Yes (HathiTrust plain text / full-text download) |
| Google Books | `vTNEAAAAYAAJ` | NYPL (same copy as HathiTrust), digitized 2009 | Public domain, full view, PDF download | Via HathiTrust/Google |

Near misses:
- `florespoeticiflo0000bour`: Applewood Books 2002 facsimile reprint (IA, lending only).
- Opus Publications (Guilford, CT) 1988 reprint, OCLC 17210269; not in HathiTrust.
- "Flores Poetici, No. I", an essay in *Blackwood's* (Jan 1821), reprinted in Boston's *Atheneum* 1821, is unrelated.
- Google Books records `k6gDSQAACAAJ`, `2Zk5uwEACAAJ` and `vV0hzQEACAAJ` are metadata only.

---

## 2. Lucy Hooper (ed.), *The Ladies' Hand-book of the Language of Flowers* (London: H. G. Clarke, 1844) and 1849 Noble reissue. FOUND, both editions

### 1844 Clarke edition: full view on Google Books (BL copy)
- **Google Books `qeZhAAAAcAAJ`**: "The Ladies' Hand-Book of the Language of Flowers. Edite[d] by L. H.", 1844,
  author given as "Lucy HOOPER (of Newburyport, Mass.)". **Original from the British Library**, digitized 23 Apr 2015.
  The page JSON shows `is_public_domain: true`, `can_download_pdf: true`, `can_download_epub: true`, `has_scanned_text: true`.
  https://books.google.com/books?id=qeZhAAAAcAAJ
  - OCR text: the EPUB download (Google's OCR text) and PDF are offered, but scripted download hit a CAPTCHA, so this
    has to be **fetched by hand in a browser**: "Download EPUB" gives the OCR text, "Download PDF" gives the images.
  - Imprint not seen on the scan (the CAPTCHA blocked page views). The BL *General Catalogue* entry (OCR on IA) reads
    "The Ladies' Hand-Book of the language of Flowers. Edited by L. H. London, 1844". That matches this BL scan's title.
- Metadata-only Google record for the same edition: `BpGc0QEACAAJ`: "The Ladies' Hand-book of the Language of
  Flowers", ed. Lucy Hooper, "H. G. Clarke and Company, 66, Old Bailey, 1844", **59 pages**. This confirms publisher and extent.

### 1849 T. Noble stereotype reissue: full view at NDL (Japan), images only
- **National Diet Library Digital Collections, PID 3947838** (DOI 10.11501/3947838), International Library of
  Children's Literature, Winnington-Ingram Collection, call no. VZ1-667. "The Language of flowers, and alphabet of floral
  emblems. London: T. Noble, 1849. 59 p., [4] leaves of plates: ill. (some col.); 13 cm."
  - The page count (59 pp.) matches the 1844 Clarke edition, which supports the "stereotype reissue" description.
  - Access: `permission.rule = internet`, rights code `pdm` (public domain mark). 42 images, which appear to be openings.
  - **No OCR** (`fulltextPath` is null). Images are available through IIIF: https://dl.ndl.go.jp/api/iiif/3947838/manifest.json
  - Viewer: https://dl.ndl.go.jp/pid/3947838 ; exhibition page with description: https://www.kodomo.go.jp/ingram/e/section5/detail05_01_06.html
    The description reads: "Within monochromic frames, each representing a different plant, the names of flowers and their symbolic meanings are listed."
- Google Books `KUiTmQEACAAJ` (Noble 1849, 59 pp.) is metadata only.

### Clarke "Ladies' Hand-book" series
- Clarke series lists in the IA copies [`krl00394033`](https://archive.org/details/krl00394033) (1844) and
  [`krl00394034`](https://archive.org/details/krl00394034) (1843), *Ladies' Hand-book of Knitting, Netting and Crochet*, cover
  fancy needlework, Berlin wool, knitting, plain needlework, baby linen, embroidery on muslin, millinery, haberdashery
  and toilet. **The language-of-flowers volume is not in either list.** No other Clarke-series printing with the vocabulary turned up.
- J. S. Redfield of New York reprinted several Clarke Ladies' Hand-books in 1844 (IA McGill copies, e.g.
  `McGillLibrary-rbsc_bourke_ladies_handbook_TT750L321844-20226`). No Redfield *Language of Flowers* was found.
- The only other Clarke flower book on IA is H. G. Adams, *Flowers: their Moral, Language, and Poetry* (H. G. Clarke, [1845]),
  `flowerstheirmora00adam`. It is already in the catalogue as `adams-hg-flowers-moral-language-poetry` and is a different work.

### Near misses and different works with similar titles
- Robert Tyas's *Hand-Book of the Language of Flowers* (London: Tyas, 1839; "new edit." 1843; later Routledge) is
  advertised in Tyas hand-book series lists (IA `handbookofcarvin00unse`, `anglershand-book00londrich`, `b21530427`).
  It was reprinted in New York by James Langley in 1844 ("Popular Hand-Books … 5. Hand-Book of the Language of Flowers", *Merchants' Magazine* 1844).
  This is a different series and likely related to `tyas-handbook-language-sentiment`, not to Hooper.
- *The Ladies' Handbook of the Language of Flowers & Precious Stones* (1890) is the Mazawattee item, already catalogued separately.
- An IA full-text hit in *Ralph Waldo Emerson: a descriptive bibliography* (Myerson 1982) cites "p. 139: The Ladies'
  Hand-Book of the Language of Flowers, ed. Lucy Hooper". The item is lending-only, so the context could not be read.
  It may record an Emerson poem printed in some edition of this book.
- Hooper's American *Lady's Book of Flowers and Poetry* (Riker 1842 and later) is on IA and HathiTrust and is already catalogued.
  Whether the London *Hand-book* vocabulary comes from it has not been checked; the 1844 BL scan would settle this.
- J. A. & U. P. James (Cincinnati), *The Language of Flowers: and Alphabet of Floral Emblems*, 1854, 128 pp.
  (Google `dN1KvgAACAAJ`, metadata only). It has a similar title; whether it shares a text with the Noble issue is unknown.

---

## 3. *The Catholic Language of Flowers*, by the Young Ladies of Gumley House (London: Burns and Lambert, 1861). TRANSCRIPTION FOUND, no scan

No page scan was found on IA, Google Books (record `8z3pMgAACAAJ`: Burns and Lambert 1861, **166 pages**, no
preview, not public domain per Google) or HathiTrust (could not query directly; no record surfaced in web search).

**Full online transcription (complete text, no images):** David M. Cheney's *Catholic Cornucopia*, "The Catholic
Language of Flowers", http://www.cathcorn.org/clof/ ("This online edition is based on the original print edition,
published in 1861. Online Edition Copyright David M. Cheney, 2019.")
- **cathcorn.org no longer resolves (DNS failure).** Search engines list a copy under
  `https://www.catholic-hierarchy.org/cathcorn.org/clof/…`, but those URLs returned 404 when checked.
- **The Wayback Machine has the whole site** (captures from 2019–2020 and 2024):
  - Index: http://web.archive.org/web/20241005070112/https://www.cathcorn.org/clof/
  - Pages: `ded.html` (Dedication), `reader.html` (To the Reader), `preface.html`, `post.html` (Postscript),
    `jesus.html` (poem), and letter pages `a b c d e f g h i j l m n o p r s t u v w y .html`, all captured with status 200
    (e.g. http://web.archive.org/web/20200927015246/http://www.cathcorn.org/clof/a.html).
  - Title page as transcribed: "London: Burns and Lambert, 17 Portman Street, And 63 Paternoster Row. MDCCCLXI."
  - The entry format is: name, "—", meaning; then the Latin name and natural order; then a devotional paragraph. Examples:
    "White (false) Acacia,—Devotion to Mary (Robinia pseudacacia: Nat. Order, Leguminosæ)", "Adder's-Tongue,—Detraction".
    About 266 entries were counted on the 20 letter pages fetched (A–V). W and Y were captured but not fetched here
    because of Wayback throttling.
  - The site index lists "Index of Flowers" and "Index of Significations", but they are not linked as separate captured pages.
  - Copyright: the 1861 text is public domain, but the site claims copyright for the online edition (2019). Treat the transcription as
    a third-party source and check it against a scan where possible.

Evidence of other editions:
- An American issue appears in **Sadlier's Catholic Directory** book lists for 1870–1873: "THE CATHOLIC LANGUAGE OF FLOWERS …
  1 25". This suggests a D. & J. Sadlier (New York) issue or import at $1.25. IA items: `catholic-directory-1870`,
  `catholic-directory-1871`, `SadliersCatholicDirectory1872`, `SadliersCatholicDirectory1873`. No digitized copy of a
  Sadlier edition was found.
- Burns & Lambert / Burns, Oates advertisements still listed it in 1868: "Catholic Language of Flowers. By the Young
  Ladies of Gumley House … cloth, 2s. 6d.; cloth gilt, 3s. 6d." (IA `keighleyhalland00kinggoog`,
  `coventprizebook00cgoog`, `lifesfrancisass00bonagoog`).
- *Bookman's Price Index* (IA `bookmanspriceind0026unse`) records a hand-coloured London 1861 copy sold by Kraus. The plates
  are hand-coloured, so the transcription lacks the illustrations.

Still to try (needs a browser or institutional access): the HathiTrust catalog in a browser (title search),
Jisc Library Hub Discover (holding libraries, e.g. BL, Bodleian, RHS Lindley), and the BL Explore catalogue for
a shelfmark that might have been Google-digitized under another title form.
