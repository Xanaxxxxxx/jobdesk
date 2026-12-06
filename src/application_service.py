"""Shared planning and attempt accounting for authorized BOSS and Feishu batches."""
import re
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

import electron_backend

from pydantic import BaseModel, ConfigDict, Field, model_validator

Platform = Literal["boss", "feishu"]


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cities: list[str] = []
    companies: list[str] = []
    industries: list[str] = []
    roles: list[str] = []
    exclude_roles: list[str] = []
    degrees: list[str] = []
    max_days: int | None = Field(None, ge=1, le=7)
    max_age_days: int | None = Field(None, ge=0)
    published_since: date | None = None
    min_pay: int | None = Field(None, ge=0)
    max_pay: int | None = Field(None, ge=0)
    pay_unit: Literal["CNY/day", "CNY/month"] | None = None
    hourly_limit: int | None = Field(None, ge=1)
    daily_limit: int | None = Field(None, ge=1)
    timezone_name: str = "Asia/Hong_Kong"
    start_hour: int = Field(0, ge=0, le=23)
    end_hour: int = Field(24, ge=1, le=24)

    @model_validator(mode="after")
    def validate_rules(self):
        ZoneInfo(self.timezone_name)
        if self.start_hour >= self.end_hour:
            raise ValueError("Use a same-day interval with start before end")
        if self.min_pay is not None or self.max_pay is not None:
            if not self.pay_unit or (self.max_pay is not None and self.min_pay is not None and self.max_pay < self.min_pay):
                raise ValueError("Specify a pay unit and consistent bounds")
        return self


class Posting(BaseModel):
    platform: Platform
    job_id: str = Field(min_length=1, pattern=r"^\S+$")
    title: str = Field(min_length=1)
    published_on: date | None = None
    listing_state: Literal["open","closed","unknown","login_required","verification_required"] = "unknown"
    large_employer: bool | None = None
    internship: bool | None = None
    description: str = ""
    company: str = ""
    city: str = ""
    industry: str = ""
    degree: str = ""
    required_days: int | None = Field(None, ge=1, le=7)
    advertised_pay_high: int | None = Field(None, ge=0)
    pay_unit: Literal["CNY/day", "CNY/month"] | None = None


@contextmanager
def ledger(feishu_file=None):
    root = Path(os.environ.get("JOBDESK_DATA", "~/Library/Application Support/JobDesk")).expanduser()
    root.mkdir(mode=0o700, exist_ok=True, parents=True)
    db = sqlite3.connect(root / "attempts.sqlite3", timeout=10)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS attempts(platform TEXT, job TEXT, started TEXT, state TEXT, PRIMARY KEY(platform,job))")
            db.execute("CREATE TABLE IF NOT EXISTS preferences (id INTEGER PRIMARY KEY CHECK(id=1), settings TEXT NOT NULL)")
            if feishu_file is not None:
                db.execute("ATTACH DATABASE ? AS provider", (str(feishu_file),))
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


class Workflow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    boss_greeting: Literal["preset", "draft_first"] = "preset"
    feishu_resume_language: Literal["ask", "en", "zh"] = "ask"
    report_style: Literal["summary", "detailed"] = "summary"


class Ranking(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cities: list[str] = []
    prefer_large_employers: bool = False
    prefer_internships: bool = False
    interest_aliases: dict[str, list[str]] = Field(default_factory=dict)


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interests: list[str] = []
    ranking: Ranking = Field(default_factory=Ranking)
    filters: Rules = Field(default_factory=Rules)
    workflow: Workflow = Field(default_factory=Workflow)


def saved_preferences(db) -> Preferences:
    row = db.execute("SELECT settings FROM preferences WHERE id=1").fetchone()
    return Preferences.model_validate_json(row[0]) if row else Preferences()


def merge_section(model, patch):
    values = model.model_dump()
    defaults = type(model)().model_dump()
    for key, value in patch.items():
        if key not in defaults:
            raise ValueError(f"Unknown preference: {key}")
        values[key] = defaults[key] if value is None else value
    return type(model).model_validate(values)


def get_preferences() -> dict:
    """Return effective local defaults shared by BOSS and Feishu. Preferences never authorize sending."""
    with ledger() as db:
        return saved_preferences(db).model_dump()


def update_preferences(filters: dict | None = None, workflow: dict | None = None, interests: list[str] | None = None, ranking: dict | None = None) -> dict:
    """Persist only requested keys; lists replace, null resets that key. Use get_preferences for field names."""
    with ledger() as db:
        old = saved_preferences(db)
        updated = Preferences(interests=old.interests if interests is None else interests, filters=merge_section(old.filters, filters or {}),
                              workflow=merge_section(old.workflow, workflow or {}), ranking=merge_section(old.ranking, ranking or {}))
        db.execute("INSERT OR REPLACE INTO preferences VALUES(1,?)", (updated.model_dump_json(),))
        return updated.model_dump()


def effective_rules(db, overrides):
    base = saved_preferences(db).filters
    # Legacy direct Python callers may already supply a validated Rules instance.
    if isinstance(overrides, Rules):
        overrides = overrides.model_dump(exclude_unset=True)
    return merge_section(base, overrides or {})


def assess(db, p, r, now):
    if db.execute("SELECT 1 FROM attempts WHERE platform=? AND job=?", (p.platform,p.job_id)).fetchone():
        return "already_attempted"
    if p.listing_state in {"closed","login_required","verification_required"}:
        return p.listing_state
    if r.max_age_days is not None or r.published_since is not None:
        if p.published_on is None:
            return "unknown_publication_date"
        today = now.astimezone(ZoneInfo(r.timezone_name)).date()
        if p.published_on > today:
            return "invalid_publication_date"
        if ((r.max_age_days is not None and (today - p.published_on).days > r.max_age_days)
                or (r.published_since is not None and p.published_on < r.published_since)):
            return "outside_publication_window"
    for options, value in ((r.cities,p.city),(r.companies,p.company),(r.industries,p.industry),(r.degrees,p.degree)):
        if options and not value:
            return "missing_field"
        if options and value.casefold() not in {x.casefold() for x in options}:
            return "outside_filter"
    title = p.title.casefold()
    if any(k.casefold() in title for k in r.exclude_roles):
        return "excluded_role"
    if r.roles and not any(k.casefold() in title for k in r.roles):
        return "outside_role"
    if r.max_days is not None:
        if p.required_days is None:
            return "unknown_schedule"
        if p.required_days > r.max_days:
            return "schedule_mismatch"
    if r.min_pay is not None or r.max_pay is not None:
        if p.advertised_pay_high is None or p.pay_unit != r.pay_unit:
            return "unknown_or_incomparable_pay"
        if (r.min_pay is not None and p.advertised_pay_high < r.min_pay) or (r.max_pay is not None and p.advertised_pay_high > r.max_pay):
            return "outside_pay_range"
    local = now.astimezone(ZoneInfo(r.timezone_name))
    if not r.start_hour <= local.hour < r.end_hour:
        return "outside_hours"
    midnight = local.replace(hour=0,minute=0,second=0,microsecond=0).astimezone(timezone.utc)
    for cap, start, reason in ((r.daily_limit,midnight,"daily_limit"),(r.hourly_limit,now-timedelta(hours=1),"hourly_limit")):
        if cap is not None and db.execute("SELECT count(*) FROM attempts WHERE started >= ?",(start.isoformat(),)).fetchone()[0] >= cap:
            return reason
    return "eligible"


def screen_jobs(postings: list[Posting], rules: dict | None = None) -> list[dict]:
    """Preview each posting against current rules. Preview does not reserve capacity."""
    with ledger() as db:
        now = datetime.now(timezone.utc)
        rules = effective_rules(db, rules)
        preferences = saved_preferences(db)
        ranking = preferences.ranking
        rows = []
        for p in postings:
            searchable = (p.title + " " + p.description).casefold()
            matches = [term for term in preferences.interests if any(
                word.strip() and word.casefold() in searchable
                for word in [term, *ranking.interest_aliases.get(term, [])])]
            signals = []
            city = p.city.strip().removesuffix("市").casefold()
            if city and any(city == c.strip().removesuffix("市").casefold() for c in ranking.cities):
                signals.append("preferred_city")
            if ranking.prefer_large_employers and p.large_employer:
                signals.append("large_employer")
            internship = p.internship
            if internship is None:
                internship = bool(re.search(r"实习|實習|\bintern(?:ship)?\b", p.title, re.I))
            if ranking.prefer_internships and internship:
                signals.append("internship")
            rows.append(dict(platform=p.platform, job_id=p.job_id, title=p.title,
                             result=assess(db, p, rules, now), matching_interests=matches, matching_preferences=signals,
                             preference_score=len(matches) + len(signals),
                             listing_state=p.listing_state, published_on=p.published_on))
        return sorted(rows, key=lambda row: (row["result"] != "eligible", -row["preference_score"]))


def reserve_attempt(posting: Posting, rules: dict | None = None) -> str:
    """After checking provider history, reserve immediately before an authorized greeting or submission. Proceed only on reserved."""
    feishu_file = None
    if posting.platform == "feishu":
        from feishu_applications import connect, DATA
        connect().close()
        feishu_file = DATA / "applications.sqlite3"
    with ledger(feishu_file) as db:
        if feishu_file is not None:
            tenant, _, position = posting.job_id.partition(":")
            previous = db.execute("SELECT status FROM provider.applications WHERE tenant=? AND job=?", (tenant,position)).fetchone()
            if previous and previous[0] in {"submitted","unverified"}:
                return "provider_" + previous[0]
        now = datetime.now(timezone.utc)
        result = assess(db, posting, effective_rules(db, rules), now)
        if result != "eligible":
            return result
        if posting.listing_state != "open":
            return "needs_live_check"
        db.execute("INSERT INTO attempts VALUES(?,?,?,?)",(posting.platform,posting.job_id,now.isoformat(),"unverified"))
        return "reserved"


def confirm_attempt(platform: Platform, job_id: str) -> str:
    """Confirm only after reading a matching provider receipt or history. Ambiguous attempts stay unverified."""
    with ledger() as db:
        changed = db.execute("UPDATE attempts SET state='confirmed' WHERE platform=? AND job=?", (platform,job_id)).rowcount
        return "confirmed" if changed else "no_reservation"


def batch_report(since: datetime | None = None) -> list[dict]:
    """Per-platform attempt totals from this batch ledger, optionally since an offset-aware timestamp."""
    if since is not None and since.tzinfo is None:
        raise ValueError("Provide a timezone offset")
    start = since.astimezone(timezone.utc).isoformat() if since else ""
    with ledger() as db:
        return [dict(platform=p,state=s,count=n) for p,s,n in db.execute("SELECT platform,state,count(*) FROM attempts WHERE started>=? GROUP BY platform,state ORDER BY platform,state",(start,))]



def attempt_status(platform: Platform, job_id: str) -> dict:
    """Read the persisted state after a timeout or a restart."""
    with ledger() as db:
        row = db.execute("SELECT state,started FROM attempts WHERE platform=? AND job=?", (platform,job_id)).fetchone()
        return {"state":row[0],"started":row[1]} if row else {"state":"unknown"}

def listing_identity(url: str):
    from feishu_applications import identity
    parsed = urlsplit(url)
    match = re.fullmatch(r"/job_detail/([\w~-]+)\.html", parsed.path)
    if parsed.scheme == "https" and parsed.netloc == "www.zhipin.com" and match:
        return "boss", match[1], f"https://www.zhipin.com{parsed.path}"
    tenant, job, canonical = identity(url)
    return "feishu", f"{tenant}:{job}", canonical


def check_listing(url: str) -> dict:
    """Refresh one official detail page in a hidden browser; publication date can be unknown."""
    platform, key, canonical = listing_identity(url)
    with electron_backend.session():
        observed = electron_backend.run("listing_status", platform=platform, url=canonical)
    state = observed.get("state", "unknown")
    return {"platform":platform, "job_id":key, "url":canonical, "title":observed.get("title",""),
            "listing_state":state, "published_on":observed.get("published_on"),
            "checked_at":datetime.now(timezone.utc).isoformat()}


def prepare_action(url: str, title: str, company: str, facts: dict | None = None, rules: dict | None = None) -> dict:
    """Check history and live posting before a single authorized action. Only reserved permits execution."""
    platform, key, canonical = listing_identity(url)
    existing = attempt_status(platform,key)
    if platform == "feishu":
        from feishu_applications import lookup_job
        history = lookup_job(canonical)
        if history["status"] in {"submitted","unverified"}:
            if history["status"] == "submitted" and existing["state"] == "unverified":
                confirm_attempt(platform,key)
            return {"result":"provider_" + history["status"],"job_id":key}
    if existing["state"] != "unknown":
        return {"result":"already_attempted", **existing}
    fields = dict(facts or {})
    allowed = {"large_employer","internship","city","industry","degree","required_days","advertised_pay_high","pay_unit","description"}
    if fields.keys() - allowed:
        raise ValueError("Unsupported listing facts")
    live = check_listing(canonical)
    if live["listing_state"] != "open":
        return {"result":live["listing_state"], "listing":live}
    if live["title"] != title:
        return {"result":"title_mismatch","listing":live}
    posting = Posting(platform=platform,job_id=key,title=title,company=company,listing_state="open",
                      published_on=live["published_on"],**fields)
    return {"result":reserve_attempt(posting,rules),"listing":live}

def refresh_and_screen(urls: list[str], facts_by_url: dict | None = None, rules: dict | None = None) -> list[dict]:
    """Refresh real postings, apply publication-date filters and rank by interests, without contacting anyone."""
    postings, unavailable, observations = [], [], []
    for url in dict.fromkeys(urls):
        live = check_listing(url)
        if live["listing_state"] != "open":
            unavailable.append({**live, "result":live["listing_state"]})
            continue
        observations.append(live)
        fields = (facts_by_url or {}).get(url, {})
        postings.append(Posting(platform=live["platform"], job_id=live["job_id"], title=live["title"],
                                published_on=live["published_on"], listing_state="open", **fields))
    rows = screen_jobs(postings,rules)
    evidence = {(r["platform"],r["job_id"]):r for r in observations}
    return [{**evidence[(r["platform"],r["job_id"])], **r} for r in rows] + unavailable


def reserve_from_listing(posting: Posting, rules: dict | None = None) -> str:
    """Compatibility entry point for reserving a single posting, with live verification."""
    if posting.platform == "boss":
        url = f"https://www.zhipin.com/job_detail/{posting.job_id}.html"
    else:
        host, sep, job = posting.job_id.partition(":")
        if not sep or not job.isdigit():
            raise ValueError("Use host:position_id or call prepare_action with the posting URL")
        url = f"https://{host}/campus/position/{job}/detail"
    facts = posting.model_dump(include={"city","degree","required_days","description","industry","advertised_pay_high","pay_unit"})
    return prepare_action(url, posting.title, posting.company, facts, rules)["result"]
