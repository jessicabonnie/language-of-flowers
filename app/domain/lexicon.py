"""Word lists that mark a historical meaning as hostile or sad, used to stop a bouquet from
contradicting its message (a yellow rose, 'Jealousy', in a love bouquet).

Matching is by word prefix on the meaning text, English and French. This is a guard, not a
classifier: it errs on the side of flagging, and the polarity column of the KB (still
'unreviewed') should eventually replace it.
"""
import re

HOSTILE = """jealous envy envious hatred hate hostil deceit deceiv deception falsehood false betray treacher
treason perfid contempt scorn disdain malevol calumn slander revenge vengeance anger cruel misanthrop
rejection refus refuse inconstan infidel fickle insincer hypocris dislike aversion indifferen rude
rupture disgust stupid folly ingratitude avarice conceit arrogan haught danger beware snare poison
enmity rivalry selfish war spite distrust suspicion coquet frivol levity ridicul bitter severity
unfaithful faithless desertion forsak abandon reproach dissension quarrel slight caprice capricious
lie lies liar unbelief
jalous envie haine trahison perfid mépris dédain vengeance colère cruaut refus inconstan infidél
froideur fausset menson dégoût amertume défiance méfiance trompe abandon""".split()

SAD = """death dead die dying grief griev mourn sorrow sad melanchol regret forsaken despond despair hopeless
misery anguish pain tears weep lament broken affliction lonel funeral tomb decay withered
mort deuil tristesse chagrin douleur regret mélancolie larmes affliction désespoir""".split()



def _pattern(words):
    """Words of 4 letters or fewer match only whole ('war' must not match 'Warmth');
    longer ones match as prefixes ('betray' matches 'betrayed')."""
    alts = [re.escape(w) + (r"\b" if len(w) <= 4 else "") for w in words]
    return re.compile(r"\b(" + "|".join(alts) + ")", re.I)


_HOSTILE = _pattern(HOSTILE)
_SAD = _pattern(SAD)


def flags(text: str) -> set[str]:
    out = set()
    if _HOSTILE.search(text):
        out.add("hostile")
    if _SAD.search(text):
        out.add("sad")
    return out


#: which flags contradict a message of each tone
FORBIDDEN = {"positive": {"hostile", "sad"}, "sympathetic": {"hostile"}, "negative": set(), "mixed": set()}


def contradicts(text: str, tone: str) -> set[str]:
    return flags(text) & FORBIDDEN.get(tone, set())


def mentions(text: str, terms: list[str]) -> str | None:
    """The first of `terms` (an 'avoid' list) whose word stem appears in `text`."""
    for t in terms:
        stem = t.lower().strip()[:6]
        if len(stem) >= 4 and re.search(r"\b" + re.escape(stem), text.lower()):
            return t
    return None
