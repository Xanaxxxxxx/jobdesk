import re
from fastmcp import FastMCP
from electron_backend import ready, run, session

mcp = FastMCP("BOSS 直聘 Electron")
selected = None
filters = {}
# Some BOSS pages discard the editor when its hidden window closes.
drafts = {}


@mcp.tool()
def list_jobs(limit: int = 15) -> list[dict]:
    """Read job cards using the most recent search filters."""
    with session():
        return ready("jobs", **filters, limit=max(0,limit))["jobs"]


@mcp.tool()
def search_jobs(query: str, city_code: str="101280600", internship: bool=True) -> list[dict]:
    """Search in hidden Electron, defaulting to Shenzhen internships."""
    if not query.strip() or len(query)>100 or not re.fullmatch(r"[0-9]{9}",city_code):
        raise ValueError("Invalid keyword or city")
    with session():
        params=dict(keyword=query, city=city_code, internship=internship)
        rows=ready("jobs", **params)["jobs"]
        filters.update(params)
        return rows


@mcp.tool()
def electron_read(view: str="jobs", keyword: str="") -> dict:
    """Read Shenzhen internships, inbox previews, or loaded history by exact contact name."""
    if view not in ("jobs","inbox","history") or len(keyword)>100:
        raise ValueError("无效的视图或关键词")
    with session():
        return run(view,keyword=keyword)


@mcp.tool()
def list_chats() -> list[list[str]]:
    """Read loaded contact previews with time and delivery status."""
    with session():
        return ready("inbox")["previews"]


@mcp.tool()
def show_chats() -> int:
    """Check the inbox in hidden Electron and return the number of loaded conversations."""
    return len(list_chats.fn())


@mcp.tool()
def open_chat(contact: str, company: str) -> list[str]:
    """Select a unique contact and company. Opening a conversation may mark it read."""
    global selected
    with session():
        ready("conversation", contact=contact, company=company)
        selected=(contact,company)
        return list(selected)


@mcp.tool()
def read_chat() -> dict:
    """Read the contact, position and loaded messages of the selected conversation."""
    with session():
        if not selected:
            raise ValueError("请先用 open_chat 选择联系人和公司")
        return ready("conversation",contact=selected[0],company=selected[1])["conversation"]


def draft_operation(mode, contact, company, position, expected, text):
    with session():
        if selected != (contact,company):
            raise ValueError("请先选择相符的会话")
        key=(contact,company,position)
        previous=drafts.get(key)
        if mode=="send":
            # An uncertain transport result must never re-arm a submitted draft.
            drafts.pop(key,None)
        result=ready(mode,contact=contact,company=company,position=position,
                     expected=expected,text=text,staged=previous)["result"]
        if mode=="draft":
            if text:
                drafts[key]=text
            else:
                drafts.pop(key,None)
        return result


@mcp.tool()
def set_draft(contact: str, company: str, position: str, expected: str, text: str) -> str:
    """Replace the matching draft in the selected conversation."""
    return draft_operation("draft",contact,company,position,expected,text)


@mcp.tool()
def send_draft(contact: str, company: str, position: str, text: str) -> str:
    """Send the exact draft once after explicit authorization."""
    if not text.strip(): raise ValueError("草稿为空")
    return draft_operation("send",contact,company,position,text,text)


def job(mode, job_id, **params):
    if not re.fullmatch(r"[a-zA-Z0-9_~-]+",job_id): raise ValueError("职位编号无效")
    with session():
        return ready(mode,job_id=job_id,**params)["result"]


@mcp.tool()
def open_job(job_id: str) -> str:
    """Read a specific job detail in hidden Electron."""
    return job("detail",job_id)


@mcp.tool()
def start_chat(job_id: str, company: str, position: str, facts: dict | None = None, rules: dict | None = None) -> str:
    """Initiate contact once after matching job, company and first-contact button."""
    from application_service import prepare_action
    if not re.fullmatch(r"[a-zA-Z0-9_~-]+", job_id):
        raise ValueError("Invalid BOSS job ID")
    prepared = prepare_action(f"https://www.zhipin.com/job_detail/{job_id}.html",position,company,facts,rules)
    if prepared["result"] != "reserved":
        return prepared["result"]
    return job("greet",job_id,company=company,position=position)


if __name__=="__main__":
    mcp.run(transport="stdio")
