````python
import os
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "intel_art.db"
KB = json.loads((BASE / "app/knowledge.json").read_text(encoding="utf8"))

app = FastAPI(title="Intel Art V1")

app.mount(
    "/static",
    StaticFiles(directory=BASE / "static"),
    name="static"
)


class Project(BaseModel):
    name: str
    artwork_type: str
    purpose: str
    audience: str
    location: str
    emotions: list[str]
    medium: str
    cultural_context: str = ""
    idea: str = ""
    skill_level: str = "Intermediate"


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


c = db()
c.execute(
    """
    CREATE TABLE IF NOT EXISTS projects(
        id INTEGER PRIMARY KEY,
        name TEXT,
        payload TEXT,
        report TEXT,
        created_at TEXT
    )
    """
)
c.commit()
c.close()


def retrieve(q, k=5):
    qt = set(re.findall(r"[a-z0-9]+", q.lower()))
    scored = []

    for x in KB:
        t = set(re.findall(r"[a-z0-9]+", json.dumps(x).lower()))
        scored.append((len(qt & t), x))

    return [
        x
        for _, x in sorted(
            scored,
            key=lambda item: item[0],
            reverse=True
        )[:k]
    ]


def demo(d, src):
    em = d["emotions"] or ["Reflection"]

    sy = {
        "Hope": ["sunrise", "open path", "light"],
        "Growth": ["seed", "tree", "mountain"],
        "Peace": ["water", "open sky", "soft foliage"],
        "Motivation": ["stairs", "mountain", "rising light"],
        "Reflection": ["mirror", "window", "quiet path"],
        "Healing": ["garden", "water", "sunrise"],
        "Courage": ["bridge", "lighthouse", "storm clearing"],
        "Wonder": ["stars", "constellation", "doorway"]
    }

    pal = {
        "Hope": ["#2E6F95", "#F4C95D", "#F5F1E8"],
        "Growth": ["#2F5D50", "#9BC53D", "#E8DCC4"],
        "Peace": ["#6C91BF", "#C9D8E8", "#F6F2E8"],
        "Motivation": ["#7A2E2E", "#D99A2B", "#171717"],
        "Reflection": ["#34495E", "#AAB7B8", "#F1E9D2"],
        "Healing": ["#5B8C7A", "#B8D8C8", "#F4EBD0"]
    }

    return {
        "title": d["name"],
        "creative_concept": (
            f"A {d['artwork_type'].lower()} for {d['audience']} "
            f"designed to {d['purpose'].lower()} through "
            f"{', '.join(em).lower()}."
        ),
        "purpose": d["purpose"],
        "audience": d["audience"],
        "emotional_goal": em,
        "story": (
            "Begin with the viewer's current state, introduce a visual "
            "transformation, and end with an open resolution that invites "
            "interpretation."
        ),
        "symbols": list(
            dict.fromkeys(
                sum([sy.get(e, []) for e in em], [])
            )
        )[:6],
        "color_palette": pal.get(
            em[0],
            pal["Reflection"]
        ),
        "composition": [
            "One dominant focal point",
            "Clear visual hierarchy",
            "Useful negative space",
            "Contrast to guide the eye"
        ],
        "medium_technique": [
            f"Use {d['medium'].lower()} techniques suited to the surface.",
            "Build the focal area first.",
            "Test a thumbnail before the final work."
        ],
        "cultural_direction": (
            f"Respect the stated context: "
            f"{d['cultural_context'] or 'none specified'}. "
            "Research cultural symbols before use."
        ),
        "market_direction": (
            "Position the artwork around its story, audience and purpose, "
            "not only its style."
        ),
        "creative_prompt": (
            f"Create a meaningful {d['artwork_type'].lower()} for "
            f"{d['audience']}; purpose: {d['purpose']}; emotions: "
            f"{', '.join(em)}; medium: {d['medium']}; context: "
            f"{d['cultural_context'] or 'global'}; idea: "
            f"{d['idea'] or 'open'}."
        ),
        "sources": [
            {
                "title": x["title"],
                "domain": x["domain"]
            }
            for x in src
        ]
    }


@app.get("/")
def home():
    return FileResponse(BASE / "static/index.html")


@app.post("/api/projects/generate")
def generate(d: Project):
    src = retrieve(
        " ".join([
            d.purpose,
            d.audience,
            d.location,
            " ".join(d.emotions),
            d.medium,
            d.cultural_context,
            d.idea
        ])
    )

    report = demo(d.model_dump(), src)

    key = os.getenv("GEM_API", "").strip()

    if key:
        try:
            from google import genai

            client = genai.Client(api_key=key)

            ctx = "\n".join(
                x["title"] + ": " + x["text"]
                for x in src
            )

            prompt = f"""
You are Intel Art, an evidence-informed creative intelligence assistant.
Do not generate the artwork.
Improve this creative brief using the supplied knowledge.

Return ONLY JSON with keys:
title,
creative_concept,
purpose,
audience,
emotional_goal,
story,
symbols,
color_palette,
composition,
medium_technique,
cultural_direction,
market_direction,
creative_prompt.

User: {d.model_dump_json()}

Knowledge:
{ctx}

Do not claim psychological effects are guaranteed.
"""

            r = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )

            txt = (
                r.text
                .strip()
                .replace("```json", "")
                .replace("```", "")
                .strip()
            )

            report = json.loads(txt)

            report["sources"] = [
                {
                    "title": x["title"],
                    "domain": x["domain"]
                }
                for x in src
            ]

        except Exception:
            report["ai_note"] = (
                "Gemini unavailable; demo generator used."
            )

    c = db()
    now = datetime.now(timezone.utc).isoformat()

    cur = c.execute(
        """
        INSERT INTO projects(
            name,
            payload,
            report,
            created_at
        )
        VALUES(?,?,?,?)
        """,
        (
            d.name,
            d.model_dump_json(),
            json.dumps(report),
            now
        )
    )

    c.commit()
    pid = cur.lastrowid
    c.close()

    return {
        "project_id": pid,
        "report": report
    }


@app.get("/api/projects")
def projects():
    c = db()

    rows = c.execute(
        "SELECT * FROM projects ORDER BY id DESC"
    ).fetchall()

    c.close()

    return [
        {
            "id": r["id"],
            **json.loads(r["payload"]),
            "report": json.loads(r["report"]),
            "created_at": r["created_at"]
        }
        for r in rows
    ]


@app.get("/api/projects/{pid}")
def project(pid: int):
    c = db()

    r = c.execute(
        "SELECT * FROM projects WHERE id=?",
        (pid,)
    ).fetchone()

    c.close()

    if not r:
        raise HTTPException(
            404,
            "Project not found"
        )

    return {
        "id": r["id"],
        **json.loads(r["payload"]),
        "report": json.loads(r["report"]),
        "created_at": r["created_at"]
    }