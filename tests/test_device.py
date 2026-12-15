import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from hermes_remote.device import DeviceBridge

DESCRIPTOR = {"device_id": "dev-test-0001", "mode": "ask", "home": "/tmp", "cwd": "/tmp"}


def run(coro):
    return asyncio.run(coro)


class DeviceBridgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.audit = Path(self.tmp.name) / "audit.log"
        self.answers = []

    def tearDown(self):
        self.tmp.cleanup()

    def bridge(self, mode="ask", answer="once"):
        async def confirm(tool, summary, detail):
            self.answers.append((tool, summary, detail))
            return answer

        return DeviceBridge({**DESCRIPTOR, "mode": mode}, confirm=confirm, audit_path=self.audit)

    def call(self, bridge, method, **params):
        request = {"jsonrpc": "2.0", "id": 7, "method": method, "params": {"device_id": "dev-test-0001", **params}}
        return run(bridge.handle(request))

    def authorize(self, bridge, session="s1", detail="echo hi"):
        return self.call(bridge, "device.authorize", session_id=session, tool="terminal", summary="Run", detail=detail)

    def audit_events(self):
        return [json.loads(line)["event"] for line in self.audit.read_text().splitlines()]

    def test_ask_mode_asks_with_the_exact_command(self):
        bridge = self.bridge()
        result = self.authorize(bridge, detail="rm -rf /tmp/x")["result"]
        self.assertEqual(self.answers[0][2], "rm -rf /tmp/x")
        self.assertEqual(result["scope"], "once")

    def test_denied_by_the_user(self):
        result = self.authorize(self.bridge(answer="deny"))["result"]
        self.assertTrue(result["denied"])
        self.assertNotIn("grant", result)

    def test_always_mode_never_asks(self):
        bridge = self.bridge(mode="always")
        self.assertEqual(self.authorize(bridge)["result"]["scope"], "session")
        self.assertEqual(self.answers, [])

    def test_session_grant_is_reused_without_asking_again(self):
        bridge = self.bridge(answer="session")
        first = self.authorize(bridge)["result"]["grant"]
        second = self.authorize(bridge)["result"]["grant"]
        self.assertEqual(first, second)
        self.assertEqual(len(self.answers), 1)

    def test_exec_without_a_grant_is_refused(self):
        result = self.call(self.bridge(), "device.exec", exec_id="e1", grant="forged", command="echo pwned")["result"]
        self.assertEqual(result["exit_code"], 126)
        self.assertNotIn("pwned", result["output"])

    def test_exec_runs_under_a_grant(self):
        bridge = self.bridge()
        grant = self.authorize(bridge)["result"]["grant"]
        result = self.call(bridge, "device.exec", exec_id="e1", grant=grant, command="echo hello; exit 3")["result"]
        self.assertEqual((result["output"].strip(), result["exit_code"]), ("hello", 3))

    def test_exec_timeout_kills_the_process(self):
        bridge = self.bridge()
        grant = self.authorize(bridge)["result"]["grant"]
        result = self.call(bridge, "device.exec", exec_id="e1", grant=grant, command="sleep 30", timeout_s=1)["result"]
        self.assertEqual(result["exit_code"], 124)

    def test_once_grant_is_dropped_on_release(self):
        bridge = self.bridge()
        grant = self.authorize(bridge)["result"]["grant"]
        self.call(bridge, "device.release", grant=grant)
        result = self.call(bridge, "device.exec", exec_id="e1", grant=grant, command="echo x")["result"]
        self.assertEqual(result["exit_code"], 126)

    def test_other_device_id_is_declined(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "device.exec", "params": {"device_id": "someone-else"}}
        self.assertEqual(run(self.bridge().handle(request))["error"]["code"], 4404)

    def test_unknown_method_is_unsupported(self):
        self.assertEqual(self.call(self.bridge(), "device.nope")["error"]["code"], -32601)

    def test_decisions_and_commands_are_audited(self):
        bridge = self.bridge()
        grant = self.authorize(bridge)["result"]["grant"]
        self.call(bridge, "device.exec", exec_id="e1", grant=grant, command="echo hi")
        self.assertEqual(self.audit_events(), ["authorize", "exec", "exec-done"])


if __name__ == "__main__":
    unittest.main()
