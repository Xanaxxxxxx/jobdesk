from time import monotonic, sleep
from urllib.parse import urlsplit
from fastmcp import FastMCP
from ui import ax, attr, val, walk, page, temporary_page

mcp = FastMCP("BOSS 直聘 Chrome")
JOBS = "/web/geek/jobs"
CHAT = "/web/geek/chat"

def classes(e):
    return set(attr(e, "AXDOMClassList") or [])

def find(root, name):
    return [e for e in walk(root) if name in classes(e)]

def one(root, name):
    matches = find(root, name)
    if len(matches) != 1:
        raise ValueError(f"页面未就绪或元素不唯一: {name}")
    return matches[0]

def words(root):
    return [val(e, "AXValue") for e in walk(root) if val(e, "AXRole") == "AXStaticText"]

def press(e):
    if ax.AXUIElementPerformAction(e, "AXPress"):
        raise ValueError("Chrome 未接受点击")

@mcp.tool()
def list_jobs(limit: int = 15) -> list[dict]:
    """Read visible loaded job cards with the current page filters. Salary glyphs are omitted."""
    cards = find(page(JOBS), "job-card-box")
    if not cards:
        raise ValueError("当前页面没有可读取的职位卡片，请检查登录、筛选或验证提示")
    rows = []
    for card in cards[:max(0,limit)]:
        title = one(card,"job-name")
        url = urlsplit(val(title,"AXURL"))
        company = next((val(e,"AXTitle") for e in walk(card) if "/gongsi/" in val(e,"AXURL")), "")
        text = [s for s in words(card) if s and not any(0xe000 <= ord(c) <= 0xf8ff for c in s)]
        rows.append(dict(title=val(title,"AXTitle"),company=company,url="https://www.zhipin.com"+url.path,visible_text=text))
    return rows

@mcp.tool()
def list_chats() -> list[list[str]]:
    """Read displayed contact previews, with their displayed time and delivery status."""
    rows=find(page(CHAT),"friend-content")
    if not rows: raise ValueError("未发现会话列表，请检查消息页")
    return [words(row) for row in rows]

def identity(panel):
    return words(one(panel,"user-info"))[:2]

@mcp.tool()
def open_chat(contact: str, company: str) -> list[str]:
    """Select a unique contact/company pair; opening an unread chat may mark it read."""
    root=page(CHAT)
    rows=[row for row in find(root,"friend-content") if words(row)[1:3]==[contact,company]]
    if len(rows)!=1: raise ValueError("联系人和公司没有唯一匹配")
    press(rows[0])
    deadline=monotonic()+4
    while monotonic()<deadline:
        info=find(root,"user-info")
        if len(info)==1 and words(info[0])[:2]==[contact,company]: return [contact,company]
        sleep(.1)
    raise ValueError("尚未确认对话已切换")

@mcp.tool()
def read_chat() -> dict:
    """Read currently selected conversation, associated position, and loaded messages."""
    panel=one(page(CHAT),"chat-conversation")
    items=[]
    for msg in find(panel,"message-item"):
        kind="outgoing" if "item-myself" in classes(msg) else "incoming"
        if find(msg,"message-card-wrap"): kind="card"
        items.append(dict(kind=kind,visible_text=words(msg)))
    return dict(contact=identity(panel),position=words(one(panel,"left-content")),messages=items)

def editor(contact,company,position,expected):
    panel=one(page(CHAT),"chat-conversation")
    if identity(panel)!=[contact,company] or words(one(panel,"left-content"))[:1]!=[position]:
        raise ValueError("当前联系人、公司或职位已变化")
    field=one(panel,"chat-input")
    if val(field,"AXValue")!=expected: raise ValueError("草稿已变化")
    return panel,field

@mcp.tool()
def set_draft(contact: str, company: str, position: str, expected: str, text: str) -> str:
    """Replace the exact current draft in the named chat. Empty text clears it."""
    _,field=editor(contact,company,position,expected)
    if ax.AXUIElementSetAttributeValue(field,"AXValue",text):
        raise ValueError("Chrome 拒绝编辑")
    editor(contact,company,position,text)
    return "已更新草稿"

@mcp.tool()
def send_draft(contact: str, company: str, position: str, text: str) -> str:
    """Send only on explicit user request for this recipient and exact existing draft. Never auto-retry."""
    if not text.strip(): raise ValueError("草稿为空")
    panel,_=editor(contact,company,position,text)
    button=one(panel,"btn-send")
    if "disabled" in classes(button): raise ValueError("发送按钮不可用")
    press(button)
    return "已点击发送，交付状态请用 read_chat 核对"

def job_path(job_id):
    import re
    if not re.fullmatch(r"[a-zA-Z0-9_~-]+",job_id):
        raise ValueError("职位编号无效")
    return "/job_detail/"+job_id+".html"

@mcp.tool()
def open_job(job_id: str) -> str:
    """Open one specified BOSS job in Chrome and return the rendered job title."""
    path=job_path(job_id)
    with temporary_page("https://www.zhipin.com"+path):
        return job_detail(path)

def job_detail(path):
    deadline=monotonic()+10
    while monotonic()<deadline:
        try:
            root=page(path)
            title=next(val(e,"AXTitle") for e in walk(root) if val(e,"AXRole")=="AXHeading" and val(e,"AXValue")=="1")
            visible=words(root)
            start=visible.index(title) if title in visible else 0
            for stop in ("相似职位","推荐职位","热门职位"):
                if stop in visible[start:]: visible=visible[:visible.index(stop,start)]
            return title+"\n"+" ".join(visible[start:])[:9000]
        except (ValueError,StopIteration):
            sleep(.25)
    raise ValueError("未读到职位标题")

@mcp.tool()
def start_chat(job_id: str, company: str, position: str) -> str:
    """Initiate contact once on an explicitly authorized job. BOSS may send the user's preset greeting immediately."""
    path=job_path(job_id)
    with temporary_page("https://www.zhipin.com"+path):
        job_detail(path)
        return greet(job_id,company,position)

def greet(job_id, company, position):
    nodes=list(walk(page(job_path(job_id))))
    if not any(val(e,"AXRole")=="AXHeading" and val(e,"AXTitle")==position for e in nodes):
        raise ValueError("职位不匹配")
    if not any(val(e,"AXTitle")==company and "/gongsi/" in val(e,"AXURL") for e in nodes):
        raise ValueError("公司不匹配")
    links=[e for e in nodes if val(e,"AXRole")=="AXLink" and val(e,"AXTitle")=="立即沟通"]
    if len(links)!=1: raise ValueError("未找到唯一的首次沟通按钮")
    press(links[0])
    deadline=monotonic()+4
    while monotonic()<deadline:
        try:
            visible=words(page(job_path(job_id)))
            if "已发送" in visible and "继续沟通" in visible:
                return "职位页已显示已发送、继续沟通"
        except ValueError: pass
        sleep(.3)
    return "已点击，须核实会话状态"

if __name__=="__main__":
    mcp.run(transport="stdio")
