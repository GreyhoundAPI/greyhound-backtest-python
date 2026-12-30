"""Does a dog win when it drops to an easier grade? Backs the only one in the race that comes from a harder grade at the same track.

Run: greyhound-backtest run examples/drop_in_grade.py --file races.jsonl
"""


def number(grade):
    """A3 is 3. In Great Britain a lower number is a harder race."""
    return int(grade[1:]) if grade[:1] == "A" and grade[1:].isdigit() else None


def pick(race, past):
    today, found = number(race.grade), []
    for r in race.runners:
        last = past.starts(r.dog, 1)
        if today and last and last[0].race.track == race.track and (number(last[0].race.grade) or 99) < today:
            found.append(r.dog)
    return found[0] if len(found) == 1 else None
