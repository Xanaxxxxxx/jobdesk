import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import events
from local_auth import read_token, service_token


class AuthenticationTests(unittest.TestCase):
    def test_rpc_authentication(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            with patch.object(events, "DATA", data), patch.object(events, "STATE", data / "events.sqlite3"), TestClient(events.app) as client:
                token = read_token(data)
                self.assertEqual(token, service_token(data))
                self.assertEqual((data / "http-token").stat().st_mode & 0o777, 0o600)
                rpc = {"jsonrpc":"2.0", "id":1, "method":"tools/list"}
                auth = "Bearer " + token
                for headers in ({}, {"Authorization":"Bearer invalid"}, {"x-boss-client":"codex-local"},
                                [("Authorization", auth), ("Authorization", auth)]):
                    self.assertEqual(client.post("/mcp", json=rpc, headers=headers).status_code, 401)
                self.assertFalse((data / "requests.jsonl").exists())
                self.assertEqual(client.post("/mcp", json=rpc, headers={"Authorization":auth,"Origin":"https://example.org"}).status_code, 403)
                result = client.post("/mcp", json=rpc, headers={"Authorization":auth})
                self.assertTrue(result.json()["result"]["tools"])
                self.assertNotIn(token,(data / "requests.jsonl").read_text())
                os.chmod(data / "http-token", 0o644)
                with self.assertRaises(PermissionError):
                    service_token(data)
