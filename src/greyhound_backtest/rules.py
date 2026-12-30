"""Rules that come with the tool, to try and to copy from. Each is given the race to come and what was known before it."""

from __future__ import annotations

from .engine import Answer, Past, Race, Rule, best


def winner(race: Race, past: Past) -> Answer:
    """The dog that won the largest share of its last ten races, with five or more behind it."""
    return best({r.dog: past.won(r.dog, 10, least=5) for r in race.runners})


def fastest(race: Race, past: Past) -> Answer:
    """The dog with the best time in its last five races at this track and distance."""
    times = {r.dog: past.fastest(r.dog, race) for r in race.runners}
    return best({k: None if t is None else -t for k, t in times.items()})


def early(race: Race, past: Past) -> Answer:
    """The dog that is quickest to the first line, on average in its last five races at this track and distance."""
    times = {r.dog: past.early(r.dog, race) for r in race.runners}
    return best({k: None if t is None else -t for k, t in times.items()})


def trap(race: Race, past: Past) -> Answer:
    """The dog in the trap that won the largest share at this track and distance."""
    return best({r.dog: past.trap_won(race, r.trap) for r in race.runners})


def trainer(race: Race, past: Past) -> Answer:
    """The dog whose trainer won the largest share with the last hundred runners."""
    return best({r.dog: past.trainer_won(r.trainer) for r in race.runners})


def rested(race: Race, past: Past) -> Answer:
    """The dog with the most days off, of those that ran in the last month."""
    days = {r.dog: past.days_since(r.dog, race.date) for r in race.runners}
    return best({k: float(d) if d is not None and d <= 31 else None for k, d in days.items()})


def rating(race: Race, past: Past) -> Answer:
    """A chance for each dog, from a rating of the dogs and the traps, once half the field has five races."""
    known = sum(len(past.starts(r.dog, 5)) == 5 for r in race.runners)
    return past.chances(race) if 2 * known >= len(race.runners) else None


RULES: dict[str, Rule] = {"winner": winner, "fastest": fastest, "early": early, "trap": trap, "trainer": trainer, "rested": rested, "rating": rating}

STARTER = '''"""A rule for greyhound-backtest. Change it, then: greyhound-backtest run @FILE@ --file races.jsonl"""

from greyhound_backtest import best


def pick(race, past):
    """Answer the dog of one of the runners, a chance for each dog, or None for no opinion.

    race.runners holds the runners by trap. Each has dog, trainer, trap, name and trainer_name.
    race also has date, track, distance_m and grade.
    past knows every result up to the day before:
        past.won(r.dog, 10)              the share won of its last ten races
        past.beaten(r.dog, 10)           the share of its rivals it beat in them
        past.fastest(r.dog, race)        its best time of the last five at this track and distance
        past.early(r.dog, race)          its average time to the first line in them
        past.trap_won(race, r.trap)      the share this trap won at this track and distance
        past.days_since(r.dog, race.date)
        past.starts(r.dog)               all of its races, oldest first
    best() gives the dog with the highest value, or None when there is no single one.
    """
    return best({r.dog: past.beaten(r.dog, 3, least=3) for r in race.runners})
'''
