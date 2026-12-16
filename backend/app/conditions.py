"""Map free-text diagnoses to diet tags, and pull simple facts out of report text
when no AI key is configured (offline mode)."""
import re

DIET_TAGS = {
    "heart": "Heart disease / after heart attack",
    "high_bp": "High blood pressure",
    "low_bp": "Low blood pressure",
    "diabetes": "Diabetes (sugar)",
    "bone_recovery": "Fracture / bone surgery recovery",
    "infection_recovery": "Recovering from an infection",
    "head_injury": "Head injury recovery",
    "kidney": "Kidney problem (needs doctor-set diet)",
}

KEYWORDS: dict[str, list[str]] = {
    "heart": [
        r"myocardial infarction", r"\bmi\b", r"\bstemi\b", r"\bnstemi\b", r"heart attack",
        r"coronary", r"\bcad\b", r"angina", r"\bptca\b", r"stent", r"\bcabg\b", r"ischemi",
    ],
    "high_bp": [r"hypertension", r"\bhtn\b", r"high blood pressure", r"high bp"],
    "low_bp": [r"hypotension", r"low blood pressure", r"low bp"],
    "diabetes": [r"diabet", r"\bdm\b", r"\bt2dm\b", r"hba1c", r"hyperglyc", r"sugar"],
    "bone_recovery": [
        r"fracture", r"\borif\b", r"plating", r"bone graft", r"\bicbg\b", r"implant",
        r"femur", r"radius", r"metacarpal", r"mandible", r"k-?wire",
    ],
    "infection_recovery": [r"staphylococc", r"infection", r"culture", r"sepsis", r"\bmscons\b"],
    "head_injury": [r"head injury", r"\bgcs\b", r"\bncct head\b", r"frontal bone", r"skull", r"\btbi\b"],
    "kidney": [r"\bckd\b", r"renal failure", r"kidney disease", r"dialysis", r"creatinine raised"],
}


def tags_from_text(text: str) -> list[str]:
    low = text.lower()
    found = [tag for tag, pats in KEYWORDS.items() if any(re.search(p, low) for p in pats)]
    # "sugar" alone is too loose; require a stronger diabetes word too.
    if "diabetes" in found and not re.search(r"diabet|\bdm\b|hba1c|hyperglyc", low):
        found.remove("diabetes")
    return found


_DATE = r"(\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})"


def offline_summary(text: str) -> dict:
    """Best-effort extraction without an LLM. Deliberately conservative."""
    tags = tags_from_text(text)
    name = ""
    m = re.search(r"patient name\s*[:\-]?\s*(?:mr\.?|mrs\.?|ms\.?)?\s*([A-Z][A-Z .]{3,60})", text, re.I)
    if m:
        name = " ".join(m.group(1).split()).title()
    age = ""
    m = re.search(r"(\d{1,3})\s*(?:year|yr)s?", text, re.I)
    if m:
        age = m.group(1)

    follow_ups = []
    for line in text.splitlines():
        if re.search(r"follow\s*up", line, re.I):
            d = re.search(_DATE, line)
            follow_ups.append({"what": line.strip()[:160], "date": d.group(1) if d else None, "doctor": ""})

    conditions = [{"name": DIET_TAGS[t], "plain_explanation": "", "status": ""} for t in tags]
    return {
        "patient_name": name,
        "age": age,
        "summary_plain": (
            "Offline mode: key terms were picked out of the report text. "
            "Add an ANTHROPIC_API_KEY for a full plain-language explanation."
        ),
        "conditions": conditions,
        "follow_ups": follow_ups[:10],
        "diet_tags": tags,
        "source": "offline",
    }
