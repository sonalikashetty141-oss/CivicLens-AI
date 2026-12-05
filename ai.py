"""AI analysis of a civic report.

Uses the Gemini API when GEMINI_API_KEY is set. Otherwise (or on any API error)
falls back to a simple keyword-based "demo mode" so the app always works.
All outputs are ESTIMATES for human review, never verified facts.
"""
import json
import os
import re

CATEGORIES = ["Pothole / Road Damage", "Garbage / Waste", "Streetlight", "Water Leakage", "Other"]
SEVERITIES = ["Low", "Medium", "High"]
PRIORITY = {"High": "P1 - Review first", "Medium": "P2 - Review soon", "Low": "P3 - Routine"}
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")  # change if the model name is retired

PROMPT = """You are assisting a city civic-issue review team.
Analyse the citizen's photo (if provided) and description.
Return ONLY a JSON object with these keys:
  "category": one of {cats},
  "summary": one factual sentence describing the visible/reported problem,
  "severity": one of ["Low","Medium","High"] (public-safety risk estimate),
  "reason": one short sentence explaining the severity,
  "confidence": number from 0 to 1 (how sure you are),
  "photo_matches_description": true or false.
Rules: describe only what is visible or stated. If the photo is unclear or does not
match the description, lower the confidence. Do not accuse anyone of an offence.
Citizen description: "{desc}"
Location: "{area}"
"""

KEYWORDS = {
    "Pothole / Road Damage": ["pothole", "road", "crack", "pit", "crater", "asphalt", "bridge"],
    "Garbage / Waste": ["garbage", "trash", "waste", "dump", "litter", "overflow", "smell", "dustbin"],
    "Streetlight": ["streetlight", "street light", "lamp", "light", "dark", "pole"],
    "Water Leakage": ["water", "leak", "pipe", "burst", "sewage", "drain", "flood", "overflowing water"],
}
HIGH_WORDS = ["accident", "school", "hospital", "deep", "main road", "highway", "flood", "sparking",
              "live wire", "electric", "injury", "injured", "child", "children", "burst", "blocked"]
LOW_WORDS = ["small", "minor", "slight", "tiny"]


def _fallback(description: str, area: str) -> dict:
    text = f"{description} {area}".lower()
    scores = {c: sum(w in text for w in ws) for c, ws in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    category = best if scores[best] > 0 else "Other"
    high = sum(w in text for w in HIGH_WORDS)
    low = sum(w in text for w in LOW_WORDS)
    severity = "High" if high >= 1 else ("Low" if low >= 1 and high == 0 else "Medium")
    conf = 0.55 if category != "Other" else 0.3
    return {
        "category": category,
        "summary": description.strip()[:160] or "No description provided.",
        "severity": severity,
        "reason": "Keyword-based estimate (demo mode, no image analysis).",
        "confidence": conf,
        "ai_mode": "demo-keywords",
    }


def _clean(result: dict, mode: str) -> dict:
    cat = result.get("category")
    sev = result.get("severity")
    try:
        conf = max(0.0, min(1.0, float(result.get("confidence", 0.5))))
    except (TypeError, ValueError):
        conf = 0.5
    if result.get("photo_matches_description") is False:
        conf = min(conf, 0.4)
    return {
        "category": cat if cat in CATEGORIES else "Other",
        "summary": str(result.get("summary", ""))[:300],
        "severity": sev if sev in SEVERITIES else "Medium",
        "reason": str(result.get("reason", ""))[:300],
        "confidence": conf,
        "ai_mode": mode,
    }


def analyze_report(description: str, area: str = "", image_bytes: bytes | None = None,
                   mime_type: str = "image/jpeg") -> dict:
    """Return a structured, validated analysis dict (never raises)."""
    result, error = None, None
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            parts = []
            if image_bytes:
                parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
            parts.append(PROMPT.format(cats=CATEGORIES, desc=description, area=area))
            resp = client.models.generate_content(
                model=MODEL, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
            )
            raw = re.sub(r"^```(?:json)?|```$", "", resp.text.strip(), flags=re.M).strip()
            result = _clean(json.loads(raw), f"gemini:{MODEL}")
        except Exception as e:  # network, quota, bad JSON ...
            error = str(e)[:120]
    if result is None:
        result = _clean(_fallback(description, area), "demo-keywords")
        if error:
            result["reason"] += f" (Gemini failed: {error})"
    result["priority"] = PRIORITY[result["severity"]]
    result["uncertain"] = int(result["confidence"] < 0.6)
    return result
