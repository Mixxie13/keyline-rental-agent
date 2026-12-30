"""Run all four fixtures with a real local server, in an isolated database."""

import json
import tempfile
from pathlib import Path

import agent


def smoke():
    if agent.MODE != "local":
        raise SystemExit(
            "Start llama-server, then run AGENT_MODE=local python smoke.py"
        )
    with tempfile.TemporaryDirectory() as folder:
        agent.DB = str(Path(folder) / "smoke.sqlite3")
        agent.initialize()
        traces = {}
        for scenario in agent.CASES:
            calls = []
            traces[agent.run(scenario, capture=calls)] = calls
        data = agent.snapshot()
        results = {r["scenario"]: r for r in data["runs"]}
        for run in data["runs"]:
            run["tool_calls"] = traces[run["id"]]
            assert run["tool_calls"]
        assert data["leads"] == 3
        assert "is available" in results["new"]["draft"]
        assert results["repeat"]["state"] == "Needs review"
        assert all(e["action"] != "save_lead" for e in results["repeat"]["events"])
        assert "verify" in results["unknown"]["draft"]
        assert results["error"]["events"][-1]["detail"] == "Inventory timeout"
        print(json.dumps(list(reversed(data["runs"])), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    smoke()
