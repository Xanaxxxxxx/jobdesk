"""MCP adapter for JobDesk's shared application service."""
import os
from mcp.server.fastmcp import FastMCP
import application_service as service

mcp = FastMCP("jobdesk-batches")
for tool in (service.get_preferences, service.update_preferences, service.screen_jobs, service.refresh_and_screen,
             service.confirm_attempt, service.batch_report, service.attempt_status, service.check_listing, service.prepare_action):
    mcp.tool()(tool)

mcp.tool(name="reserve_attempt")(service.reserve_from_listing)

if __name__ == "__main__":
    os.umask(0o077)
    mcp.run()
