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

### JobDesk preferences

The batch MCP stores one local profile in the same SQLite database as the batch ledger. Both providers share it. Use `get_preferences` to inspect effective settings and `update_preferences` to patch individual fields. For example, `{"filters":{"max_days":5},"workflow":{"report_style":"summary"}}`. Lists replace the corresponding list; null resets one key to its default. Omit rules in screening and reservation to inherit the profile. Supply a partial rules object for a single run. The installed provider skills consume the workflow settings. Login and verification handling are fixed. Scheduling and authorization remain separate from preferences.

### Planning and live checks (0.5)

Use `jobdesk preferences show` to inspect the shared profile. `filters.roles` remains a required title match for existing profiles. The separate top-level `interests` list ranks candidates by matching terms in title/description. A profile can set `max_age_days` (calendar days in the configured timezone; zero means today) and/or an inclusive ISO `published_since`. Only verified publication dates qualify for an active date filter.

`jobdesk check URL` opens the official detail page in a hidden browser and returns availability, observed time and publication date where disclosed. Feishu uses a separate public session; the signed-in Chrome tab remains the form interface. Login, verification, unavailable actions and unknown dates are distinct from closure. No periodic monitor is installed by these commands.

`jobdesk plan --explain` accepts JSON on stdin. Supply `urls` for fresh live checks, optional `facts_by_url` for known job attributes, and `rules` for this run. Alternatively supply normalized `postings` for an offline preview. An offline preview never grants a reservation.

For first contact call BOSS `start_chat` with hiring facts such as `{"required_days":4}` if stated in the posting. For Feishu call `prepare_action` with the exact detail/apply URL before clicking Submit. A reservation is consumed by a single authorized attempt. Only the provider receipt or matching history confirms delivery. Use `attempt_status` after an interruption. Feishu `record_application` reconciles its receipt with the shared ledger. Configure optional language-specific paths in the private Feishu profile under `resumes.en` and `resumes.zh`; the existing `resume` setting remains the default.
