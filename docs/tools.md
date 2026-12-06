# Tools and event service

| Tool | Purpose |
| --- | --- |
| electron_read | Use view=jobs with an optional keyword for up to 15 Shenzhen internship cards. Use inbox for loaded previews or history with an exact recruiter display name for loaded conversation text. |
| search_jobs, list_jobs, open_job | Search by keyword and city in Electron, reuse the current search filters or open a specific job ID. |
| show_chats, list_chats, open_chat, read_chat | Read the Electron inbox, list contacts, select an exact contact/company pair and read the selected conversation. |
| set_draft, send_draft | Replace a matching draft or send the exact draft in the named conversation. |
| start_chat | Start communication on a specific job after matching the company and position. BOSS may send the account's preset greeting immediately. |

Use electron_read for background reading. A login_required or verification_required response means the operator must open the login window. page_not_ready indicates that the expected page content did not load before the timeout. All browser operations run in hidden Electron windows. Selecting a conversation applies to subsequent calls on the same MCP server. Drafts staged by that server can be restored into an empty matching editor until the server exits. A conflicting nonempty page draft blocks submission.

## Event service

Run `./bin/boss-mcp events` and keep it running while monitoring. It listens on `127.0.0.1:18797/mcp`; set `BOSS_PORT` to choose another port. Local stdio queries work independently. For Dot, connect the endpoint through your own owner-restricted managed runtime. Every HTTP request requires an Authorization header with the Bearer token stored in the owner-only http-token file in the data directory. Keep this endpoint private. For a managed tunnel with stdio support, set its MCP command to the absolute path of src/tunnel_stdio.py. It reads the credential locally and forwards requests to the service. Set BOSS_DATA_DIR and BOSS_PORT consistently for both processes. To rotate the token, stop both processes, remove http-token, then start the event service before restarting the tunnel.

The HTTP adapter supports tools/list, tools/call and the events/list, events/subscribe and events/unsubscribe extension. A compatible subscriber supplies an HTTPS webhook and handles callback verification and signed delivery. Call monitor_status on this adapter to check active_subscriptions, last_successful_scan and scan_error. Mutating sends on the HTTP adapter require a request_id; reuse the same ID when checking the outcome of an uncertain call.

No subscription is created by installation alone. The configured subscriber receives the event conversation.updated with the contact, company and latest preview. Check the conversation before treating a preview change as an incoming reply.
