#!/usr/bin/env python3
"""Pass a trusted tunnel's stdio JSON-RPC frames to the authenticated local service."""
import http.client
import json
import os
import sys
from pathlib import Path

from local_auth import read_token


def main():
    data = Path(os.environ.get("BOSS_DATA_DIR", Path.home() / "Library/Application Support/boss-zhipin-mcp")).expanduser()
    token = read_token(data)
    port = int(os.environ.get("BOSS_PORT", "18797"))
    for frame in sys.stdin.buffer:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=65)
        try:
            connection.request("POST", "/mcp", body=frame, headers={
                "Content-Type": "application/json", "Authorization": "Bearer " + token,
            })
            response = connection.getresponse()
            body = response.read()
            if response.status == 202:
                continue
            if response.status != 200:
                raise RuntimeError(f"Local service returned HTTP {response.status}")
            sys.stdout.buffer.write(json.dumps(json.loads(body), separators=(",", ":")).encode() + b"\n")
            sys.stdout.buffer.flush()
        finally:
            connection.close()


if __name__ == "__main__":
    main()
