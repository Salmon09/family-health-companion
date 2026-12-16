"""Emergency guidance shown with every summary and plan. Kept as fixed text, not AI output."""

EMERGENCY_NUMBER = "108"

RED_FLAGS = {
    "heart": "Chest pain, pressure or heaviness, pain spreading to arm/jaw/back, sweating or breathlessness for more than a few minutes",
    "high_bp": "Sudden severe headache, blurred vision, weakness or numbness on one side, slurred speech",
    "low_bp": "Fainting, confusion, or very low readings with dizziness",
    "diabetes": "Shaking, sweating, confusion (low sugar: give glucose or juice now) or very high readings with vomiting",
    "bone_recovery": "Fever, new swelling, redness or pus at a surgery scar; sudden severe pain or the limb looking bent",
    "infection_recovery": "Fever with chills, or a wound that leaks fluid",
    "head_injury": "A fit, clear watery fluid from the nose, worsening headache, repeated vomiting, confusion",
}

DISCLAIMER = (
    "This app explains reports and suggests general healthy food. It does not diagnose. "
    "Always follow your doctor's advice."
)


def red_flags_for(tags: list[str]) -> list[str]:
    return [RED_FLAGS[t] for t in tags if t in RED_FLAGS]
