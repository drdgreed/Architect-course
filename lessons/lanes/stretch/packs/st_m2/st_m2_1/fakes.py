"""Offline stand-in for the model on the ST-2.1 toy planning task. No network, no key.

It reads the prompt markers described in the ST-2.1 spec and answers like a model with a
short-sighted heuristic: it likes states close to the target. Usage counts come from prompt and
reply length, so cost follows what the code actually sends.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace as NS

OPS = {"add7": lambda n: n + 7, "dbl": lambda n: n * 2, "sub3": lambda n: n - 3}


def _field(prompt, name):
    return int(re.search(r"^%s: (-?\d+)$" % name, prompt, re.M).group(1))


class ToyPlannerClient:
    def __init__(self, garbage_scores=False, bad_action=False):
        self.calls, self.messages = [], self
        self.garbage_scores, self.bad_action = garbage_scores, bad_action

    def create(self, **kw):
        prompt = kw["messages"][0]["content"]
        self.calls.append(prompt)
        task = prompt.split("\n", 1)[0].replace("TASK: ", "")
        state, target = _field(prompt, "STATE"), _field(prompt, "TARGET")
        ranked = sorted(OPS, key=lambda o: (abs(target - OPS[o](state)), list(OPS).index(o)))
        if task == "act":
            text = json.dumps({"op": "teleport" if self.bad_action else ranked[0]})
        elif task == "propose":
            text = json.dumps({"ops": ranked})
        elif task == "score":
            text = "very promising" if self.garbage_scores else str(max(0, 10 - abs(target - state) // 3))
        else:
            raise AssertionError("unknown task marker %r" % task)
        usage = NS(input_tokens=len(prompt) // 4 + 1, output_tokens=len(text) // 4 + 1)
        return NS(stop_reason="end_turn", content=[NS(type="text", text=text)], usage=usage)
