import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from hermes_remote.tickets import resolve_endpoint


def fake_hermes(snapshot, ticket="TICKET"):
    store = types.ModuleType("hermes_cli.gateway_connections")
    store.dial_snapshot = lambda connection_id: snapshot
    reach = types.ModuleType("hermes_cli.gateway_connections_reach")
    reach.mint_ws_ticket = lambda connection_id: ticket
    package = types.ModuleType("hermes_cli")
    package.gateway_connections = store
    package.gateway_connections_reach = reach
    return {"hermes_cli": package, "hermes_cli.gateway_connections": store,
            "hermes_cli.gateway_connections_reach": reach}


class ResolveEndpointTest(unittest.TestCase):
    def resolve(self, snapshot, host=None):
        with mock.patch.dict(sys.modules, fake_hermes(snapshot)):
            return resolve_endpoint("c1", Path("/nonexistent"), host)

    def test_oauth_connection_uses_a_ticket(self):
        endpoint = self.resolve({"url": "https://gw.example.com", "token": "", "headers": {},
                                 "entry": {"authMode": "oauth"}})
        self.assertEqual(endpoint.url, "wss://gw.example.com/api/ws?ticket=TICKET")

    def test_token_connection_uses_the_saved_token(self):
        endpoint = self.resolve({"url": "http://lan.example:9119", "token": "a b/c", "headers": {"X-Extra": "1"},
                                 "entry": {"authMode": "token"}})
        self.assertEqual(endpoint.url, "ws://lan.example:9119/api/ws?token=a%20b%2Fc")
        self.assertEqual(endpoint.headers, {"X-Extra": "1"})

    def test_path_prefix_is_kept(self):
        endpoint = self.resolve({"url": "https://gw.example.com/hermes/", "token": "t", "headers": {},
                                 "entry": {}})
        self.assertEqual(endpoint.url, "wss://gw.example.com/hermes/api/ws?token=t")

    def test_host_override(self):
        endpoint = self.resolve({"url": "https://gw.example.com", "token": "t", "headers": {}, "entry": {}},
                                host="other.example.com")
        self.assertTrue(endpoint.url.startswith("wss://other.example.com/"))

    def test_missing_credential_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.resolve({"url": "https://gw.example.com", "token": "", "headers": {}, "entry": {}})

    def test_connection_without_url_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.resolve({"url": None, "token": "", "headers": {}, "entry": {"kind": "ssh"}})


if __name__ == "__main__":
    unittest.main()
