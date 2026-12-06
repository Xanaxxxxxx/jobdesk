import ApplicationServices as ax
from AppKit import NSRunningApplication
from urllib.parse import urlsplit
from contextlib import contextmanager
from contextvars import ContextVar
import subprocess
import uuid

INBOX = "boss-assistant-inbox"
selected_fragment = ContextVar("boss_page_fragment", default=None)

def chrome(script, *args):
    result = subprocess.run(["osascript", "-e", script, *args], check=True, capture_output=True, text=True, timeout=20)
    return result.stdout.strip()

def new_window(url, fragment):
    return chrome("""on run argv
        tell application "Google Chrome"
            set w to make new window
            set t to active tab of w
            try
                set URL of t to item 1 of argv
                if item 2 of argv is "minimize" then set minimized of w to true
                return (id of t) as text
            on error msg
                close t
                error msg
            end try
        end tell
    end run""", url+"#"+fragment, "minimize" if fragment == INBOX else "temporary")

@contextmanager
def temporary_page(url):
    fragment = "boss-assistant-" + uuid.uuid4().hex
    tab_id = new_window(url, fragment)
    token = selected_fragment.set(fragment)
    try:
        yield
    finally:
        selected_fragment.reset(token)
        chrome("""on run argv
            set tid to (item 1 of argv) as integer
            tell application "Google Chrome"
                repeat with w in windows
                    if exists (tab id tid of w) then
                        set t to tab id tid of w
                        if URL of t ends with ("#" & item 2 of argv) then close t
                        return
                    end if
                end repeat
            end tell
        end run""", tab_id, fragment)


def attr(e, k):
    err, v = ax.AXUIElementCopyAttributeValue(e, k, None)
    return None if err else v

def children(e):
    return attr(e,'AXChildren') or []

def walk(e):
    yield e
    for c in children(e):
        yield from walk(c)

def val(e,k):
    v=attr(e,k)
    if v is None: return ''
    return str(v.absoluteString() if hasattr(v,'absoluteString') else v)

def page(path):
    fragment = selected_fragment.get() or (INBOX if path == "/web/geek/chat" else None)
    apps=NSRunningApplication.runningApplicationsWithBundleIdentifier_('com.google.Chrome')
    if not apps: raise ValueError('Chrome 未运行')
    app=ax.AXUIElementCreateApplication(apps[0].processIdentifier())
    ax.AXUIElementSetAttributeValue(app,'AXEnhancedUserInterface',True)
    for w in attr(app,'AXWindows') or []:
        stack=[w]
        while stack:
            e=stack.pop()
            if val(e,'AXRole')=='AXWebArea':
                u=urlsplit(val(e,'AXURL'))
                if u.scheme=='https' and u.hostname=='www.zhipin.com' and u.path==path and (fragment is None or u.fragment==fragment): return e
                continue
            stack.extend(children(e))
    raise ValueError('请在一个 Chrome 窗口中显示 BOSS 页面 '+path)

def fields(e):
    return [val(e,k) for k in ('AXRole','AXTitle','AXDescription','AXValue','AXURL')]
