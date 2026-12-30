"""Made-up racing in which it is known how good every dog is and what every trap is worth."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

from greyhound_backtest import Race, Result, Runner


def world(seed: int, *, races: int = 2000, dogs: int = 200, days: int = 500, spread: float = 0.8, rail: float = 0.0) -> list[Result]:
    """Dog 1 is the best and each one after it a little worse. ``rail`` is what trap 1 is worth, and the other traps are worth nothing."""
    luck, out = random.Random(seed), []
    skill = [spread * (1.6 - 3.2 * n / dogs) for n in range(dogs)]
    for n in range(races):
        day = (date(2025, 1, 1) + timedelta(days=n * days // races)).isoformat()
        entered = luck.sample(range(dogs), 6)
        runners = tuple(Runner(str(h + 1), f"9{h % 20:02}", k + 1, f"Dog {h}", f"Trainer {h % 20}") for k, h in enumerate(entered))
        left = {r.dog: math.exp(skill[h] + rail * (r.trap == 1)) for r, h in zip(runners, entered)}
        order: list[str] = []
        while left:
            dog = luck.choices(list(left), weights=list(left.values()))[0]
            order.append(dog)
            del left[dog]
        early = {r.dog: round(4 - skill[h] / 4 + luck.gauss(0, 0.2), 2) for r, h in zip(runners, entered)}
        out.append(Result(Race(str(n + 1), day, runners, "Made-up Park", 480, "A3"), order[0], {d: round(1 - k / 5, 3) for k, d in enumerate(order)},
                          {r.dog: round(29 - skill[h] / 2 + luck.gauss(0, 0.4), 2) for r, h in zip(runners, entered)}, early))
    return out
