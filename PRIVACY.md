# Privacy

The BOSS login is stored in Electron's local browser profile. The event database contains subscription information, signing secrets, fingerprints of observed previews, and queued event payloads. The request audit records method names, parameter names, timing and outcomes.

By default these files are stored in `~/Library/Application Support/boss-zhipin-mcp/`. Set BOSS_DATA_DIR to an absolute path to select a different directory for both login and runtime. Keep this directory private. To sign out, close the running services and login window, then remove the electron-profile subdirectory. Removing the event database also removes subscriptions, pending delivery and duplicate-send protection.

Queries contact BOSS. When you enable event subscriptions, the event service sends changed previews to the configured HTTPS callback and can use an HTTPS DNS resolver for callback address validation. Tool results are returned to the MCP client you connect. Login data, chat history and account-specific tunnel configuration are excluded from the repository.

The event service generates a per-installation HTTP bearer credential in the owner-only file `http-token`. Processes running with the same user’s file permissions can read this credential.
