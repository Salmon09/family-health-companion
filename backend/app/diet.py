"""Rule-based diet plans. Plans are fixed, reviewed templates chosen by diet tags,
so the app never invents medical advice. An LLM is not used here on purpose."""
import re

from .schemas import DietPlan, DietRow

CARDIO = {"heart", "high_bp", "diabetes"}

PLANS = {
    "cardio": {
        "english": [
            ("6:30–7:00", "Early morning", "1 glass warm water · 5–6 soaked almonds or 2 walnuts · optional: 1 tsp soaked methi seeds"),
            ("7:30", "Morning tea", "Tea or coffee without sugar, low-fat milk · optional: 1–2 Marie biscuits or roasted chana"),
            ("8:30–9:00", "Breakfast", "One of: moong dal or besan chilla · vegetable oats upma or poha with sprouts · 2 idli + sambar (low salt) · vegetable daliya"),
            ("11:00", "Mid-morning", "1 small fruit (guava, apple, orange, papaya, pear) or 1 glass buttermilk without salt"),
            ("1:00–1:30", "Lunch", "Salad first · 1–2 jowar/bajra/ragi/wheat rotis OR a small bowl of rice (not both) · 1 bowl dal · 1 bowl vegetables, little oil · small bowl low-fat curd"),
            ("4:30–5:00", "Evening", "Sugar-free tea or green tea · unsalted roasted chana or makhana, or sprouts chaat"),
            ("7:30–8:00", "Dinner", "Like lunch but lighter, or vegetable soup + moong dal chilla. At least 2 hours before sleep."),
            ("Night", "Bedtime (optional)", "Half glass warm low-fat milk with a pinch of turmeric, no sugar"),
        ],
        "semi_english": [
            ("6:30–7:00", "Early morning", "1 glass komat paani · 5–6 bhijavlele badam kiva 2 akrod · optional: 1 tsp bhijavlele methi dane"),
            ("7:30", "Morning tea", "Sugar nasleli tea/coffee, low-fat dudh · optional: 1–2 Marie biscuits kiva bhajlele chane"),
            ("8:30–9:00", "Breakfast", "Yapaiki ek: moong dal / besan chilla · veg oats upma kiva veg pohe + sprouts · 2 idli + sambar (low salt) · veg daliya"),
            ("11:00", "Mid-morning", "1 lahan fal (peru, apple, santra, papaya, pear) kiva 1 glass taak (salt nako)"),
            ("1:00–1:30", "Lunch", "Adhi salad · 1–2 jowar/bajra/nachni/wheat chapati-bhakri KIVA thoda bhaat (donhi nako) · 1 vati dal · 1 vati bhaji, kami oil · 1 lahan vati low-fat dahi"),
            ("4:30–5:00", "Evening", "Sugar-free tea kiva green tea · bin-mithache bhajlele chane / makhane, kiva sprouts chaat"),
            ("7:30–8:00", "Dinner", "Lunch sarkhach pan halka, kiva veg soup + moong dal chilla. Zopnyachya 2 taas adhi."),
            ("Night", "Bedtime (optional)", "Ardha glass komat low-fat dudh, chimutbhar halad, sugar nako"),
        ],
    },
    "bone": {
        "english": [
            ("7:00", "Early morning", "1 glass warm water · 5 soaked almonds + 2 walnuts · 1 tsp flaxseed · 15–20 min morning sun"),
            ("8:30–9:00", "Breakfast", "One of: moong dal chilla + paneer · besan chilla · 2 boiled eggs/omelette + 1 roti · ragi dosa or idli + sambar. With 1 glass milk."),
            ("11:00", "Mid-morning", "1 fruit: guava, orange, sweet lime or 1 amla · a handful of roasted chana"),
            ("1:00–1:30", "Lunch", "Salad first · 2 rotis or ragi/jowar bhakri · 1 bowl dal/rajma/chole · palak, methi or dill vegetable · 1 bowl curd"),
            ("4:30–5:00", "Evening", "Sprouts chaat · paneer tikka or 1 boiled egg · lemon water · 1 small sesame-ragi laddu"),
            ("8:00", "Dinner", "2 rotis/bhakri + dal + vegetable, or moong dal khichdi + curd + salad. Light, 2 hours before sleep."),
            ("Night", "Bedtime", "1 glass warm milk with a pinch of turmeric"),
        ],
        "semi_english": [
            ("7:00", "Early morning", "1 glass komat paani · 5 bhijavlele badam + 2 akrod · 1 tsp javas · 15–20 min kovla unh"),
            ("8:30–9:00", "Breakfast", "Yapaiki ek: moong dal chilla + paneer · besan chilla · 2 boiled egg / omelette + 1 chapati · nachni dosa / idli + sambar. Sobat 1 glass dudh."),
            ("11:00", "Mid-morning", "1 fal: peru, santra, mosambi kiva 1 avla · muthbhar bhajlele chane"),
            ("1:00–1:30", "Lunch", "Adhi salad · 2 chapati kiva nachni/jowar bhakri · 1 vati dal / rajma / chole · palak, methi kiva shepu bhaji · 1 vati dahi"),
            ("4:30–5:00", "Evening", "Sprouts chaat · paneer tikka kiva 1 boiled egg · limbu paani · 1 lahan til-nachni laddu"),
            ("8:00", "Dinner", "2 chapati/bhakri + dal + bhaji · kiva moong dal khichdi + dahi + salad. Halka jevan, zopnyachya 2 taas adhi."),
            ("Night", "Bedtime", "1 glass komat dudh + chimutbhar halad"),
        ],
    },
}

EAT = {
    "cardio": {
        "english": ["Green vegetables: palak, methi, lauki, bhindi, beans, cabbage", "Dal, sprouts, chana, rajma",
                    "Jowar, bajra, ragi, oats, brown rice, daliya", "Small portions of guava, apple, orange, papaya, pear",
                    "A few almonds, walnuts, flaxseed", "Low-fat milk, curd, buttermilk", "Oil: only 3–4 tsp per person per day"],
        "semi_english": ["Green bhajya: palak, methi, dudhi, bhendi, farasbi, kobi", "Dal, sprouts, chane, rajma",
                         "Jowar, bajra, nachni, oats, brown rice, daliya", "Fal thode: peru, apple, santra, papaya, pear",
                         "Thode badam, akrod, javas", "Low-fat dudh, dahi, taak", "Oil fakta divsala mansi 3–4 chamche"],
    },
    "bone": {
        "english": ["Milk, curd, paneer, buttermilk", "Dal, rajma, chole, sprouts, eggs", "Ragi, jowar, bajra, sesame, flaxseed",
                    "Palak, methi, dill, broccoli, carrot", "Amla, guava, orange, papaya", "2.5–3 litres of water a day"],
        "semi_english": ["Dudh, dahi, paneer, taak", "Dal, rajma, chole, sprouts, egg", "Nachni, jowar, bajra, til, javas",
                         "Palak, methi, shepu, broccoli, gajar", "Avla, peru, santra, papaya", "Roj 2.5–3 litre paani"],
    },
}

AVOID = {
    "cardio": {
        "english": ["Sugar, jaggery, sweets, honey", "Cold drinks, packaged juice", "Fried food: samosa, vada, puri, bhaji",
                    "Maida, white bread, bakery items", "Pickles, papad, namkeen, chips, instant noodles",
                    "Excess ghee/butter; no vanaspati or dalda", "Smoking, tobacco, alcohol"],
        "semi_english": ["Sakhar, gul, mithai, madh", "Cold drinks, packet juice", "Tallele: samosa, vada, puri, bhaji",
                         "Maida, white bread, bakery items", "Lonche, papad, farsan, chips, instant noodles",
                         "Tup-loni jasta; vanaspati/dalda band", "Smoking, tambakhu, daaru"],
    },
    "bone": {
        "english": ["Smoking, tobacco", "Alcohol", "Cold drinks, energy drinks", "More than 2 cups of tea/coffee a day",
                    "Junk food, fried food, maida, too much sugar", "Skipping meals"],
        "semi_english": ["Smoking, tambakhu", "Daaru", "Cold drinks, energy drinks", "Chaha/coffee divsala 2 cup paksha jasta",
                         "Junk, tallele, maida, jasta sakhar", "Jevan skip karne"],
    },
}

EXTRA_EAT = {
    "low_bp": {"english": "Low BP: enough water, normal salt (extra only if the doctor agrees), small regular meals",
               "semi_english": "Low BP: purese paani, normal mith (jasta fakta doctor sangel tar), thode thode jevan"},
}
EXTRA_AVOID = {
    "diabetes": {"english": "Very sweet fruits: mango, chikoo, grapes, banana in large amounts",
                 "semi_english": "Khup god fal jasta nako: amba, chikku, draksha, keli"},
}
CAUTION = {
    "kidney": {"english": "Kidney problem: ask the doctor before eating a lot of banana, orange, dal or nuts",
               "semi_english": "Kidney problem: keli, santri, dal, dry fruits jasta khanyaadhi doctor la vichara"},
}


def build_plan(member_name: str, tags: list[str], language: str = "semi_english", vegetarian: bool = True) -> DietPlan:
    tagset = set(tags)
    base = "cardio" if tagset & CARDIO else "bone" if "bone_recovery" in tagset else "cardio"
    rows = [DietRow(time=t, label=l, items=i) for t, l, i in PLANS[base][language]]

    if not vegetarian and base == "bone":
        nv = ("Non-veg: chicken or fish (not fried) 2–3 times a week" if language == "english"
              else "Non-veg: chicken/fish aathvadyat 2–3 vela (fry nako)")
        rows = [r.model_copy(update={"items": r.items + " · " + nv}) if r.label == "Lunch" else r for r in rows]
    if vegetarian:
        rows = [r.model_copy(update={"items": _strip_eggs(r.items)}) for r in rows]

    eat = [(_strip_eggs(e) if vegetarian else e) for e in EAT[base][language]]
    avoid = list(AVOID[base][language])
    # A heart/BP/sugar patient who is also recovering from fractures needs more protein and calcium.
    if base == "cardio" and "bone_recovery" in tagset:
        eat.append("Bone healing: dudh, dahi, paneer, nachni, til daily" if language == "semi_english"
                   else "Bone healing: milk, curd, paneer, ragi, sesame daily")
    for tag, text in EXTRA_EAT.items():
        if tag in tagset:
            eat.append(text[language])
    for tag, text in EXTRA_AVOID.items():
        if tag in tagset:
            avoid.append(text[language])
    for tag, text in CAUTION.items():
        if tag in tagset:
            avoid.append(text[language])
    if "low_bp" in tagset and "high_bp" not in tagset:
        # Low-BP patients should not follow the strict low-salt rule.
        avoid = [a for a in avoid if not a.lower().startswith(("pickles", "lonche"))]

    return DietPlan(member_name=member_name, language=language, tags=sorted(tagset), rows=rows, eat_often=eat, avoid=avoid)


def _strip_eggs(items: str) -> str:
    items = re.sub(r"\s+(kiva|or)\s+1 boiled egg", "", items)
    items = re.sub(r",\s*eggs?\b", "", items)
    parts = [p for p in items.split(" · ") if not re.match(r"\s*2 boiled eggs?", p)]
    return " · ".join(parts)
