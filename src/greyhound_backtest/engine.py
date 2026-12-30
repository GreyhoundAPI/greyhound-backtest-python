"""Runs a rule over past races in the order they were run, and never shows it a result before its day has passed."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from typing import Any, Callable, Iterable, Mapping, Optional, Union

Answer = Union[None, str, Mapping[str, float]]
"""The dog that wins, a chance for each dog, or ``None`` for no opinion."""


@dataclass(frozen=True)
class Runner:
    """A dog in a race to come, by its id, with the trap it runs from and who trains it."""

    dog: str
    trainer: str
    trap: int = 0
    name: str = ""
    trainer_name: str = ""


@dataclass(frozen=True)
class Race:
    """A race as it stood before the off. There is no result in it, so a rule cannot look. Runners stand by trap."""

    id: str
    date: str
    runners: tuple[Runner, ...]
    track: str = ""
    distance_m: Optional[int] = None
    grade: str = ""


@dataclass(frozen=True)
class Result:
    """A race that was run. ``beaten`` is the share of its rivals each dog beat, ``times`` its time and ``early`` its time to the first line, in seconds."""

    race: Race
    winner: str
    beaten: Mapping[str, float]
    times: Mapping[str, float]
    early: Mapping[str, float]


@dataclass(frozen=True)
class Start:
    """One dog in one past race."""

    race: Race
    runner: Runner
    won: bool
    beaten: float
    time: Optional[float]
    early: Optional[float]


Rule = Callable[[Race, "Past"], Answer]


class Past:
    """What was known before a race: every result up to the day before."""

    def __init__(self) -> None:
        self._dogs: dict[str, list[Start]] = defaultdict(list)
        self._trainers: dict[str, list[Start]] = defaultdict(list)
        self._traps: dict[tuple[str, Optional[int], int], list[bool]] = defaultdict(list)
        self._strength: dict[str, float] = defaultdict(float)
        self._box: dict[tuple[str, Optional[int], int], float] = defaultdict(float)

    def starts(self, dog: str, last: Optional[int] = None) -> list[Start]:
        """A dog's races so far, oldest first, or only the latest ones."""
        found = self._dogs.get(dog, [])
        return found[-last:] if last else list(found)

    def won(self, dog: str, last: int = 10, least: int = 1) -> Optional[float]:
        """The share won of its latest races, or ``None`` with fewer than ``least``."""
        return _share_won([s.won for s in self.starts(dog, last)], least)

    def beaten(self, dog: str, last: int = 10, least: int = 1) -> Optional[float]:
        """The share of its rivals a dog beat in its latest races: 1 when it won them all, about 0.5 for an average one."""
        found = self.starts(dog, last)
        return sum(s.beaten for s in found) / len(found) if len(found) >= max(1, least) else None

    def trainer_won(self, trainer: str, last: int = 100, least: int = 20) -> Optional[float]:
        """The share a trainer won with the latest runners."""
        return _share_won([s.won for s in self._trainers.get(trainer, [])[-last:]], least)

    def trap_won(self, race: Race, trap: int, last: int = 500, least: int = 100) -> Optional[float]:
        """The share that dogs from this trap won of the latest races at the same track and distance."""
        return _share_won(self._traps.get((race.track, race.distance_m, trap), [])[-last:], least)

    def fastest(self, dog: str, race: Race, last: int = 5) -> Optional[float]:
        """The dog's best time in its latest races at the same track and distance, in seconds. Other tracks cannot be compared."""
        return min((s.time for s in self._here(dog, race)[-last:] if s.time is not None), default=None)

    def early(self, dog: str, race: Race, last: int = 5) -> Optional[float]:
        """The dog's average time to the first line in its latest races at the same track and distance, in seconds."""
        found = [s.early for s in self._here(dog, race)[-last:] if s.early is not None]
        return sum(found) / len(found) if found else None

    def _here(self, dog: str, race: Race) -> list[Start]:
        return [s for s in self._dogs.get(dog, []) if s.race.track == race.track and s.race.distance_m == race.distance_m]

    def days_since(self, dog: str, day: str) -> Optional[int]:
        """Days from a dog's latest race to a day."""
        found = self._dogs.get(dog)
        return (date.fromisoformat(day) - date.fromisoformat(found[-1].race.date)).days if found else None

    def rating(self, dog: str) -> float:
        """How strong the races so far say a dog is. Every dog starts at 0."""
        return self._strength.get(dog, 0.0)

    def _weights(self, race: Race) -> list[float]:
        return [math.exp(self.rating(r.dog) + self._box.get((race.track, race.distance_m, r.trap), 0.0)) for r in race.runners]

    def chances(self, race: Race) -> dict[str, float]:
        """The chance of each runner, going by the ratings of the dogs and what each trap is worth at that track and distance. They add up to 1."""
        weights = self._weights(race)
        return {r.dog: w / sum(weights) for r, w in zip(race.runners, weights)}

    def add(self, result: Result) -> None:
        race = result.race
        weights = self._weights(race)
        for r, w in zip(race.runners, weights):
            # What it should have beaten of the others, set beside what it did.
            due = (sum(w / (w + x) for x in weights) - 0.5) / (len(race.runners) - 1)
            missed = result.beaten[r.dog] - due
            box = (race.track, race.distance_m, r.trap)
            # A new dog moves fast, and one with many races slowly. A trap moves much less.
            self._strength[r.dog] += DOG_STEP * missed / (len(self._dogs.get(r.dog, ())) + 2) ** 0.4
            self._box[box] += TRAP_STEP * missed / (len(self._traps.get(box, ())) + 10) ** 0.4
        for r in race.runners:
            start = Start(race, r, r.dog == result.winner, result.beaten[r.dog], result.times.get(r.dog), result.early.get(r.dog))
            self._dogs[r.dog].append(start)
            self._traps[(race.track, race.distance_m, r.trap)].append(start.won)
            if r.trainer:
                self._trainers[r.trainer].append(start)


DOG_STEP, TRAP_STEP = 0.8, 0.2


def _share_won(won: list[bool], least: int) -> Optional[float]:
    return sum(won) / len(won) if len(won) >= max(1, least) else None


def best(values: Mapping[str, Optional[float]]) -> Optional[str]:
    """The dog with the highest value. ``None`` when it shares it, or when fewer than half of the dogs have one."""
    known = sorted(((v, k) for k, v in values.items() if v is not None), reverse=True)
    if not known or 2 * len(known) < len(values) or len(known) > 1 and known[0][0] == known[1][0]:
        return None
    return known[0][1]


def basic(race: Race, past: Past) -> Optional[str]:
    """The guess to beat: the dog that beat the largest share of its rivals in its latest ten starts."""
    return best({r.dog: past.beaten(r.dog, 10) for r in race.runners})


@dataclass(frozen=True)
class Call:
    """What a rule said about one race, and what the basic guess said."""

    result: Result
    answer: Union[None, str, dict[str, float]]
    basic: Optional[str]

    @property
    def pick(self) -> Optional[str]:
        return best(self.answer) if isinstance(self.answer, dict) else self.answer

    @property
    def right(self) -> bool:
        return self.pick == self.result.winner


class BadAnswer(Exception):
    """The rule gave something that is not an answer."""


def _read(answer: Any, race: Race) -> Union[None, str, dict[str, float]]:
    if answer is None:
        return None
    dogs = {r.dog for r in race.runners}
    if isinstance(answer, str) and answer in dogs:
        return answer
    if isinstance(answer, Mapping) and answer and set(answer) <= dogs:
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < math.inf for v in answer.values()) and sum(answer.values()) > 0:
            whole = sum(answer.values())
            return {r.dog: float(answer.get(r.dog, 0)) / whole for r in race.runners}
    raise BadAnswer(f"The rule answered {str(answer)[:80]!r} for race {race.id} on {race.date}. It has to be the dog of one of the runners, a chance for each dog, or None.")


def run(results: Iterable[Result], rule: Rule, since: str = "") -> list[Call]:
    """Asks the rule about every race from ``since`` on. Earlier ones are only there to be known about."""
    past, calls = Past(), []
    ordered = sorted(results, key=lambda x: (x.race.date, x.race.id))
    for day, group in groupby(ordered, key=lambda x: x.race.date):
        todays = list(group)
        # The whole day is asked about first, and added after.
        if day >= since:
            calls += [Call(x, _read(rule(x.race, past), x.race), basic(x.race, past)) for x in todays]
        for x in todays:
            past.add(x)
    return calls


def _share(rows: list[bool]) -> Optional[float]:
    return round(100 * sum(rows) / len(rows), 1) if rows else None


def report(calls: Iterable[Call], *, tries: int = 2000) -> dict[str, Any]:
    """How often the rule picked the winner, beside drawing lots and beside the basic guess on the same races."""
    every = list(calls)
    spoke = [c for c in every if c.pick]
    both = [c for c in spoke if c.basic]
    out: dict[str, Any] = {
        "races": len(every), "answered": len(spoke), "right": _share([c.right for c in spoke]),
        "lots": round(sum(100 / len(c.result.race.runners) for c in spoke) / len(spoke), 1) if spoke else None,
        "compared": len(both), "right_when_compared": _share([c.right for c in both]), "basic_right": _share([c.basic == c.result.winner for c in both]),
        "differed": sum(c.pick != c.basic for c in both), "gain": None, "low": None, "high": None,
        "years": [{"year": y, "answered": len(g), "right": _share([c.right for c in g])} for y, g in _by_year(spoke)],
        "bands": _bands(every),
    }
    days: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c in both:
        d = days[c.result.race.date]
        d[0] += c.right - (c.basic == c.result.winner)
        d[1] += 1
    piles = list(days.values())
    if len(both) >= 200 and len(piles) >= 20:
        # Whole days are drawn again and again: races of one day belong together.
        luck = random.Random(1)
        drawn = sorted(100 * sum(d[0] for d in some) / sum(d[1] for d in some) for some in (luck.choices(piles, k=len(piles)) for _ in range(tries)))
        out.update(gain=round(100 * sum(d[0] for d in piles) / len(both), 1), low=round(drawn[int(tries * 0.025)], 1), high=round(drawn[int(tries * 0.975)], 1))
    return out


def _by_year(calls: list[Call]) -> list[tuple[str, list[Call]]]:
    found: dict[str, list[Call]] = defaultdict(list)
    for c in calls:
        found[c.result.race.date[:4]].append(c)
    return sorted(found.items())


def _bands(calls: list[Call]) -> list[dict[str, Any]]:
    """For a rule that gives chances: what it said about every dog beside what happened."""
    gave = [(p, dog == c.result.winner) for c in calls if isinstance(c.answer, dict) for dog, p in c.answer.items()]
    out, edges = [], (0, 5, 10, 20, 30, 50, 100)
    for low, high in zip(edges, edges[1:]):
        inside = [(p, w) for p, w in gave if low <= p * 100 < high or high == 100 and p == 1]
        if inside:
            out.append({"from": low, "to": high, "dogs": len(inside), "said": round(100 * sum(p for p, _ in inside) / len(inside), 1), "won": _share([w for _, w in inside])})
    return out


def verdict(r: dict[str, Any]) -> str:
    """One sentence, and no surer than the figures are."""
    if r["gain"] is None:
        return "Too few races to compare the rule with the basic guess. It takes 200, on twenty days or more."
    span = f"{r['low']:+.1f} to {r['high']:+.1f} points"
    if r["low"] > 0:
        return f"Better than the basic guess, by {r['gain']:.1f} points. The real difference is probably {span}."
    if r["high"] < 0:
        return f"Worse than the basic guess, by {-r['gain']:.1f} points. The real difference is probably {span}."
    return f"No clear difference from the basic guess: {r['gain']:+.1f} points, and probably {span}. That could be luck."
