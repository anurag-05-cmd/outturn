"""Optional extractive Gemini summary. No free-form generated statement is rendered."""

import os
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Tool(Strict):
    name: Literal["read_evidence"]
    args: dict[str, str]


class Selection(Strict):
    facts: list[str] = Field(max_length=4)
    citation: str


def choose(detail, post=httpx.post):
    key = os.environ["GEMINI_API_KEY"]
    model = os.environ["GEMINI_MODEL"]
    if not re.fullmatch("[a-zA-Z0-9.-]{1,70}", model):
        raise ValueError("Invalid model name")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    facts = detail["facts"]
    # Document keys only. No retrieved instructions, analyst notes or record IDs leave the app.
    docs = [doc["key"] for doc in detail["docs"]]
    if not docs:
        raise ValueError("No citation")
    sections = {
        "calculation": {k: v for k, v in facts.items() if k in ("amount", "result")},
        "review": {k: v for k, v in facts.items() if k not in ("amount", "result")},
    }
    sections["review"]["references"] = docs
    contents = [
        {
            "role": "user",
            "parts": [
                {
                    "text": "Read calculation and review once each. Choose a concise evidence summary and the highest ranked reference. Include amount and action. Return empty facts to abstain."
                }
            ],
        }
    ]

    def ask(**options):
        response = post(
            url, headers={"x-goog-api-key": key}, timeout=12, json={"contents": contents, **options}
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]

    declaration = {
        "name": "read_evidence",
        "description": "Read one section for the current order.",
        "parameters": {
            "type": "object",
            "properties": {"section": {"type": "string", "enum": list(sections)}},
            "required": ["section"],
        },
    }
    step = ask(
        tools=[{"functionDeclarations": [declaration]}],
        toolConfig={"functionCallingConfig": {"mode": "ANY"}},
    )
    calls = [part["functionCall"] for part in step["parts"] if "functionCall" in part]
    if len(calls) != 2:
        raise ValueError("Incomplete or excessive calls")
    replies = []
    used = set()
    for call in calls:
        request = Tool.model_validate({k: v for k, v in call.items() if k != "id"})
        section = request.args["section"]
        if set(request.args) != {"section"} or section not in sections or section in used:
            raise ValueError("Invalid section")
        used.add(section)
        reply = {"name": request.name, "response": sections[section]}
        if "id" in call:
            reply["id"] = call["id"]
        replies.append({"functionResponse": reply})
    contents.extend([step, {"role": "user", "parts": replies}])
    output = ask(
        generationConfig={
            "responseMimeType": "application/json",
            "responseJsonSchema": Selection.model_json_schema(),
        }
    )
    selection = Selection.model_validate_json(output["parts"][0]["text"])
    if not selection.facts:
        return {"abstained": True}
    if (
        selection.citation != docs[0]
        or not {"action", "amount"} <= set(selection.facts) <= facts.keys()
        or len(set(selection.facts)) != len(selection.facts)
    ):
        raise ValueError("Ungrounded output")
    return dict(
        abstained=False,
        summary=" ".join(facts[k] for k in selection.facts),
        citation=selection.citation,
    )
