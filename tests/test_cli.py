from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from greyhound_backtest import cli, collect


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(list(args))
    got = capsys.readouterr()
    return code, got.out, got.err


@pytest.fixture
def kept(server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> str:
    path = str(tmp_path / "races.jsonl")
    code, _, err = run(capsys, "read", "--file", path, *"--from 2025-01-01 --to 2026-05-31".split())
    assert code == 0, err
    server.asked.clear()
    return path


def test_read_then_try_a_rule_without_another_call(server: Any, kept: str, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "run", "winner", "--file", kept)
    assert code == 0, err
    assert "basic guess" in out and "None" not in out and not server.asked
    d = json.loads(run(capsys, "run", "rating", "--file", kept, "--json")[1])
    assert d["races"] > 100 and d["known_before"] > 0 and d["right"] > d["lots"] and d["bands"]


def test_the_file_gives_back_what_was_kept(kept: str, tmp_path: Path) -> None:
    held = collect.load(kept)
    again = str(tmp_path / "again.jsonl")
    collect.keep(again, held)
    assert collect.load(again) == held and held[5].times and not Path(again + ".part").exists()


def test_a_rule_of_your_own(kept: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mine = str(tmp_path / "my_rule.py")
    assert run(capsys, "new", mine)[0] == 0
    assert run(capsys, "new", mine)[0] == 1
    code, out, err = run(capsys, "run", mine, "--file", kept)
    assert code == 0 and "It had an opinion on" in out, err
    for text, said in (("def pick(m, past):\n    return 1 / 0\n", "failed at line 2 of my_rule.py. ZeroDivisionError"), ("def pick(m, past):\n    return 'home'\n", "'home'"),
                       ("x = 1\n", "needs a function called pick"), ("def pick(:\n", "SyntaxError")):
        Path(mine).write_text(text)
        code, out, err = run(capsys, "run", mine, "--file", kept)
        assert code == 1 and not out and said in err, err


def test_a_rule_with_no_opinion(kept: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "quiet.py").write_text("def pick(m, past):\n    return None\n")
    code, out, _ = run(capsys, "run", str(tmp_path / "quiet.py"), "--file", kept)
    assert code == 0 and "no opinion on any" in out


def test_rules_are_listed(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "rules")
    assert code == 0 and "fastest" in out and "None" not in out


def test_mistakes_are_said_plainly(server: Any, kept: str, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((("run", "nothing", "--file", kept), "No rule called"), (("run", "winner", "--file", str(tmp_path / "none")), "No file called"),
                       (("run", "winner", "--file", kept, "--since", "soon"), "--since is a day"), (("run", "winner", "--file", kept, "--since", "2099-01-01"), "No races from that day"),
                       (("read", "--file", kept, *"--from 2025-01-01 --to 2026-05-31".split()), "already there"), (("read", "--file", str(tmp_path / "x"), "--from", "2026-02-01", "--to", "2026-01-01"), "comes after")):
        code, _, err = run(capsys, *args)
        assert code == 1 and said in err, err
    server.fail = [(403, {"error": {"code": "upgrade_required", "message": "Not on this plan."}}, {})]
    code, _, err = run(capsys, "read", "--file", str(tmp_path / "x"), *"--from 2025-01-01 --to 2026-05-31".split())
    assert code == 1 and "paid plan" in err and not (tmp_path / "x").exists()
    monkeypatch.setenv("GREYHOUNDAPI_KEY", "")
    code, _, err = run(capsys, "read", "--file", str(tmp_path / "x"), *"--from 2025-01-01 --to 2026-05-31".split())
    assert code == 1 and "No API key" in err


def test_what_is_read(server: Any, kept: str) -> None:
    held = {x.race.id: x for x in collect.load(kept)}
    # One race was abandoned and one ended in a dead heat.
    assert len(held) == 698 and not {"1", "2"} & set(held)
    assert all([r.trap for r in x.race.runners] == [1, 2, 3, 4, 5, 6] and x.beaten[x.winner] == 1 for x in held.values())
    assert not {"9001", "9002"} & set(held["3"].beaten)
    assert sorted(held["4"].beaten.values()) == [0, 0.2, 0.4, 0.6, 0.8, 1] and len(held["4"].times) == 5 and len(held["5"].race.runners) == 6
    x = held["6"]
    assert x.race.runners[0].name.startswith("Dog") and x.race.runners[0].trainer_name.startswith("Trainer") and x.race.track == "Made-up Park" and x.race.grade == "A3" and len(x.early) == 6


def test_months_are_asked_for_one_by_one(server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "read", "--file", str(tmp_path / "x"), "--from", "2025-01-01", "--to", "2025-03-31")[0] == 0
    assert {q["date_from"] for _, q in server.asked} == {"2025-01-01", "2025-02-01", "2025-03-04"} and all(q["region"] == "GB" and "track_id" not in q for _, q in server.asked)
    code, _, err = run(capsys, "read", "--file", str(tmp_path / "y"), "--from", "soon")
    assert code == 1 and "written as" in err


def test_one_track(server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "read", "--file", str(tmp_path / "x"), "--from", "2025-01-01", "--to", "2025-01-31", "--track", "made-up park")
    assert code == 0 and [q.get("track_id") for p, q in server.asked if p == "/v1/results"][0] == "7", err
    code, _, err = run(capsys, "read", "--file", str(tmp_path / "y"), "--from", "2025-01-01", "--track", "Nowhere")
    assert code == 1 and "No track called Nowhere" in err and "Elsewhere" in err
