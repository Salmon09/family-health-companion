import io

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    from app.main import app

    with TestClient(app) as c:
        yield c


def make_pdf(text: str) -> bytes:
    # Minimal one-page PDF with extractable text.
    lines = text.split("\n")
    stream = "BT /F1 11 Tf 40 800 Td 14 TL " + " ".join(f"({l}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return out.encode()


def test_full_flow_offline(client):
    m = client.post("/api/members", json={"name": "Test Patient", "relation": "self", "age": 40}).json()
    pdf = make_pdf("Patient Name : MR. TEST PATIENT\nDiagnosis: fracture right tibia\n"
                   "Tissue culture: Staphylococcus aureus\nFollow up with Dr Rao on 12/01/2026")
    r = client.post(f"/api/members/{m['id']}/reports", files={"file": ("r.pdf", io.BytesIO(pdf), "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["summary"]["source"] == "offline"
    assert "bone_recovery" in body["summary"]["diet_tags"]
    assert "infection_recovery" in body["summary"]["diet_tags"]
    assert body["reminders_created"] >= 1
    assert body["red_flags"]

    plan = client.get(f"/api/members/{m['id']}/diet").json()["plan"]
    assert plan["rows"] and plan["eat_often"] and plan["avoid"]
    assert not any("boiled egg" in row["items"] for row in plan["rows"])  # vegetarian by default

    rem = client.get("/api/reminders", params={"member_id": m["id"]}).json()
    assert rem and rem[0]["kind"] == "checkup"
    done = client.patch(f"/api/reminders/{rem[0]['id']}", params={"done": True}).json()
    assert done["done"] is True


def test_cardio_plan_with_low_bp_and_diabetes():
    from app.diet import build_plan

    p = build_plan("Dad", ["heart", "diabetes", "low_bp"], "english", True)
    assert any("Low BP" in e for e in p.eat_often)
    assert any("sweet fruits" in a for a in p.avoid)


def test_rejects_bad_file(client):
    m = client.post("/api/members", json={"name": "X"}).json()
    r = client.post(f"/api/members/{m['id']}/reports", files={"file": ("a.txt", b"hi", "text/plain")})
    assert r.status_code == 415


def test_overpass_parsing():
    from app.hospitals import parse_overpass

    data = {"elements": [
        {"lat": 18.59, "lon": 73.74, "tags": {"name": "Near Hospital"}},
        {"center": {"lat": 18.70, "lon": 73.80}, "tags": {"name": "Far Hospital"}},
        {"lat": 18.6, "lon": 73.7, "tags": {}},
    ]}
    hs = parse_overpass(data, 18.59, 73.74)
    assert [h.name for h in hs] == ["Near Hospital", "Far Hospital"]
    assert hs[0].distance_km < hs[1].distance_km


def test_ai_path_with_mock(monkeypatch):
    from types import SimpleNamespace

    from app import extract

    payload = {
        "patient_name": "Test Patient",
        "summary_plain": "Minor heart attack, treated.",
        "conditions": [{"name": "NSTEMI", "plain_explanation": "A small heart attack.", "status": "recovered"}],
        "medicines": [{"name": "Tab Ecosprin", "dose": "75 mg", "frequency": "0-0-1"}],
        "follow_ups": [{"what": "Cardiology review", "date": "2027-01-10", "doctor": "Dr X"}],
        "diet_tags": ["heart", "not_a_real_tag"],
    }
    fake = SimpleNamespace(messages=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=payload)])))
    monkeypatch.setattr(extract, "_ai_client", lambda: fake)
    s = extract.summarize(b"%PDF-1.4", "application/pdf")
    assert s.source == "ai"
    assert s.diet_tags == ["heart"]
    assert s.medicines[0].name == "Tab Ecosprin"


def test_seed_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "s.db"))
    from app import db, seed_demo

    n = seed_demo.seed()
    assert n >= 10
    with db.connect() as c:
        assert c.execute("SELECT COUNT(*) FROM members").fetchone()[0] == n
        assert c.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == n
    assert seed_demo.clear() == n
