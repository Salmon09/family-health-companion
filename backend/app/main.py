import json
import os
from contextlib import asynccontextmanager
import re
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

load_dotenv()

from . import db  # noqa: E402
from .diet import build_plan  # noqa: E402
from .extract import summarize  # noqa: E402
from .hospitals import nearby  # noqa: E402
from .safety import DISCLAIMER, EMERGENCY_NUMBER, red_flags_for  # noqa: E402
from .schemas import Member, MemberIn, Reminder, ReminderIn, ReportSummary  # noqa: E402

MAX_UPLOAD = 15 * 1024 * 1024
ALLOWED = {"application/pdf", "image/jpeg", "image/png", "image/webp"}

@asynccontextmanager
async def lifespan(_app):
    db.init_db()
    yield


app = FastAPI(title="Family Health Companion", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"ok": True, "ai_mode": bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())}


# ---------- members ----------
@app.get("/api/members", response_model=list[Member])
def list_members():
    with db.connect() as c:
        return [db.row_to_member(r) for r in c.execute("SELECT * FROM members ORDER BY id")]


@app.post("/api/members", response_model=Member)
def add_member(m: MemberIn):
    with db.connect() as c:
        cur = c.execute(
            "INSERT INTO members(name, relation, age, vegetarian, diet_tags) VALUES (?,?,?,?,?)",
            (m.name, m.relation, m.age, int(m.vegetarian), json.dumps(m.diet_tags)),
        )
        return {**m.model_dump(), "id": cur.lastrowid}


@app.put("/api/members/{member_id}", response_model=Member)
def update_member(member_id: int, m: MemberIn):
    with db.connect() as c:
        cur = c.execute(
            "UPDATE members SET name=?, relation=?, age=?, vegetarian=?, diet_tags=? WHERE id=?",
            (m.name, m.relation, m.age, int(m.vegetarian), json.dumps(m.diet_tags), member_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "Member not found")
    return {**m.model_dump(), "id": member_id}


@app.delete("/api/members/{member_id}")
def delete_member(member_id: int):
    with db.connect() as c:
        c.execute("DELETE FROM members WHERE id=?", (member_id,))
    return {"ok": True}


def _get_member(c, member_id: int) -> dict:
    r = c.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Member not found")
    return db.row_to_member(r)


# ---------- reports ----------
@app.post("/api/members/{member_id}/reports")
async def upload_report(member_id: int, file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File is larger than 15 MB")
    ctype = (file.content_type or "").lower()
    if ctype == "image/jpg":
        ctype = "image/jpeg"
    if ctype not in ALLOWED:
        raise HTTPException(415, "Upload a PDF, JPG, PNG or WEBP file")

    with db.connect() as c:
        member = _get_member(c, member_id)
    try:
        summary = summarize(data, ctype)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # AI/network failure: say so instead of a blank 500
        raise HTTPException(502, f"Could not read the report: {e}")

    with db.connect() as c:
        c.execute(
            "INSERT INTO reports(member_id, filename, summary_json) VALUES (?,?,?)",
            (member_id, file.filename, summary.model_dump_json()),
        )
        tags = sorted(set(member["diet_tags"]) | set(summary.diet_tags))
        c.execute("UPDATE members SET diet_tags=? WHERE id=?", (json.dumps(tags), member_id))
        created = _auto_reminders(c, member_id, summary)

    return {
        "summary": summary,
        "red_flags": red_flags_for(summary.diet_tags),
        "emergency_number": EMERGENCY_NUMBER,
        "disclaimer": DISCLAIMER,
        "reminders_created": created,
    }


def _auto_reminders(c, member_id: int, s: ReportSummary) -> int:
    n = 0
    for f in s.follow_ups:
        due = f.date if f.date and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.date) else None
        title = f.what + (f" ({f.doctor})" if f.doctor else "")
        c.execute("INSERT INTO reminders(member_id, title, kind, due_date) VALUES (?,?,?,?)",
                  (member_id, title[:200], "checkup", due))
        n += 1
    for m in s.medicines:
        title = " ".join(x for x in [m.name, m.dose, m.frequency] if x)
        c.execute("INSERT INTO reminders(member_id, title, kind, repeat) VALUES (?,?,?,?)",
                  (member_id, title[:200], "medicine", "daily"))
        n += 1
    return n


@app.get("/api/members/{member_id}/reports")
def list_reports(member_id: int):
    with db.connect() as c:
        rows = c.execute("SELECT * FROM reports WHERE member_id=? ORDER BY id DESC", (member_id,)).fetchall()
    return [{"id": r["id"], "filename": r["filename"], "created_at": r["created_at"],
             "summary": json.loads(r["summary_json"])} for r in rows]


# ---------- diet ----------
@app.get("/api/members/{member_id}/diet")
def diet(member_id: int, language: str = Query("semi_english", pattern="^(english|semi_english)$")):
    with db.connect() as c:
        m = _get_member(c, member_id)
    plan = build_plan(m["name"], m["diet_tags"], language, m["vegetarian"])
    return {"plan": plan, "red_flags": red_flags_for(m["diet_tags"]),
            "emergency_number": EMERGENCY_NUMBER, "disclaimer": DISCLAIMER}


# ---------- reminders ----------
@app.get("/api/reminders", response_model=list[Reminder])
def list_reminders(member_id: int | None = None):
    sql, args = "SELECT * FROM reminders", ()
    if member_id is not None:
        sql, args = sql + " WHERE member_id=?", (member_id,)
    with db.connect() as c:
        return [db.row_to_reminder(r) for r in c.execute(sql + " ORDER BY done, due_date IS NULL, due_date, id", args)]


@app.post("/api/reminders", response_model=Reminder)
def add_reminder(r: ReminderIn):
    with db.connect() as c:
        _get_member(c, r.member_id)
        cur = c.execute(
            "INSERT INTO reminders(member_id, title, kind, due_date, time_of_day, repeat) VALUES (?,?,?,?,?,?)",
            (r.member_id, r.title, r.kind, r.due_date, r.time_of_day, r.repeat),
        )
        return {**r.model_dump(), "id": cur.lastrowid, "done": False}


@app.patch("/api/reminders/{rid}", response_model=Reminder)
def toggle_reminder(rid: int, done: bool):
    with db.connect() as c:
        c.execute("UPDATE reminders SET done=? WHERE id=?", (int(done), rid))
        r = c.execute("SELECT * FROM reminders WHERE id=?", (rid,)).fetchone()
    if not r:
        raise HTTPException(404, "Reminder not found")
    return db.row_to_reminder(r)


@app.delete("/api/reminders/{rid}")
def delete_reminder(rid: int):
    with db.connect() as c:
        c.execute("DELETE FROM reminders WHERE id=?", (rid,))
    return {"ok": True}


# ---------- hospitals ----------
@app.get("/api/hospitals")
async def hospitals(lat: float, lon: float, radius_km: float = Query(8, gt=0, le=30), specialty: str = ""):
    try:
        return await nearby(lat, lon, radius_km, specialty)
    except Exception as e:
        raise HTTPException(502, f"Map service unavailable: {e}")


# Serve the built frontend in production (one process, one URL).
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")
