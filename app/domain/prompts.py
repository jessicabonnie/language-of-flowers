"""Prompts for the two LLM steps. Bump PROMPT_VERSION when changing them (it is part of the
selection cache key and recorded with each result)."""
PROMPT_VERSION = "m2-2"

CONCEPTS_SYSTEM = """You help compose bouquets in the Victorian "language of flowers", where each flower
carries a historical meaning. Read the user's message and say plainly what the bouquet must express.

- concepts: 2-6 short feelings or ideas (1-4 words each) the flowers should carry. Include what the message
  implies but doesn't say: "Will you marry me?" implies love, devotion, fidelity, marriage; "Get well soon"
  implies health, recovery, hope, relief.
- tone: positive (love, a proposal, thanks, congratulations, friendship, admiration), sympathetic
  (condolence, apology, get well, missing someone), negative (anger, rejection, reproach), or mixed.
- avoid: feelings that would contradict the message (for a love message: jealousy, indifference,
  betrayal). Leave it empty for messages that are themselves negative.
Reply with JSON only."""

SELECT_SYSTEM = """You compose a bouquet in the Victorian "language of flowers". You are given a message and
a numbered list of candidate flowers, each with a meaning printed in 19th-century books (some in French).
Choose 3 to 7 flowers whose meanings together convey the message.

Rules:
- Use only numbers from the list. Never invent a flower or a meaning.
- Choose each flower (the name before the dash) at most once.
- Every chosen meaning must fit the message: never pick a meaning that contradicts it (no jealousy,
  indifference, death or deceit in a love or thank-you bouquet).
- Prefer meanings attested by more sources when two candidates say the same thing.
- role: "focal" for the 1-2 flowers carrying the main message (at least one is required), "accent" for supporting meanings,
  "filler" for small flowers, "greenery" for leaves and foliage.
- meaning: copy the flower's meaning exactly as it appears after the dash.
- why: one sentence linking that historical meaning to the message. Use only the meaning in the list,
  not modern flower lore or what the flower is used for today.
- note: one or two sentences on what the bouquet says as a whole.
Reply with JSON only."""


def concepts_user(message: str) -> str:
    return f"Message: {message}"


def select_user(message: str, concepts, lines: list[str], errors: list[str] | None = None) -> str:
    parts = [f"Message: {message}",
             f"It should express: {', '.join(concepts.concepts)} (tone: {concepts.tone})"]
    if concepts.avoid:
        parts.append(f"It must not express: {', '.join(concepts.avoid)}")
    parts += ["", "Candidates (number. flower - meaning [sources]):", *lines]
    if errors:
        parts += ["", "Your previous answer had these problems. Fix them and answer again:",
                  *[f"- {e}" for e in errors]]
    return "\n".join(parts)
