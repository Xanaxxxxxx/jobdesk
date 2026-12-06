import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import events


class CallbackRoutingTests(unittest.TestCase):
    @patch.object(events, "proxy_bypass", return_value=False)
    @patch.object(events, "getproxies", return_value={"https": "http://127.0.0.1:6152"})
    def test_only_exact_connector_uses_local_proxy(self, proxies, bypass):
        url = "https://connectors.api.openai.com/events"
        self.assertEqual(events.connector_proxy(url).hostname, "127.0.0.1")
        for other in ("https://example.org", url.replace(".com/", ".com.evil.test/"),
                      url.replace("https:", "http:"), url.replace("https://", "https://user@")):
            self.assertIsNone(events.connector_proxy(other))
        proxies.return_value = {"https": "http://external.example:8080"}
        self.assertIsNone(events.connector_proxy(url))
        proxies.return_value = {"https": "http://127.0.0.1:6152"}
        bypass.return_value = True
        self.assertIsNone(events.connector_proxy(url))
