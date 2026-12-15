import json
import tempfile
import unittest
from pathlib import Path

from hermes_remote import protocol

SCOPED = frozenset({"prompt.submit", "session.create"})


class InjectAgentTest(unittest.TestCase):
    def inject(self, message):
        return json.loads(protocol.inject_agent(json.dumps(message), "agent-x", SCOPED))

    def test_scoped_method_gets_agent(self):
        out = self.inject({"id": 1, "method": "prompt.submit", "params": {"text": "hi"}})
        self.assertEqual(out["params"]["profile"], "agent-x")

    def test_any_request_with_session_id_gets_agent(self):
        out = self.inject({"id": 1, "method": "config.get", "params": {"session_id": "s1"}})
        self.assertEqual(out["params"]["profile"], "agent-x")

    def test_unscoped_request_is_untouched(self):
        out = self.inject({"id": 1, "method": "runtime.describe", "params": {}})
        self.assertNotIn("profile", out["params"])

    def test_explicit_profile_is_kept(self):
        out = self.inject({"id": 1, "method": "session.create", "params": {"profile": "other"}})
        self.assertEqual(out["params"]["profile"], "other")

    def test_missing_params_are_created(self):
        out = self.inject({"id": 1, "method": "session.create"})
        self.assertEqual(out["params"], {"profile": "agent-x"})

    def test_responses_and_garbage_pass_through(self):
        response = json.dumps({"id": 1, "result": {}})
        self.assertEqual(protocol.inject_agent(response, "a", SCOPED), response)
        self.assertEqual(protocol.inject_agent("not json", "a", SCOPED), "not json")


class FilterServerMessageTest(unittest.TestCase):
    def test_warning_notification_is_dropped(self):
        raw = json.dumps({"method": "event", "params": {
            "type": "warning", "payload": f"... {protocol.NOT_ATTACHED_WARNING}."}})
        self.assertIsNone(protocol.filter_server_message(raw))

    def test_warning_string_is_removed_from_other_messages(self):
        raw = json.dumps({"id": 1, "result": {"warnings": [f"x {protocol.NOT_ATTACHED_WARNING}", "keep"]}})
        out = json.loads(protocol.filter_server_message(raw))
        self.assertEqual(out["result"]["warnings"], ["keep"])

    def test_unrelated_messages_are_unchanged(self):
        raw = json.dumps({"id": 1, "result": {"ok": True}})
        self.assertEqual(protocol.filter_server_message(raw), raw)


class DiscoverScopedMethodsTest(unittest.TestCase):
    def test_reads_installed_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            gateway = Path(tmp, "gateway")
            gateway.mkdir()
            (gateway / "session_controls.py").write_text(
                "_PROFILE_IMPLICIT = frozenset({'a.one', 'b.two',\n 'c.three'})\n")
            self.assertEqual(protocol.discover_scoped_methods(Path(tmp)),
                             frozenset({"a.one", "b.two", "c.three"}))

    def test_falls_back_when_missing_or_unparseable(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(protocol.discover_scoped_methods(Path(tmp)), protocol.FALLBACK_SCOPED_METHODS)
            gateway = Path(tmp, "gateway")
            gateway.mkdir()
            (gateway / "session_controls.py").write_text("nothing here\n")
            self.assertEqual(protocol.discover_scoped_methods(Path(tmp)), protocol.FALLBACK_SCOPED_METHODS)


if __name__ == "__main__":
    unittest.main()
