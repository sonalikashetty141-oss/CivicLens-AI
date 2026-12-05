"""Potential-duplicate flagging using text similarity + GPS distance."""
import math
import re

STOP = {"the", "a", "an", "is", "are", "on", "in", "at", "of", "and", "to", "near", "there", "this", "it", "for", "with"}


def _tokens(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 2}


def text_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)  # Jaccard


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def find_duplicates(new: dict, existing: list[dict], radius_m=150, min_sim=0.3):
    """Return list of (report, score, reason) sorted best first. Flags only - never auto-merges."""
    hits = []
    for r in existing:
        if r.get("status") == "Resolved" or r.get("category") != new.get("category"):
            continue
        sim = text_similarity(new["description"], r["description"])
        has_gps = None not in (new.get("lat"), new.get("lon"), r.get("lat"), r.get("lon"))
        if has_gps:
            dist = haversine_m(new["lat"], new["lon"], r["lat"], r["lon"])
            if dist <= radius_m and sim >= min_sim:
                hits.append((r, round(0.5 + sim / 2, 2), f"same category, {dist:.0f} m away, text similarity {sim:.0%}"))
        elif sim >= 0.6 or (new.get("area") and new.get("area", "").lower() == (r.get("area") or "").lower() and sim >= 0.4):
            hits.append((r, round(sim, 2), f"same category/area, text similarity {sim:.0%} (no GPS)"))
    return sorted(hits, key=lambda h: -h[1])
