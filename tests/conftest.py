from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from worlds import world


def results() -> list[dict[str, Any]]:
    """The made-up races as the API gives them, winner first, with a few that must not count."""
    rows = []
    for x in world(3, races=700):
        by_place = sorted(x.race.runners, key=lambda r: -x.beaten[r.dog])
        card = [{"trap": r.trap, "rug": r.trap, "dog_id": int(r.dog), "dog_name": r.name, "trainer": {"trainer_id": int(r.trainer), "name": r.trainer_name}, "position": k + 1, "runner_status": "runner"} for k, r in enumerate(by_place)]
        placed = [{**{k: v for k, v in c.items() if k != "runner_status"}, "run_time_s": x.times[r.dog], "sectional_s": x.early[r.dog]} for c, r in zip(card, by_place)]
        rows.append({"race_id": int(x.race.id), "region": "GB", "track": {"track_id": 7, "name": x.race.track, "region": "GB"}, "scheduled_start": {"utc": x.race.date + "T23:30:00Z", "local": x.race.date + "T19:00:00+00:00"},
                     "distance_m": 480, "grade": "A3", "status": "complete", "runners": card, "result": {"positions": placed}})
    rows[0]["status"] = "abandoned"
    rows[1]["result"]["positions"][1]["position"] = 1
    # A dog that was taken out, and a reserve that got its trap; and one that did not get round.
    rows[2]["runners"] += [{"trap": 3, "rug": 3, "dog_id": 9001, "dog_name": "Out", "runner_status": "scratched"}, {"trap": None, "rug": 8, "dog_id": 9002, "dog_name": "Spare", "runner_status": "reserve"}]
    rows[3]["runners"][5].update(runner_status="did_not_finish", position=None)
    del rows[3]["result"]["positions"][5]
    rows[4]["runners"] = None
    return rows


class Server:
    """A small greyhound API with made-up dogs, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.fail: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        self.rows = results()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body, headers = outer.fail.pop(0) if outer.fail else outer.answer(u.path, q)
                raw = json.dumps(body).encode()
                self.send_response(status)
                for k, v in {**headers, "Content-Length": str(len(raw))}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> tuple[int, dict[str, Any], dict[str, str]]:
        if path == "/v1/results":
            rows = [r for r in self.rows if q["date_from"] <= r["scheduled_start"]["local"][:10] <= q["date_to"] and r["region"] == q["region"] and q.get("track_id", "7") == "7"]
        elif path == "/v1/tracks":
            rows = [{"track_id": 7, "name": "Made-up Park", "region": "GB"}, {"track_id": 8, "name": "Elsewhere", "region": "GB"}]
        else:
            return 404, {"error": {"code": "not_found", "message": "No such endpoint."}}, {}
        at, size = int(q.get("cursor", "0")), int(q["limit"])
        return 200, {"data": rows[at:at + size], "meta": {**({} if at else {"total": len(rows)}), "next_cursor": str(at + size) if at + size < len(rows) else None}}, {}


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("GREYHOUNDAPI_KEY", "test")
    monkeypatch.setenv("GREYHOUNDAPI_BASE_URL", s.url)
    monkeypatch.setattr("greyhound_backtest.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
    s.http.server_close()
