"""A recording fake of the Managed Agents client surface used by the lab. No network."""
from types import SimpleNamespace as NS


class _Stream:
    def __init__(self, events):
        self.events = events

    def __enter__(self):
        return iter(self.events)

    def __exit__(self, *a):
        return False


class FakeClient:
    def __init__(self, events=None):
        self.calls = []
        default = [NS(type="agent.message", content=[NS(type="text", text="done")]),
                   NS(type="agent.tool_use", name="bash"),
                   NS(type="session.status_idle", stop_reason="end_turn")]
        self._events = events if events is not None else default
        rec = self.calls
        outer = self

        class Agents:
            def create(self, **kw):
                rec.append(("agents.create", kw)); return NS(id="agent_1", version=1)
            def archive(self, id):
                rec.append(("agents.archive", id))

        class Envs:
            def create(self, **kw):
                rec.append(("environments.create", kw)); return NS(id="env_1")
            def delete(self, id):
                rec.append(("environments.delete", id))

        class Events:
            def stream(self, sid):
                rec.append(("events.stream", sid)); return _Stream(outer._events)
            def send(self, sid, events):
                rec.append(("events.send", sid, events))

        class Sessions:
            events = Events()
            def create(self, **kw):
                rec.append(("sessions.create", kw)); return NS(id="sesn_1")
            def delete(self, id):
                rec.append(("sessions.delete", id))

        self.beta = NS(agents=Agents(), environments=Envs(), sessions=Sessions())

    def names(self):
        return [c[0] for c in self.calls]
