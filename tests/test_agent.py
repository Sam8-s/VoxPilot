import json
import unittest

from core import agent

ACT = {"status": "act", "action": {"type": "press", "key": "tab"}}


def go(replies, execute=lambda *a: "all steps ran"):
    it = iter(replies)
    return agent.run("goal", lambda r: True, lambda t: None,
                     ask=lambda s, u: json.dumps(next(it)), observe=lambda: "screen",
                     execute=execute, check_stop=lambda: None)


class AgentTests(unittest.TestCase):
    def test_act_then_done(self):
        steps, outcome = go([ACT, {"status": "done"}])
        self.assertEqual(len(steps), 1)
        self.assertTrue(outcome.startswith("done"))

    def test_gives_up_after_failures(self):
        replies = [{"status": "act", "action": {"type": "scroll", "amount": -1}}]
        replies += [dict(replies[0], previous_ok=False)] * 3
        self.assertTrue(go(replies)[1].startswith("gave up"))

    def test_repeat_stops(self):
        self.assertTrue(go([ACT] * 3)[1].startswith("repeating"))

    def test_decline_stops(self):
        steps, outcome = go([ACT], execute=lambda *a: "user declined step 1")
        self.assertTrue(outcome.startswith("user declined"))

    def test_invalid_action_not_run(self):
        self.assertEqual(go([{"status": "act", "action": {"type": "format_disk"}}])[0], [])