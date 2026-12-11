"""Structured LLM outputs. Their JSON Schemas are sent to the model as the required format."""
from typing import Literal

from pydantic import BaseModel, Field

Tone = Literal["positive", "sympathetic", "negative", "mixed"]


class Concepts(BaseModel):
    """What the message means, stated plainly, so retrieval can find meanings the user implied."""
    concepts: list[str] = Field(min_length=2, max_length=6,
                                description="2-6 short feelings or ideas the bouquet should express, "
                                            "including ones the message implies but doesn't name")
    tone: Tone = Field(description="positive (love, thanks, joy), sympathetic (grief, apology, get well), "
                                   "negative (anger, rejection), or mixed")
    avoid: list[str] = Field(default_factory=list, max_length=4,
                             description="feelings that would contradict the message and must not be sent")


class Pick(BaseModel):
    id: int = Field(description="the number of a flower in the candidate list")
    meaning: str = Field(description="that flower's meaning, copied exactly from the list")
    role: Literal["focal", "accent", "filler", "greenery"]
    why: str = Field(max_length=300, description="one sentence: how this flower's meaning serves the message")


class Selection(BaseModel):
    flowers: list[Pick] = Field(min_length=3, max_length=7)
    note: str = Field(max_length=400, description="one or two sentences on what the bouquet says as a whole")
