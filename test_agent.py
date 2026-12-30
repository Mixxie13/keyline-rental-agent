import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import agent


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = patch.multiple(agent, DB=tmp.name + "/test.sqlite3", MODE="scripted")
        config.start()
        self.addCleanup(config.stop)
        agent.initialize()

    def process(self, key):
        agent.run(key)
        return agent.snapshot()["runs"][0]

    def test_success_and_review(self):
        r = self.process("new")
        self.assertEqual(r["state"], "Needs review")
        self.assertIn("is available", r["draft"])
        self.assertEqual(agent.snapshot()["leads"], 2)
        agent.decide(r["id"], "Approved")
        self.assertIn(
            "nothing sent", agent.snapshot()["runs"][0]["events"][-1]["detail"]
        )
        with self.assertRaises(ValueError):
            agent.decide(r["id"], "Rejected")

    def test_existing(self):
        r = self.process("repeat")
        self.assertNotIn("save_lead", [e["action"] for e in r["events"]])
        self.assertEqual(agent.snapshot()["leads"], 1)

    def test_race(self):
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(agent.run, ["new"] * 4))
        self.assertEqual(agent.snapshot()["leads"], 2)
        self.assertTrue(all(r["draft"] for r in agent.snapshot()["runs"]))

    def test_uncertain(self):
        r = self.process("unknown")
        self.assertIn("verify", r["draft"])
        self.assertNotIn("is available", r["draft"])
        agent.decide(r["id"], "Rejected")
        self.assertEqual(agent.snapshot()["runs"][0]["state"], "Rejected")

    def test_timeout(self):
        r = self.process("error")
        self.assertEqual(
            (r["state"], r["draft"], agent.snapshot()["leads"]), ("Failed", "", 1)
        )
        with self.assertRaises(ValueError):
            agent.decide(r["id"], "Approved")

    def test_forbidden_call(self):
        with patch.object(agent, "choose", return_value=("save_lead", {}, "id")):
            self.assertEqual(self.process("new")["state"], "Failed")
        self.assertEqual(agent.snapshot()["leads"], 1)

    def test_model_error_is_redacted(self):
        with patch.object(agent, "choose", side_effect=RuntimeError("private-value")):
            self.process("new")
        self.assertNotIn("private-value", json.dumps(agent.snapshot()))
