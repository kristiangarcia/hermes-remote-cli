import os
import sys
import types
import unittest
from unittest import mock

from hermes_remote import __main__ as cli


class ArgumentDefaultsTest(unittest.TestCase):
    def parse(self, env, argv):
        captured = {}

        def fake_run(_coro):
            return 0

        stubs = {"hermes_remote.check": types.ModuleType("check"), "hermes_remote.proxy": types.ModuleType("proxy")}
        for stub in stubs.values():
            stub.run = lambda target: None
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.dict(sys.modules, stubs), \
                mock.patch.object(cli.asyncio, "run", side_effect=fake_run), \
                mock.patch.object(cli, "_target", side_effect=lambda a: captured.setdefault("args", a)):
            cli.main(argv)
        return captured["args"]

    def test_environment_provides_defaults(self):
        args = self.parse({"HERMES_REMOTE_CONNECTION_ID": "c1", "HERMES_REMOTE_HOST": "h.example",
                           "HERMES_REMOTE_AGENT": "a1"}, ["proxy"])
        self.assertEqual((args.connection_id, args.host, args.agent), ("c1", "h.example", "a1"))

    def test_flags_override_environment(self):
        args = self.parse({"HERMES_REMOTE_CONNECTION_ID": "c1", "HERMES_REMOTE_HOST": "h"},
                          ["proxy", "--agent", "other", "--host", "h2"])
        self.assertEqual((args.host, args.agent), ("h2", "other"))

    def test_missing_connection_is_an_error(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(SystemExit):
            cli.main(["proxy"])


if __name__ == "__main__":
    unittest.main()
