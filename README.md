# BOSS Zhipin MCP

A local macOS MCP server for searching internships and reading recruiter conversations on BOSS 直聘. Sign in once in a dedicated Electron window. The Electron reader then loads the website in a hidden window and exits after each query. Optional Chrome tools support reviewing a job, drafting a message and starting a conversation.

[简体中文安装与使用](README.zh-CN.md) · [Tools and event service](docs/tools.md) · [Privacy](PRIVACY.md)

## Quick start

Install Python 3.12, Node.js 22.12+ with npm, Git and the Codex CLI. On macOS:

```sh
git clone https://github.com/Xanaxxxxxx/boss-zhipin-mcp.git
cd boss-zhipin-mcp
./install.sh
./bin/boss-mcp login
```

Scan the QR code in the BOSS window and complete any verification requested by the site. Close the login window after the inbox or jobs page loads. Then register the local server:

```sh
codex mcp add boss-zhipin -- "$PWD/bin/boss-mcp" stdio
codex mcp list
```

Open a new Codex chat and ask: “Use electron_read to search Shenzhen internships for Python.” For chat history, ask for a conversation with a specific recruiter by their displayed name. Opening a conversation may mark it read.

## Architecture

| Component | Role |
| --- | --- |
| Codex stdio server | Exposes job and chat tools to the local MCP client. |
| Electron reader | Uses an isolated persistent login profile and reads the rendered BOSS jobs or chat page. Jobs default to Shenzhen internships. |
| Chrome adapter | Uses macOS Accessibility and AppleScript for Chrome-only tools. Chrome needs its own BOSS login. These operations can bring a window forward. |
| Optional event service | Polls inbox previews while a subscription is active, stores a baseline in SQLite, and sends signed webhooks when a preview changes. |

The release targets macOS. Website changes, expired sessions and BOSS verification can interrupt a query. This project is independent of BOSS 直聘. The local-first layout and separate login flow were inspired by [lms-cli](https://github.com/zs-andy/lms-cli).
