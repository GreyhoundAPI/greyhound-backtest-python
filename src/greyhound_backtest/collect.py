"""Results from the GreyhoundAPI, and the file they are kept in, so they are read once."""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from typing import Any, Callable, Optional

from .api import Api
from .engine import Race, Result, Runner

DAYS_A_CALL = 31  # A month at a time, so that a long read shows how far it is.
RAN = ("runner", "did_not_finish", "disqualified")  # The others were taken out, or were reserves that got no trap.
SMALLEST = 4


def _part(row: dict[str, Any], name: str) -> dict[str, Any]:
    part = row.get(name)
    return part if isinstance(part, dict) else {}


def _whole(v: Any) -> Optional[int]:
    return v if type(v) is int and v > 0 else None


def _seconds(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def result_of(row: dict[str, Any], names: dict[str, str]) -> Optional[Result]:
    """One race, or ``None`` when it was not finished, or has no winner by itself."""
    placed = {p["dog_id"]: p for p in _part(row, "result").get("positions") or [] if isinstance(p, dict) and p.get("dog_id")}
    card = [r for r in row.get("runners") or [] if isinstance(r, dict) and r.get("dog_id")]
    # Who ran stands on the card. Without a card, those with a placing are all there is.
    ran = [r for r in card if r.get("runner_status") in RAN or r.get("runner_status") is None and r["dog_id"] in placed] or list(placed.values())
    dogs = [r["dog_id"] for r in ran]
    place = {d: _whole(placed.get(d, {}).get("position")) for d in dogs}
    traps = [_whole(r.get("trap")) for r in ran]
    day = str(_part(row, "scheduled_start").get("local") or _part(row, "scheduled_start").get("utc") or "")[:10]
    if row.get("status") != "complete" or len(ran) < SMALLEST or len(set(dogs)) < len(dogs) or list(place.values()).count(1) != 1 or not row.get("race_id") or not day:
        return None
    if None in traps or len(set(traps)) < len(traps):
        return None
    known = sorted(p for p in place.values() if p)
    runners, beaten = [], {}
    for r, trap in zip(ran, traps):
        trainer = _part(r, "trainer") or _part(placed.get(r["dog_id"], {}), "trainer")
        dog, who, at = str(r["dog_id"]), str(trainer.get("trainer_id") or ""), place[r["dog_id"]]
        names[dog] = str(r.get("dog_name") or dog)
        if who:
            names[who] = str(trainer.get("name") or who)
        # Dogs on the same place share it, and those with no place share all that are left.
        rank = known.index(at) + (known.count(at) + 1) / 2 if at else (len(known) + 1 + len(ran)) / 2
        beaten[dog] = round((len(ran) - rank) / (len(ran) - 1), 3)
        runners.append(Runner(dog, who, trap or 0, names[dog], names.get(who, "")))
    # By trap: the order the API gives them in tells who won.
    runners.sort(key=lambda r: r.trap)
    race = Race(str(row["race_id"]), day, tuple(runners), str(_part(row, "track").get("name") or ""), _whole(row.get("distance_m")), str(row.get("grade") or ""))
    times, early = ({str(d): t for d in dogs if (t := _seconds(placed.get(d, {}).get(name)))} for name in ("run_time_s", "sectional_s"))
    return Result(race, next(str(d) for d in dogs if place[d] == 1), beaten, times, early)


class NotFound(Exception):
    """No track goes by that name."""


def track_id(api: Api, name: str, region: str) -> int:
    """A track's id, from its name."""
    rows = [r for r in api.rows("/tracks", region=region)]
    found = [r for r in rows if str(r.get("name", "")).lower() == name.lower()]
    if not found:
        raise NotFound(f"No track called {name} in {region}. There are: {', '.join(sorted(str(r.get('name')) for r in rows))}.")
    return int(found[0]["track_id"])


def read(api: Api, region: str, track: Optional[int], first: date, last: date, tell: Callable[[int, int], None]) -> tuple[list[Result], int]:
    """Every race between two days, and how many had to be left out."""
    found: dict[str, Optional[Result]] = {}
    names: dict[str, str] = {}
    at, whole, before = first, (last - first).days + 1, 0
    while at <= last:
        until = min(last, at + timedelta(days=DAYS_A_CALL - 1))
        share = whole / ((until - first).days + 1)
        days: dict[str, Any] = {"date_from": at.isoformat(), "date_to": until.isoformat()}
        for row in api.rows("/results", region=region, track_id=track, **days):
            found[str(row.get("race_id"))] = result_of(row, names)
            tell(len(found), max(len(found), round((before + api.total) * share)))
        before, at = len(found), until + timedelta(days=1)
    held = [x for x in found.values() if x]
    return held, len(found) - len(held)


def keep(path: str, results: list[Result]) -> None:
    """The names on the first line, then one race a line. Written beside the file first, so a run that is cut off leaves nothing half done."""
    names: dict[str, str] = {}
    for x in results:
        for r in x.race.runners:
            names.update({r.dog: r.name, r.trainer: r.trainer_name})
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(json.dumps({"names": names}, ensure_ascii=False) + "\n")
        for x in results:
            q = x.race
            f.write(json.dumps([q.id, q.date, q.track, q.distance_m, q.grade, x.winner, [[r.dog, r.trainer, r.trap, x.beaten[r.dog], x.times.get(r.dog), x.early.get(r.dog)] for r in q.runners]], ensure_ascii=False) + "\n")
    os.replace(path + ".part", path)


def load(path: str) -> list[Result]:
    out = []
    with open(path, encoding="utf-8") as f:
        names: dict[str, str] = json.loads(f.readline() or '{"names": {}}')["names"]
        for line in f:
            key, day, track, distance, grade, winner, rows = json.loads(line)
            runners = tuple(Runner(*r[:3], *(names.get(k, "") for k in r[:2])) for r in rows)
            out.append(Result(Race(key, day, runners, track, distance, grade), winner, {r[0]: r[3] for r in rows}, {r[0]: r[4] for r in rows if r[4]}, {r[0]: r[5] for r in rows if r[5]}))
    return out


def ranged(first: str, last: Optional[str]) -> tuple[date, date]:
    """The days asked for, up to yesterday when the last is left out."""
    return date.fromisoformat(first), date.fromisoformat(last) if last else date.today() - timedelta(days=1)
