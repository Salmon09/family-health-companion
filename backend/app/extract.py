"""Turn an uploaded medical report (PDF or photo) into a ReportSummary.

With ANTHROPIC_API_KEY set, Claude reads the file directly (scans and photos work).
Without it, text PDFs are parsed with keyword rules (offline mode)."""
import base64
import io
import os

from pypdf import PdfReader

from .conditions import DIET_TAGS, offline_summary, tags_from_text
from .schemas import ReportSummary

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

SYSTEM_PROMPT = f"""You read medical reports for families in India and explain them simply.
Rules:
- Only report what the document says. Never guess a diagnosis that is not written.
- Explain each condition in one or two plain sentences a non-medical person understands.
- List follow-up visits and tests with dates exactly as written (convert to YYYY-MM-DD when clear).
- questions_for_doctor: 3-6 useful questions the family should ask at the next visit.
- warning_signs: symptoms from the report's context that need urgent care.
- diet_tags: choose only from {list(DIET_TAGS)} based on conditions in the report.
- Do not give doses or treatment advice of your own."""


def pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception:
        return ""


def _ai_client():
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        return None
    import anthropic

    return anthropic.Anthropic(api_key=key)


def summarize(data: bytes, content_type: str) -> ReportSummary:
    client = _ai_client()
    if client is None:
        return _offline(data, content_type)

    b64 = base64.standard_b64encode(data).decode()
    if content_type == "application/pdf":
        block = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": b64}}
    elif content_type in IMAGE_TYPES:
        block = {"type": "image", "source": {"type": "base64", "media_type": content_type, "data": b64}}
    else:
        raise ValueError("Upload a PDF, JPG, PNG or WEBP file.")

    schema = ReportSummary.model_json_schema()
    schema["properties"].pop("source", None)
    resp = client.messages.create(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"),
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        tools=[{"name": "save_report_summary", "description": "Save the structured summary.", "input_schema": schema}],
        tool_choice={"type": "tool", "name": "save_report_summary"},
        messages=[{"role": "user", "content": [block, {"type": "text", "text": "Summarize this medical report."}]}],
    )
    payload = next(b.input for b in resp.content if b.type == "tool_use")
    summary = ReportSummary.model_validate({**payload, "source": "ai"})
    # Keep tags inside our known set, and back them up with the keyword rules.
    known = set(DIET_TAGS)
    text = " ".join(c.name for c in summary.conditions) + " " + " ".join(summary.procedures)
    summary.diet_tags = sorted((set(summary.diet_tags) & known) | set(tags_from_text(text)))
    return summary


def _offline(data: bytes, content_type: str) -> ReportSummary:
    if content_type != "application/pdf":
        return ReportSummary(
            summary_plain="Photos need AI mode. Add ANTHROPIC_API_KEY to backend/.env, or upload a text PDF.",
            source="offline",
        )
    text = pdf_text(data)
    if not text.strip():
        return ReportSummary(
            summary_plain="This PDF is a scan with no text. Add ANTHROPIC_API_KEY so the AI can read it.",
            source="offline",
        )
    return ReportSummary.model_validate(offline_summary(text))
