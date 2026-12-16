"""Nearby hospitals from OpenStreetMap (Overpass API, free, no key)."""
import math
from urllib.parse import quote_plus

import httpx

from .schemas import Hospital

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_overpass(data: dict, lat: float, lon: float, specialty: str = "") -> list[Hospital]:
    out = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
        hlat = el.get("lat") or el.get("center", {}).get("lat")
        hlon = el.get("lon") or el.get("center", {}).get("lon")
        if hlat is None or hlon is None:
            continue
        if specialty:
            text = " ".join([name, tags.get("healthcare:speciality", ""), tags.get("description", "")]).lower()
            if specialty.lower() not in text:
                continue
        addr = ", ".join(v for k, v in tags.items() if k in ("addr:street", "addr:suburb", "addr:city") and v)
        out.append(Hospital(
            name=name, lat=hlat, lon=hlon,
            distance_km=round(haversine_km(lat, lon, hlat, hlon), 2),
            phone=tags.get("phone") or tags.get("contact:phone", ""),
            address=addr,
            maps_url=f"https://www.google.com/maps/search/?api=1&query={quote_plus(f'{name} {hlat},{hlon}')}",
        ))
    out.sort(key=lambda h: h.distance_km)
    return out


async def nearby(lat: float, lon: float, radius_km: float = 8, specialty: str = "") -> list[Hospital]:
    r = int(radius_km * 1000)
    query = f"""[out:json][timeout:25];
(node["amenity"="hospital"](around:{r},{lat},{lon});
 way["amenity"="hospital"](around:{r},{lat},{lon});
 relation["amenity"="hospital"](around:{r},{lat},{lon}););
out center tags;"""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(OVERPASS_URL, data={"data": query})
        resp.raise_for_status()
    return parse_overpass(resp.json(), lat, lon, specialty)[:25]
