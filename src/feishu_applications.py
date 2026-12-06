"""Private local Feishu recruiting assistant. Browser actions are handled by the companion skill."""
import json
import hashlib
import os
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from mcp.server.fastmcp import FastMCP
from pypdf import PdfReader

mcp = FastMCP("feishu-applications")
DATA = Path(os.environ.get("FEISHU_APPLICATION_DATA", "~/Library/Application Support/Feishu Applications")).expanduser()
Status = Literal["draft", "unverified", "submitted"]
Source = Literal["form", "attempt", "receipt", "application_history", "user_confirmation"]


def identity(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not re.fullmatch(r"[a-z0-9-]+\.jobs\.feishu\.cn", parts.netloc):
        raise ValueError("Use the employer's HTTPS Feishu recruiting URL.")
    match = re.fullmatch(r"/([^/]+)/(?:m/)?(?:position/([0-9]+)/detail|resume/([0-9]+)/apply)/?", parts.path)
    if not match:
        raise ValueError("Use a position detail or application form URL.")
    portal, position, application = match.groups()
    job = position or application
    return parts.netloc, job, f"https://{parts.netloc}/{portal}/position/{job}/detail"


def connect():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "applications.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS applications (
        tenant TEXT, job TEXT, url TEXT NOT NULL, company TEXT NOT NULL, title TEXT NOT NULL,
        city TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL, evidence TEXT NOT NULL,
        updated_at TEXT NOT NULL, submitted_on TEXT, PRIMARY KEY(tenant,job))""")
    return db


@mcp.tool()
def resume_for_form(language: Literal["en","zh"] | None = None) -> dict:
    """Read the configured resume, apply the user's form wording and return PDF links. Never uploads a file."""
    path = DATA / "profile.json"
    profile = json.loads(path.read_text()) if path.is_file() else {}
    from application_service import get_preferences
    language = language or get_preferences()["workflow"]["feishu_resume_language"]
    if language in {"en","zh"}:
        location = profile.get("resumes",{}).get(language)
        if not location:
            raise ValueError(f"No resume configured for {language} in profile.json resumes")
    else:
        location = os.environ.get("FEISHU_RESUME") or profile.get("resume")
    if not location:
        raise ValueError("Set FEISHU_RESUME or configure resume in profile.json")
    resume = Path(location).expanduser()
    pdf = PdfReader(resume)
    pages, links = [], []
    for page in pdf.pages:
        pages.append(page.extract_text() or "")
        for item in page.get("/Annots", []):
            action = item.get_object().get("/A")
            if action:
                uri = str(action.get_object().get("/URI", ""))
                if uri.startswith("https://") and uri not in links:
                    links.append(uri)
    body = "\n".join(pages)
    count = 0
    for original, replacement in profile.get("form_replacements", {}).items():
        if not original.strip():
            continue
        pattern = r"\s+".join(re.escape(word) for word in original.split())
        body, changed = re.subn(pattern, lambda _: replacement, body, flags=re.I)
        count += changed
    if not body.strip():
        raise ValueError("No readable text in configured PDF")
    return {"filename": resume.name, "sha256": hashlib.sha256(resume.read_bytes()).hexdigest(),
            "form_text": body, "portfolio_and_social_links": links, "pdf_wording_differs": bool(count)}


@mcp.tool()
def lookup_job(url: str) -> dict:
    """Check this exact employer and posting before editing or submitting; form and detail URLs resolve together."""
    tenant, job, canonical = identity(url)
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM applications WHERE tenant=? AND job=?", (tenant, job)).fetchone()
    from application_service import attempt_status
    result = dict(row) if row else {"url":canonical,"status":"unknown"}
    attempt = attempt_status("feishu",f"{tenant}:{job}")["state"]
    if attempt == "unverified" and result["status"] != "submitted":
        result["status"] = "unverified"
    return result


@mcp.tool()
def record_application(url: str, company: str, title: str, city: str, status: Status, source: Source, evidence: str, submitted_on: date | None = None) -> dict:
    """Record an observed state. For submitted supply a success receipt, matching history entry, or explicit user confirmation. Do not store resume/contact details."""
    tenant, job, canonical = identity(url)
    allowed = {"draft": {"form"}, "unverified": {"attempt"}, "submitted": {"receipt","application_history","user_confirmation"}}
    if source not in allowed[status] or not all(x.strip() for x in (company,title,evidence)):
        raise ValueError("Provide matching evidence, company and title for this status.")
    with closing(connect()) as db, db:
        db.execute("""INSERT INTO applications VALUES(?,?,?,?,?,?,?,?,?,?,?)
          ON CONFLICT(tenant,job) DO UPDATE SET company=excluded.company,title=excluded.title,
          city=excluded.city,status=excluded.status,source=excluded.source,evidence=excluded.evidence,
          submitted_on=coalesce(excluded.submitted_on,applications.submitted_on),updated_at=excluded.updated_at WHERE applications.status=excluded.status OR
          excluded.status='submitted' OR (applications.status='draft' AND excluded.status='unverified')""",
          (tenant,job,canonical,company.strip(),title.strip(),city.strip(),status,source,evidence.strip(),
           datetime.now(timezone.utc).isoformat(timespec="seconds"), submitted_on.isoformat() if submitted_on and status == "submitted" else None))
        row = db.execute("SELECT * FROM applications WHERE tenant=? AND job=?", (tenant,job)).fetchone()
    result = dict(row)
    if result["status"] == "submitted":
        from application_service import confirm_attempt
        confirm_attempt("feishu",f"{tenant}:{job}")
    return result


@mcp.tool()
def list_applications(status: Literal["all","draft","unverified","submitted"]="submitted", keyword: str="") -> list[dict]:
    """List locally recorded postings by state and optional company/title/city keyword. Default: confirmed submissions only."""
    with closing(connect()) as db:
        rows = db.execute("""SELECT * FROM applications WHERE (?='all' OR status=?)
            AND instr(lower(company||' '||title||' '||city),lower(?))>0 ORDER BY updated_at DESC,tenant,job""",
            (status,status,keyword.strip()))
        return [dict(row) for row in rows]


if __name__ == "__main__":
    os.umask(0o077)
    mcp.run()
