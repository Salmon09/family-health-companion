"""Build demo patients from Synthea C-CDA sample files (synthetic data, no real people).

Usage:  python scripts/build_demo_data.py <folder with .xml files> [count]
Writes: app/demo_data/synthea_demo.json
"""
import json
import re
import sys
from datetime import date
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.conditions import tags_from_text  # noqa: E402

EXTRA = {  # Synthea wording our general keyword rules miss
    "heart": [r"myocardial infarction", r"coronary heart", r"heart failure", r"atrial fibrillation"],
    "head_injury": [r"concussion", r"brain injury"],
    "kidney": [r"chronic kidney disease"],
    "bone_recovery": [r"fracture"],
}

SECTION = r'<code code="{code}"[^>]*>.*?<tbody>(.*?)</tbody>'
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)


def rows(xml: str, loinc: str) -> list[list[str]]:
    m = re.search(SECTION.format(code=re.escape(loinc)), xml, re.S)
    if not m:
        return []
    return [[unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in CELL.findall(r)] for r in ROW.findall(m.group(1))]


def tags_for(conditions: list[str]) -> list[str]:
    text = " ".join(conditions)
    tags = set(tags_from_text(text))
    low = text.lower()
    for tag, pats in EXTRA.items():
        if any(re.search(p, low) for p in pats):
            tags.add(tag)
    tags.discard("infection_recovery")  # Synthea lists many short infections; not useful for diet plans
    return sorted(tags)


def parse(path: Path) -> dict | None:
    xml = path.read_text(encoding="utf-8", errors="ignore")
    pat = re.search(r"<patient>(.*?)</patient>", xml, re.S)
    if not pat:
        return None
    p = pat.group(1)
    given = re.search(r"<given>(.*?)</given>", p)
    family = re.search(r"<family>(.*?)</family>", p)
    name = " ".join(re.sub(r"\d+", "", x.group(1)) for x in (given, family) if x)
    birth = re.search(r'<birthTime value="(\d{8})', p)
    gender = re.search(r'administrativeGenderCode code="(\w)"', p)
    deceased = "deceasedInd" in p and 'deceasedInd value="true"' in p
    if deceased or not birth:
        return None
    b = birth.group(1)
    age = date.today().year - int(b[:4])

    active = []
    for r in rows(xml, "11450-4"):
        if len(r) >= 3 and not r[1] and "(finding)" not in r[2] and "(situation)" not in r[2]:
            active.append(re.sub(r"\s*\((disorder|morphologic abnormality)\)", "", r[2]))
    meds = []
    for r in rows(xml, "10160-0"):
        if len(r) >= 3 and not r[1] and r[2] not in meds:
            meds.append(r[2])
    active = sorted(set(active))
    return {
        "name": name,
        "age": age,
        "gender": {"M": "Male", "F": "Female"}.get(gender.group(1) if gender else "", ""),
        "conditions": active,
        "medicines": meds[:6],
        "diet_tags": tags_for(active),
        "source_file": path.name,
    }


def main() -> None:
    folder = Path(sys.argv[1])
    want = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    people = [p for f in sorted(folder.glob("*.xml")) if (p := parse(f)) and p["diet_tags"] and 18 <= p["age"] <= 90]
    # Pick a spread: round-robin over each tag so every condition type is represented.
    chosen, seen = [], set()
    for tag in ["bone_recovery", "head_injury", "heart", "kidney", "high_bp", "diabetes", "low_bp"]:
        for p in [p for p in people if tag in p["diet_tags"] and p["source_file"] not in seen][: max(2, want // 7)]:
            chosen.append(p)
            seen.add(p["source_file"])
    for p in people:
        if len(chosen) >= want:
            break
        if p["source_file"] not in seen:
            chosen.append(p)
            seen.add(p["source_file"])
    out = Path(__file__).resolve().parents[1] / "app" / "demo_data" / "synthea_demo.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"source": "Synthea synthetic patients (sample data, Nov 2021, C-CDA). Not real people.",
                               "patients": chosen[:want]}, indent=2))
    counts = {}
    for p in chosen[:want]:
        for t in p["diet_tags"]:
            counts[t] = counts.get(t, 0) + 1
    print(f"parsed {len(people)} usable patients, wrote {len(chosen[:want])} to {out}")
    print("tag counts:", counts)


if __name__ == "__main__":
    main()
