-- Language-of-flowers knowledge base (SQLite).
-- Built by kb/build.py from kb/seed/*.yaml plus locally extracted source tables
-- (data/derived/*.csv). See kb/README.md for the design.

PRAGMA foreign_keys = ON;

-- A historical work (one edition where known) that assigns meanings.
CREATE TABLE source (
    id            TEXT PRIMARY KEY,      -- e.g. 'greenaway-1884'
    short_name    TEXT NOT NULL,         -- column label used by Elliott 2013, Table 2
    author        TEXT,
    title         TEXT NOT NULL,
    year          TEXT,                  -- as printed, e.g. '[1819]', 'c.1877'
    place         TEXT,
    publisher     TEXT,
    language      TEXT NOT NULL,         -- ISO 639-1
    catalogue_id  TEXT,                  -- id in research/catalogue.yaml
    notes         TEXT
);

-- A taxon, as identified by a modern authority (Elliott's footnotes, for now).
CREATE TABLE plant (
    id                  TEXT PRIMARY KEY,   -- slug of scientific_name
    scientific_name     TEXT NOT NULL,      -- as given, may include '?' or 'or'
    identification_by   TEXT,               -- e.g. 'elliott-2013'
    confidence          TEXT NOT NULL DEFAULT 'unknown'
                        CHECK (confidence IN ('certain', 'probable', 'uncertain', 'unknown')),
    notes               TEXT
);

-- An emblem is whatever a source assigns a meaning to:
--   single       a plant, optionally narrowed by colour / part / state (yellow rose,
--                rosebud, dead leaves, dried white rose, double daisy)
--   combination  a set of emblems with a meaning of their own (marigold & cypress)
--   arrangement  a combination whose meaning depends on placement (rosebuds with a
--                full-blown rose placed over them; violet surrounded by leaves)
CREATE TABLE emblem (
    id        TEXT PRIMARY KEY,          -- slug of the headword, e.g. 'rose-yellow'
    kind      TEXT NOT NULL DEFAULT 'single'
              CHECK (kind IN ('single', 'combination', 'arrangement')),
    headword  TEXT NOT NULL,             -- as printed in the source table
    plant_id  TEXT REFERENCES plant(id), -- NULL for combinations / unidentified
    colour    TEXT,
    part      TEXT,                      -- flower, bud, leaf, branch, fruit, seed, ...
    state     TEXT,                      -- dried, withered, dead, broken, double, single, ...
    parse     TEXT NOT NULL DEFAULT 'auto' CHECK (parse IN ('auto', 'reviewed')),
    notes     TEXT
);

CREATE TABLE emblem_name (
    emblem_id  TEXT NOT NULL REFERENCES emblem(id),
    name       TEXT NOT NULL,
    language   TEXT,
    kind       TEXT NOT NULL CHECK (kind IN ('headword', 'synonym', 'as-printed', 'cross-reference')),
    source_id  TEXT REFERENCES source(id),
    PRIMARY KEY (emblem_id, name, kind)
);

-- A meaning claim: source S says emblem E means X. Never merged across sources.
CREATE TABLE meaning (
    id                 INTEGER PRIMARY KEY,
    emblem_id          TEXT NOT NULL REFERENCES emblem(id),
    source_id          TEXT NOT NULL REFERENCES source(id),
    text               TEXT NOT NULL,     -- the sentiment, in the source's language
    text_english       TEXT,              -- translation (NULL when source is English)
    qualifier          TEXT,              -- e.g. 'as Pheasant''s eye', 'mistake for Rose acacia'
    language           TEXT NOT NULL,
    polarity           TEXT NOT NULL DEFAULT 'unreviewed'
                       CHECK (polarity IN ('positive', 'negative', 'neutral', 'mixed', 'unreviewed')),
    via                TEXT NOT NULL,     -- 'elliott-2013-table2', 'direct', ...
    locator            TEXT,              -- copy and page in the original, if checked
    url                TEXT,              -- link to the scan page that attests it
    verified_original  INTEGER NOT NULL DEFAULT 0,  -- 1 once checked against the original scan
    notes              TEXT
);
CREATE INDEX meaning_emblem ON meaning(emblem_id);

-- Normalised sentiment tags for matching a user's message (curated; see README).
CREATE TABLE concept (
    id        TEXT PRIMARY KEY,          -- e.g. 'love.secret'
    label     TEXT NOT NULL,
    polarity  TEXT CHECK (polarity IN ('positive', 'negative', 'neutral', 'mixed'))
);
CREATE TABLE meaning_concept (
    meaning_id  INTEGER NOT NULL REFERENCES meaning(id),
    concept_id  TEXT NOT NULL REFERENCES concept(id),
    weight      REAL NOT NULL DEFAULT 1.0,
    PRIMARY KEY (meaning_id, concept_id)
);

-- ---------------------------------------------------------------------------
-- Non-independence: meanings that depend on what else is in the bouquet,
-- or on how a stem is presented.
-- ---------------------------------------------------------------------------

-- Members of a combination / arrangement emblem. The combination's own meanings
-- live in `meaning` like any other emblem's.
CREATE TABLE combination_member (
    combination_id  TEXT NOT NULL REFERENCES emblem(id),
    member_id       TEXT NOT NULL REFERENCES emblem(id),
    role            TEXT NOT NULL DEFAULT 'member'
                    CHECK (role IN ('member', 'centre', 'surround', 'over', 'under', 'ground')),
    min_count       INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (combination_id, member_id, role)
);
-- How a combination interacts with its members' individual meanings:
--   replaces   members are read only as the combination (default)
--   adds       members keep their meanings; the combination adds one
CREATE TABLE combination_rule (
    combination_id  TEXT PRIMARY KEY REFERENCES emblem(id),
    mode            TEXT NOT NULL DEFAULT 'replaces' CHECK (mode IN ('replaces', 'adds')),
    notes           TEXT
);

-- Presentation grammar: rules that change how a stem or the whole bouquet reads.
-- `condition` and `effect_value` are JSON so rules stay data, not code.
CREATE TABLE grammar_rule (
    id            TEXT PRIMARY KEY,
    source_id     TEXT NOT NULL REFERENCES source(id),
    scope         TEXT NOT NULL CHECK (scope IN ('stem', 'bouquet')),
    kind          TEXT NOT NULL CHECK (kind IN (
                      'foliage',      -- leaves on / stripped; thorns on / removed
                      'orientation',  -- upright / reversed / inclined left / right
                      'placement',    -- worn on head / breast / heart
                      'ribbon',       -- position of the knot
                      'gesture',      -- presented to right / left hand; touched with lips; petal cast away
                      'particle')),   -- a leaf or sprig adding a function word ("I am", "I have")
    applies_to    TEXT REFERENCES emblem(id),  -- NULL = any emblem
    condition     TEXT NOT NULL,       -- JSON, e.g. {"leaves": false}
    effect        TEXT NOT NULL CHECK (effect IN (
                      'affirm', 'negate', 'invert', 'pronoun', 'answer', 'replace', 'particle')),
    effect_value  TEXT,                -- JSON, e.g. {"pronoun": "I"} or {"text": "Mental anguish"}
    renderable    INTEGER NOT NULL DEFAULT 1,  -- 1 if visible in a bouquet image
    quote         TEXT NOT NULL,       -- the rule as printed in the source
    via           TEXT,                -- e.g. 'elliott-2013 p.45'
    verified_original INTEGER NOT NULL DEFAULT 0,
    notes         TEXT
);
