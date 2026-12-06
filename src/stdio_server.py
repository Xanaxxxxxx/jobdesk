"""Codex stdio entry point. Monitoring has a separate, long-lived event service."""
from events import boss, electron_read, search_jobs, show_chats

for tool in (electron_read, search_jobs, show_chats):
    boss.mcp.tool()(tool)

if __name__ == "__main__":
    boss.mcp.run(transport="stdio")
