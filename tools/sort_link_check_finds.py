#!/usr/bin/env python3
"""Apply the sorting decisions for the browser sweep's unmatched finds
(research/link-check-unmatched.tsv, from tools/merge_link_check.py) to
research/catalogue.yaml, and write research/link-check-sorting.md recording each decision.

Each find was identified first through an official API: HathiTrust Bib API, Internet Archive
metadata, Europeana Record API (public demo key). Fields come from those records; nothing is
filled in from guesswork. Where an identification is a judgment call, the note says so.
Idempotent: a URL already in the catalogue is not added again.

    uv run python tools/sort_link_check_finds.py
"""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_link_check import CAT, ROOT, norm_url, save  # noqa: E402

DAY = "2026-12-11"
SRC = "manual-link-check-results.tsv"
API = {"eu": f"[V] Europeana Record API {DAY}; found in the browser sweep of Europeana search results",
       "ht": f"[V] HathiTrust Bib API {DAY}; found in the browser sweep",
       "ia": f"[V] Internet Archive metadata API {DAY}; BHL Language of Flowers collection, found in the browser sweep",
       "gb": f"browser check {DAY}: Google Books full view, found in the browser sweep"}


def cp(url, repo, fmt="scans", verified=True, how="eu", holding=None, note=None):
    c = {"repository": repo, "url": url, "format": fmt, "verified": verified}
    if holding:
        c["holding_library"] = holding
    c["check_note"] = API[how] + (f". {note}" if note else "")
    return c


def eu(url, fmt="record", note=None, holding=None):
    return cp(url, "Europeana", fmt, True, "eu", holding, note)


def ht(rec, htids, note=None):
    out = [cp(f"https://catalog.hathitrust.org/Record/{rec}", "HathiTrust", "scans+ocr", True, "ht", note=note)]
    out += [cp(f"https://babel.hathitrust.org/cgi/pt?id={h}", "HathiTrust", "scans+ocr", True, "ht")
            for h in htids]
    return out


def ia(ident, bhl=None):
    out = [cp(f"https://archive.org/details/{ident}", "Internet Archive", "scans+ocr", True, "ia")]
    if bhl:
        out.append(cp(f"https://www.biodiversitylibrary.org/bibliography/{bhl}", "Biodiversity Heritage Library",
                      "scans+ocr", "unknown", "ia", note="BHL record (BHL blocks scripts; listed by the browser sweep)"))
    return out


def gb(gid, note=None):
    return cp(f"https://books.google.com/books?id={gid}", "Google Books", "scans", True, "gb", note=note)


def ed(year, place, publisher, copies, note=None):
    e = {"year": year, "place": place, "publisher": publisher}
    if note:
        e["note"] = note
    e["copies"] = copies
    return e


def work(id, title, authors, language, country, first, type, has_dict, editions, relations=(), notes=None,
         title_english=None):
    w = {"id": id, "title": title}
    if title_english:
        w["title_english"] = title_english
    w.update({"authors": [{"name": n, "role": r} for n, r in authors], "language": language, "country": country,
              "first_published": first, "type": type, "has_dictionary": has_dict,
              "relations": [dict(zip(("type", "target", "note"), r)) for r in relations],
              "editions": editions, "links": [], "notes": notes, "sources": [SRC]})
    return w


# --- New copies or editions of works already in the catalogue --------------------------------
# (work id, edition year to attach to or None for a new edition, new-edition fields, copies, row note)
ADD = [
    ("faucon-nouveau-langage-des-fleurs", None, ("1860", None, None, "Google Books lists the title as 'Le langage des fleurs'"),
     [gb("Y7EUAAAAQAAJ")], "Faucon 1860"),
    ("jazmin-lenguaje-de-las-flores", None, ("1870", "Barcelona", "M. Saurí", "Earliest edition found so far"),
     ht("007968542", ["wu.89010322279"]), "Jazmín 1870"),
    ("latour-langage-des-fleurs", None, ("[1834?]", "Paris", "Audot", None),
     ht("100206246", ["uc1.c032495628"]), "La Tour [1834?]"),
    ("latour-langage-des-fleurs", None, ("[1868?]", "Paris", "Garnier frères", None),
     ht("103031163", ["nyp.33433010839698"]), "La Tour [1868?]"),
    ("latour-langage-des-fleurs", "1858", None, ht("008976049", ["njp.32101068974706"],
     note="Paris: Garnier frères, 1858"), "La Tour 1858"),
    ("zaccone-nouveau-langage-des-fleurs", None, ("1855", "Paris", "V. Lecou", None),
     ht("100206245", ["uc1.c034971845", "coo1.ark:/13960/t2p63c62z"]), "Zaccone 1855"),
    ("zaccone-nouveau-langage-des-fleurs", None, ("1858", "Paris", "L. Hachette et Cie", None),
     ht("008598055", ["nyp.33433010841678"]), "Zaccone 1858"),
    ("zaccone-nouveau-langage-des-fleurs", None, ("1887", "Paris", "Librairie Hachette et Cie", None),
     ht("102674439", ["hvd.32044124244708"]), "Zaccone 1887"),
    ("symanski-selam", "[1821]", None, ht("007374662", ["uc1.b3104034"]), "Symanski [1821]"),
    ("shoberl-language-of-flowers", "1835", None, ht("100910291", ["chi.15914160"]), "Shoberl 1835"),
    ("osgood-poetry-of-flowers", None, ("1860", "New York", "Derby & Jackson", None),
     ia("poetryofflowersf00osgo_0", 151881), "Osgood 1860"),
    ("willcocks-flora-poetica", "1834", None, ia("florapoetica00will", 158569), "Willcocks 1834"),
    ("mayo-fables-of-flora", "1844", None, ia("fablesflora00lang", 160094), "Fables of Flora 1844 (Lowell: Powers & Straw)"),
    ("marcus-ward-garland-of-the-year", "[1873]", None, ia("garlandyearmont00hulm", 160187), "Garland of the Year [1873]"),
    ("charlotte-elizabeth-floral-biography", None, ("1848", "London", "Seeleys",
     "Title of this edition: 'Chapters on flowers'"), ia("chaptersonflower00char", 219602), "Charlotte Elizabeth 1848"),
    ("hostein-flore-des-dames", "1840", None, ia("floredesdames00jacq", 160075),
     "Flore des dames 1840 (Paris: P. J. Loss; IA catalogues it under Jacquemart)"),
]

# Europeana mirrors of BHL titles. Each Europeana record's date is that of the only BHL
# 'Language of flowers' scan of that year on the Internet Archive, so it is attached to that
# copy's edition, marked unverified (BHL blocks scripts, so the title id can't be confirmed).
BHL_BY_YEAR = [
    ("https://www.europeana.eu/item/08711/https___www_biodiversitylibrary_org_item_120053", "1834", "mobot31753000460664", "bhl.title.58616"),
    ("https://www.europeana.eu/item/08711/https___www_biodiversitylibrary_org_item_268494", "1852", "languageflowers00h", "bhl.title.160087"),
    ("https://www.europeana.eu/item/08711/https___www_biodiversitylibrary_org_item_214153", "1862", "languageflowers00", "bhl.title.122731"),
    ("https://www.europeana.eu/item/08711/https___www_biodiversitylibrary_org_item_268435", "1865", "languageflowers00ildr", "bhl.title.160068"),
    ("https://www.europeana.eu/item/08711/https___www_biodiversitylibrary_org_item_269187", "1874", "languageflowers00ildra", "bhl.title.160559"),
]

E = "https://www.europeana.eu/item/"
IMAGO = "IMAGO (Emilia-Romagna)"
NEW = [
    # Books
    work("langage-et-embleme-des-fleurs-1835", "Langage et emblème des fleurs", [], "French", "France", "1835", "book", "yes",
         [ed("1835", None, None, [gb("mBIPP9b7LIkC")])]),
    work("reinhold-neueste-blumensprache", "Die neueste Blumensprache, nebst der bisherigen…", [("Guido Reinhold", "author")],
         "German", "Germany", "1838", "book", "yes", [ed("1838", None, None, [gb("sq5WAAAAcAAJ")])]),
    work("latour-blumensprache-symbolik-des-pflanzenreichs", "Die Blumensprache, oder Symbolik des Pflanzenreichs",
         [("Louise Cortambert [Charlotte de La Tour]", "author")], "German", "Germany", "1820", "book", "yes",
         [ed("1820", "Berlin", "K. A. Stuhr", ht("009707978", ["hvd.hxjrts"]) + [gb("qZQBAAAAYAAJ")])],
         relations=[("translation-of", "latour-langage-des-fleurs", "'nach dem Französischen der Frau Charlotte de Latour'; "
                     "the earliest German translation of La Tour found so far")]),
    work("neue-vollstandige-blumensprache-1850", "Neue vollständige Blumensprache: der Liebe und Freundschaft…", [],
         "German", "Germany", "1850", "book", "yes", [ed("1850", None, None, [gb("_m-KNkWih6YC")])],
         relations=[("related-to", "neue-vervollstandigte-blumensprache", "similar title; compare the texts before merging")]),
    work("aue-neueste-auserwahlte-blumensprache", "Neueste und auserwählte Blumensprache in kleinen Denkversen und Sinngedichten",
         [("Alfred von der Aue", "author")], "German", "Germany", "1842", "book", "yes",
         [ed("1842", "Anclam", "W. Dietze", [gb("2McyAQAAMAAJ")] + ht("011816988", ["inu.30000121025161"]))]),
    work("lenguaje-de-las-flores-rosa-bouret", "Lenguaje de las flores, conteniendo el símbolo y lenguaje de las flores, su historia, "
         "cultivo, y modo de escribir…", [], "Spanish", "France", "[18--?]", "book", "yes",
         [ed("[18--?]", "Paris", "Librería de Rosa y Bouret", ht("100594023", ["osu.32435068931898"]))],
         relations=[("related-to", "latour-lenguaje-de-las-flores", "Paris Spanish-language publisher; check whether it is the La Tour translation")]),
    work("querists-birthday-book", "The Querist's Birthday Book, Language of Flowers, and Confession Album", [("Querist", "author")],
         "English", "United Kingdom", "1882", "book", "likely", [ed("1882", None, None, [eu(E + "9200143/BibliographicResource_2000069492971",
         holding="Bodleian Library")])]),
    work("neueste-blumensprache-taschenbuch-plotz", "Neueste Blumensprache. Taschenbuch für Jungfrauen und Jünglinge",
         [("Wilhelm Plötz", "printer")], "German", "Germany", "first half of the 19th century", "book", "likely",
         [ed("first half of the 19th century", None, None, [eu(E + "2064130/Museu_ProvidedCHO_museum_digital_16954__technical_number_",
         note="museum-digital object record; title translated in the Europeana listing")])],
         relations=[("related-to", "neueste-blumensprache-1860", "similar title")]),
    work("blumensprache-oder-1843-nkcr", "Blumensprache, oder … (title truncated in the record)", [], "German", "Bohemia", "1843",
         "book", "unknown", [ed("1843", None, None, [eu(E + "92004/object_NKCR__49_G_000151_05CRUD5",
         holding="National Library of the Czech Republic (Manuscriptorium)")])]),
    work("freut-euch-des-lebens-universal-ratgeber", "Freut euch des Lebens! Oder: Wollen wir lachen und fröhlich seyn? "
         "Ein Universal-Ratgeber…", [], "German", "Austria", "undated", "book", "unknown",
         [ed("undated", None, None, [eu(E + "1321/https___id_kulturpool_at_936ee0a6_a406_4437_bed6_e15054899e8d_cho",
         fmt="scans", holding="Austrian National Library (ABO)")])],
         notes="Household miscellany; matched 'language of flowers', so it probably has a flower-language section."),
    work("howitt-floral-gems", "Floral Gems", [("Mary Howitt", "author")], "English", "United States", "1851", "book", "unknown",
         [ed("1851", "New York", "C. P. Huestis & Cozans", ia("floralgems00howi", 160098))]),
    work("seeley-flower-emblems", "Flower Emblems, or, The Seasons of Life. Selections in prose and verse from various authors",
         [("Seeley, Jackson & Halliday", "publisher")], "English", "United Kingdom", "1871", "book", "unknown",
         [ed("1871", "London", "Seeley, Jackson, and Halliday", ia("floweremblemsse00seel", 169414))]),
    work("poetic-garland-garland-of-julia", "The Poetic Garland: in imitation of the celebrated Garland of Julia",
         [("Duke de Montausier (attributed)", "author")], "English", "United Kingdom", "[1825]", "book", "no",
         [ed("[1825]", "London", "T. Griffiths", ia("poeticgarland00mont", 169349))],
         relations=[("related-to", "frain-guirlande-de-julie", "English imitation of La Guirlande de Julie")]),
    # Plant-lore, religious symbolism, fortune-telling
    work("thiebaud-marie-dans-les-fleurs", "Marie dans les fleurs: ou, Reflet symbolique des priviléges…", [("Thiébaud", "author")],
         "French", "France", "1867", "plant-lore", "unknown", [ed("1867", None, None, [gb("g4FLAAAAIAAJ")])],
         notes="Marian flower symbolism."),
    work("veritable-langage-des-fleurs-plus-grande-dame", "Le véritable langage des fleurs interprété en l'honneur de la plus "
         "grande Dame de l'univers", [], "French", "France", "1867", "plant-lore", "likely",
         [ed("1867", "Paris; Bruxelles", "Librairie catholique de Périsse frères", ht("001999776", ["mdp.39015042542467"]))],
         notes="Marian flower symbolism."),
    work("belmont-dictionnaire-de-la-rose", "Dictionnaire historique et artistique de la rose…", [("Abel Belmont", "author")],
         "French", "France", "1896", "plant-lore", "unknown", [ed("1896", None, None, [gb("4wDFaL53uPEC")])]),
    work("arlia-rose-e-viole", "Rose e viole; canti e leggende popolari di varie nazioni raccolte e tradotte",
         [("Costantino Arlía", "author")], "Italian", "Italy", "1866", "plant-lore", "unknown",
         [ed("1866", "Torino", "Tipografia G. Favale e Comp.", ia("roseeviole00arli", 158668))]),
    work("trismegiste-bibliotheque-du-destin", "Bibliothèque du Destin. Oracle-horoscope des demoiselles…",
         [("Johannes Trismégiste (pseud.)", "author")], "French", "France", "1870", "plant-lore", "unknown",
         [ed("1870", None, None, [gb("IRxkAAAAcAAJ")])], notes="Fortune-telling book that matched 'langage des fleurs'; "
         "check for a flower section.", relations=[("related-to", "langage-des-fleurs-livre-du-destin-1841", "fortune-telling genre")]),
    work("la-grange-grand-livre-du-destin", "Le grand livre du destin: répertoire général des sciences occultes…",
         [("A.-Frédéric de La Grange", "author")], "French", "France", "1850", "plant-lore", "unknown",
         [ed("1850", "Paris", "Lavigne", ht("103036298", ["nyp.33433061819177"]))],
         notes="Occult compendium that matched 'langage des fleurs'; may have a flower-oracle section."),
    # Precursors
    work("la-recreation-devis-mignardise-amoureuse", "La Recreation, devis et mignardise amoureuse, contenant plusieurs blasons…",
         [], "French", "France", "c. 1560", "precursor", "partial",
         [ed("c. 1560", None, None, [eu(E + "9200519/ark__12148_btv1b10037901v", fmt="scans", holding="Bibliothèque nationale de France")])],
         notes="Contains 'Blason des herbes, arbres et fleurs' and 'Blason du bouquet' (Europeana description): Renaissance "
               "flower blasons, a precursor of the dictionaries."),
    work("raczynski-malerische-reise-osmanischen-reichs", "Malerische Reise in einigen Provinzen des Osmanischen Reichs. "
         "Aus dem Polnischen des Herrn…", [], "German", "Austria", "1825", "precursor", "unknown",
         [ed("1825", None, None, [eu(E + "1321/https___id_kulturpool_at_63286120_8a18_4cc3_ada5_a0aca3c32f0e_cho", fmt="scans",
             holding="Austrian National Library (ABO)")]),
          ed("1828", None, None, [eu(E + "1321/https___id_kulturpool_at_e06ddc71_9fe3_4b1d_b805_3e66a08a319f_cho", fmt="scans",
             holding="Austrian National Library (ABO)")])],
         notes="Travel account of the Ottoman Empire, translated from Polish (probably Edward Raczyński's; the title is truncated "
               "in the record). Matched 'language of flowers', likely for a description of the selam."),
    # Ephemera: trade cards, decorative art, calendars, games
    work("courbe-rouzet-langage-des-fleurs-cards", "Langage des Fleurs (Courbe-Rouzet trade cards)",
         [("Courbe-Rouzet", "printer")], "French", "France", "1880-1900", "ephemera", "partial",
         [ed("1880-1900", None, "Courbe-Rouzet", [eu(E + "1542/IMA000437" + n, holding=IMAGO) for n in
             ("23", "24", "25", "26", "27", "28", "29", "30")],
             note="Each card pairs flowers with meanings (e.g. Géranium: Estime, Fidélité; If: Tristesse)")]),
    work("saint-denis-langage-des-fleurs-card", "Grands Magasins de la Ville de Saint-Denis: Langage des Fleurs",
         [("F. Appel", "printer")], "French", "France", "1860-1890", "ephemera", "partial",
         [ed("1860-1890", None, None, [eu(E + "1542/IMA00034301", holding=IMAGO)], note="Pensée: 'Je pense…'")]),
    work("carte-reclame-langage-des-fleurs-muguet", "Carte réclame: Langage des fleurs / Muguet / Retour du bonheur", [],
         "French", "France", "undated", "ephemera", "partial",
         [ed("undated", None, None, [eu(E + "03919/public_mistral_joconde_fr_ACTION_CHERCHER_FIELD_1_REF_VALUE_1_5002E000102",
             holding="Joconde (French museums)")])]),
    work("cappiello-langage-des-fleurs-furniture", "Le langage des fleurs (chairs and armchairs, Mobilier national)",
         [("Leonetto Cappiello", "designer")], "French", "France", "undated (Cappiello 1875-1942)", "ephemera", "partial",
         [ed("undated", None, None, [eu(E + "957/GMT_" + n, holding="Mobilier national") for n in
             ("27640_001", "27640_002", "27640_003", "27640_004", "27640_005", "27640_006",
              "27639_001", "27639_002", "27639_004")],
             note="Each piece is upholstered with a flower and its meaning (Iris: message; Tilleul: amour conjugal; "
                  "Acacia: amour platonique; …). GMT 27640-006's card is mis-titled 'Acacia'.")]),
    work("liebig-blumensprache-cards", "Blumensprache (Liebig trade-card series)", [("Liebig", "publisher")], "German", "Germany",
         "1889-1898", "ephemera", "partial",
         [ed("1889/1892", None, None, [eu(E + "2064109/Museu_ProvidedCHO_Spielzeugmuseum_der_Stadt_N_rnberg__Museum_Lydia_Bayer__6154__Datensatz_",
             holding="Spielzeugmuseum Nürnberg")]),
          ed("1898", None, None, [eu(E + "2064109/Museu_ProvidedCHO_Spielzeugmuseum_der_Stadt_N_rnberg__Museum_Lydia_Bayer__55490__Datensatz_",
             holding="Spielzeugmuseum Nürnberg")], note="Series 'Blumensprache IV'")]),
    work("blumensprache-card-game-1925", "Blumensprache (card game: Kavalier und Dame)", [], "German", "Germany", "1925-1935",
         "ephemera", "unknown", [ed("1925-1935", None, None, [eu(E + "2064109/Museu_ProvidedCHO_Spielzeugmuseum_der_Stadt_N_rnberg__Museum_Lydia_Bayer__42677__Datensatz_",
         holding="Spielzeugmuseum Nürnberg")])]),
    work("payne-damen-almanach-1888", "A. H. Payne's Damen-Almanach 1888", [("A. H. Payne", "publisher")], "German", "Germany",
         "1888", "ephemera", "unknown", [ed("1888", "Leipzig", "A. H. Payne", [eu(E + "2064109/Museu_ProvidedCHO_Spielzeugmuseum_der_Stadt_N_rnberg__Museum_Lydia_Bayer__30637__Datensatz_",
         holding="Spielzeugmuseum Nürnberg")])], notes="Small calendar; matched 'language of flowers'."),
    work("falbalas-et-fanfreluches-1922-langage-des-fleurs", "Falbalas et Fanfreluches: almanach des modes … pour 1922: "
         "Le langage des fleurs (plate)", [], "French", "France", "1922", "ephemera", "unknown",
         [ed("1922", None, None, [eu(E + "90402/RP_P_2009_1933_10", fmt="scans", holding="Rijksmuseum")])]),
    work("flower-language-film-1909", "Le langage des fleurs (film scenario with photograms)", [], "French", "France", "1909",
         "ephemera", "no", [ed("1909", None, None, [eu(E + "9200519/ark__12148_btv1b6402586h", fmt="scans",
         holding="Bibliothèque nationale de France")])]),
    work("illustrated-language-of-flowers-birthday-book", "The Illustrated Language of Flowers Birthday Book (title truncated)",
         [], "English", "United Kingdom", "undated", "book", "likely",
         [ed("undated", None, None, [eu(E + "2059209/3760_11184558274_e891f1730e_o_jpg", fmt="scans",
             holding="British Library (Flickr image)", note="One illustration only; compiler's name truncated in the listing")])]),
    # Music
    work("langage-des-fleurs-ariette-1845", "Le langage des fleurs: ariette", [], "French", "France", "1845", "ephemera", "no",
         [ed("1845", None, None, [eu(E + "1488/item_J7TZMWCPE6R2D37BHTTURMGYJFLOYMR2", fmt="scans",
             holding="Bayerische Staatsbibliothek")])]),
    work("concone-langage-des-fleurs-op26", "Le langage des fleurs, Op. 26", [("Giuseppe Concone", "composer")], "French",
         "France", "undated", "ephemera", "no",
         [ed("undated", None, None, [eu(E + "2059210/data_sounds_http___imslp_org_wiki_Le_langage_des_fleurs__Op_26__Concone__Giuseppe_",
             fmt="scans", holding="IMSLP")])]),
    work("schubert-langage-des-fleurs-op261", "Le Langage des Fleurs, Op. 261", [("Camille Schubert", "composer")], "French",
         "France", "undated", "ephemera", "no",
         [ed("undated", None, None, [eu(E + "2059210/data_sounds_http___imslp_org_wiki_Le_Langage_des_Fleurs__Op_261__Schubert__Camille_",
             fmt="scans", holding="IMSLP")])]),
    work("saint-aubin-langage-des-fleurs-bouquet-symbolique", "Le Langage des fleurs, bouquet symbolique, hommage aux dames",
         [("B. de Saint-Aubin", "author and composer")], "French", "France", "1858", "ephemera", "likely",
         [ed("1858", None, None, [eu(E + "794/ark__12148_bpt6k54364053", fmt="scans+ocr",
             holding="Bibliothèque nationale de France (Gallica)")])]),
    work("lenguaje-de-las-flores-ramillete-musical-1866", "El lenguaje de las flores: ramillete musical para piano", [],
         "Spanish", "Spain", "1866", "ephemera", "no",
         [ed("1866", None, None, [eu(E + "2022717/bnesearch_detalle_bdh0000166603", fmt="scans",
             holding="Biblioteca Nacional de España", note="Includes a poem")])]),
    work("jacinto-de-oriente-lenguaje-de-las-flores-1897", "Jacinto de Oriente: Lenguaje de las flores, álbum de baile para piano",
         [], "Spanish", "Spain", "1897", "ephemera", "no",
         [ed("1897", None, None, [eu(E + "2022717/bnesearch_detalle_bdh0000058495", fmt="scans",
             holding="Biblioteca Nacional de España")])]),
]

SKIPPED = {
    E + "2022703/pages_Main_idt_44141": "postcard; the record id was truncated in the paste (Europeana API rejects it). Find it again in a browser.",
    E + "08711/https___www_biodiversitylibrary_org_item_289033": "BHL 'The language of flowers', dated 1890/1910: several BHL scans fit; open in a browser.",
    E + "08711/https___www_biodiversitylibrary_org_item_268511": "BHL 'The language of flowers', dated 1800/1899: several BHL scans fit; open in a browser.",
    E + "2064109/Museu_ProvidedCHO_Spielzeugmuseum_der_Stadt_N_rnberg__Museum_Lydia_Bayer__16920__Datensatz_": "out of scope: scrap picture of girls picking flowers.",
    E + "15510/_MV_43_716": "out of scope: wedding dresses and bridal wreath custom (Volkskundemuseum Wien), not floriography.",
    "https://archive.org/details/mobot31753000795747": "out of scope for the catalogue: Redouté, Les Liliacées, image data (see research/manual-ocr-sources.md).",
}


def main():
    text = CAT.read_text(encoding="utf-8")
    header = "".join(line for line in text.splitlines(True) if line.startswith("#"))
    works = yaml.safe_load(text)
    by_id = {w["id"]: w for w in works}
    present = {norm_url(c["url"]) for w in works for e in w.get("editions", []) for c in e.get("copies", [])}
    log = []

    def fresh(copies):
        new = [c for c in copies if norm_url(c["url"]) not in present]
        present.update(norm_url(c["url"]) for c in new)
        return new

    for wid, year, new_ed, copies, label in ADD:
        w = by_id[wid]
        copies = fresh(copies)
        log.append(f"| {label} | {'edition ' + year if year else 'new edition ' + new_ed[0]} of `{wid}` |")
        if not copies:
            continue
        if year:
            target = next(e for e in w["editions"] if e.get("year") == year)
            if wid == "latour-langage-des-fleurs" and year == "1858":
                target["place"], target["publisher"] = target.get("place") or "Paris", target.get("publisher") or "Garnier frères"
        else:
            target = ed(*new_ed[:3], [], new_ed[3])
            w["editions"].append(target)
        target["copies"].extend(copies)
        if SRC not in w["sources"]:
            w["sources"].append(SRC)

    for url, year, ident, doi in BHL_BY_YEAR:
        for w in works:
            for e in w.get("editions", []):
                if any(f"archive.org/details/{ident}" == norm_url(c["url"]).replace("www.", "") for c in e["copies"]):
                    log.append(f"| BHL 'The language of flowers' ({year}) | probable copy of `{w['id']}` (IA {ident}); unverified |")
                    for c in fresh([cp(url, "Europeana", "record", "unknown", "eu",
                                       note=f"mirror of BHL {doi} (https://doi.org/10.5962/{doi}); matched to IA {ident} "
                                            f"as the only BHL 'Language of flowers' scan dated {year}; confirm in a browser")]):
                        e["copies"].append(c)

    for w in NEW:
        log.append(f"| {w['title'][:70]} | new {w['type']} `{w['id']}` ({w['language']}, {w['first_published']}) |")
        if w["id"] in by_id:
            continue
        w["editions"] = [dict(e, copies=fresh(e["copies"])) for e in w["editions"]]
        works.append(w)
        by_id[w["id"]] = w

    save(works, header)
    md = ["# Sorting the browser sweep's unmatched finds", "",
          f"Generated by `tools/sort_link_check_finds.py` ({DAY}). The finds came from the Claude Desktop sweep "
          "(`research/manual-link-check-results.tsv`); `tools/merge_link_check.py` attached the ones it could match by "
          "catalogue id and listed the rest in `research/link-check-unmatched.tsv`. Each was then identified through an "
          "official API (HathiTrust, Internet Archive, Europeana).", "", "| Find | Decision |", "|---|---|", *log, "",
          "## Not added", "", *[f"- {u}: {why}" for u, why in SKIPPED.items()], ""]
    (ROOT / "research/link-check-sorting.md").write_text("\n".join(md), encoding="utf-8")
    print(f"{len(log)} decisions applied; {len(SKIPPED)} left out", file=sys.stderr)


if __name__ == "__main__":
    main()
