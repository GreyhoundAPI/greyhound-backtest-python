# Test your own greyhound racing theory on past races

Write a short rule in Python for picking the winner of a greyhound race. This tool tries it on past races in date order, shows how often it was right, and sets it beside a basic guess on the same races.

A rule only gets what was known before each race: every result up to the day before, and never the race itself. The race it is given has no result in it, so it cannot look by accident.

The races come from [GreyhoundAPI](https://greyhoundapi.com), which holds greyhound results from Great Britain, Australia and Ireland with every runner, trap, time and sectional. The tool is plain Python with nothing to install beside it.

[Website](https://greyhoundapi.com) · [Documentation](https://greyhoundapi.com/documentation) · [Get a key](https://greyhoundapi.com/account) · [Plans](https://greyhoundapi.com/pricing) · [Support](https://greyhoundapi.com/support)

```bash
pip install git+https://github.com/GreyhoundAPI/greyhound-backtest-python
greyhound-backtest read --track Romford --from 2025-01-01 --file races.jsonl
greyhound-backtest run winner --file races.jsonl
```

## Contents

- [Quick start](#quick-start)
- [Write a rule](#write-a-rule)
- [What it prints](#what-it-prints)
- [What the rules did](#what-the-rules-did)
- [What a rule can ask](#what-a-rule-can-ask)
- [Choices](#choices)
- [How it stays fair](#how-it-stays-fair)
- [Use it in your own code](#use-it-in-your-own-code)
- [The API calls it makes](#the-api-calls-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [key](https://greyhoundapi.com/account), and set it as `GREYHOUNDAPI_KEY`, or paste it when asked. It is not kept. A free key reads the last seven days, and the archive needs a [paid plan](https://greyhoundapi.com/pricing).
2. Read the races of a track, or of a whole country, into a file, once. After that you can try as many rules as you like without another call:

```bash
greyhound-backtest read --track Romford --from 2025-01-01 --file races.jsonl
```

3. Try a rule that comes with it. `greyhound-backtest rules` lists them all:

```bash
greyhound-backtest run early --file races.jsonl
```

Python 3.9 or newer.

## Write a rule

Start from a file that already works:

```bash
greyhound-backtest new my_rule.py
greyhound-backtest run my_rule.py --file races.jsonl
```

A rule is one function, `pick`. This one backs a dog that has won from the trap it runs from today, when it is the only one in the race:

```python
def pick(race, past):
    found = []
    for r in race.runners:
        if any(s.won and s.runner.trap == r.trap and s.race.track == race.track for s in past.starts(r.dog, 5)):
            found.append(r.dog)
    return found[0] if len(found) == 1 else None
```

It answers one of these:

| Answer | Meaning |
|---|---|
| `r.dog` | This runner wins |
| `{r.dog: 0.4, ...}` | A chance for each dog. They are scaled to add up to 1. You then also see how often such chances came true |
| `None` | No opinion. The race is not counted |

Most rules are a figure for each dog, and `best()` picks the highest:

```python
from greyhound_backtest import best

def pick(race, past):
    return best({r.dog: past.trap_won(race, r.trap) for r in race.runners})
```

## What it prints

- **How often it had an opinion, and how often it picked the winner**, beside what drawing lots would do in fields of that size.
- **The same for the basic guess**, on exactly the races where both had an opinion. The basic guess is the dog that beat the largest share of its rivals in its latest ten races.
- **One sentence on whether the difference is real**, with the range it probably lies in. A rule that is right 30% of the time says little until you know what the basic guess did.
- **Each year apart**, since a rule can work in one year only.
- **Said against won**, for a rule that gives chances.

## What the rules did

Read on 26 December 2026: 70,036 races at every track in Great Britain from 31 July 2025, and 3,402 at Sandown Park in Australia from 28 January 2024. The first fifth of each was only there to be known about, which left 56,108 and 2,727 races to test on.

**Great Britain.** Drawing lots would be right 18.5% of the time.

| Rule | Had an opinion | Right | Against the basic guess, on the same races |
|---|---|---|---|
| `fastest`, the best time here | 94% | 24.3% | **2.2 points better**, probably 1.7 to 2.7 |
| `rating`, who beat whom | 99% | 24.3% | **2.0 points better**, probably 1.7 to 2.4 |
| `early`, first to the line | 67% | 22.5% | No clear difference |
| `trainer`, the trainer's record | 67% | 21.8% | No clear difference |
| `drop_in_grade.py`, from the examples | 14% | 20.6% | No clear difference |
| `winner`, the most races won | 68% | 20.2% | 2.5 points worse, probably 3.0 to 2.0 |
| `trap`, the trap that wins most here | 93% | 20.0% | 2.2 points worse, probably 2.6 to 1.6 |
| `rested`, the most days off within a month | 67% | 17.9% | 4.5 points worse, probably 5.1 to 3.9 |

**Sandown Park.** Drawing lots would be right 14.9% of the time.

| Rule | Had an opinion | Right | Against the basic guess, on the same races |
|---|---|---|---|
| `rating` | 62% | 28.8% | **7.1 points better**, probably 4.8 to 9.4 |
| `fastest` | 87% | 27.4% | **5.2 points better**, probably 2.9 to 7.3 |
| `trap` | 97% | 26.3% | **4.0 points better**, probably 2.0 to 6.2 |
| `trainer` | 81% | 25.1% | No clear difference |
| `winner` | 50% | 21.1% | No clear difference |
| `early` | 87% | 20.9% | No clear difference |
| `rested` | 53% | 16.0% | 7.1 points worse, probably 9.9 to 4.2 |

- **Time and rating win in both countries.** The best time at the track and distance, and a rating of who beat whom and of each trap, each did better than recent form.
- **Winning often says less than it seems.** The dog with the most wins was picked right less often than the one that beat the largest share of its rivals. A dog that wins is moved up to better company, which may be why.
- **The trap matters at one track and hardly over a whole country.** At Sandown Park trap 1 won 24.7% of the races and trap 5 won 7.8%. In Great Britain the six traps won between 14.7% and 17.8%.
- **More days off is no good sign.** The dog with the longest break, of those that ran in the last month, did worse than drawing lots in Great Britain.
- **The chances of `rating` came true.** Of 92,016 British dogs given 20 to 30%, 23.5% on average, 22.4% won. In the few races where it was surer at Sandown Park it was too careful: 34% said and 42% won, over 240 dogs.

No rule here is right even three times in ten. Most greyhound races are open, and that is what the figures say first.

## What a rule can ask

`race` has `runners`, by trap, and `date`, `track`, `distance_m` and `grade`. Each runner has `dog` and `trainer`, which are ids, their `name` and `trainer_name`, and `trap`. `past` knows every result up to the day before:

| Call | What it gives |
|---|---|
| `past.won(dog, 10)` | The share won of its last ten races, or `None` for a newcomer. `least=5` wants at least five |
| `past.beaten(dog, 10)` | The share of its rivals it beat in them: 1 for winning them all |
| `past.fastest(dog, race, 5)` | Its best time in the last five races at this track and distance, in seconds |
| `past.early(dog, race, 5)` | Its average time to the first line in them, in seconds |
| `past.trap_won(race, trap)` | The share this trap won of the last 500 races at this track and distance, from a hundred on |
| `past.trainer_won(trainer, 100)` | The share a trainer won with the last hundred runners, from twenty on |
| `past.days_since(dog, race.date)` | Days since it last ran |
| `past.rating(dog)` | A strength from who beat whom, 0 for a newcomer |
| `past.chances(race)` | A chance for each runner, from the ratings of the dogs and what each trap is worth here |
| `past.starts(dog, 5)` | The latest five races. Each has `won`, `beaten`, `time`, `early`, `runner` and `race` |

## Choices

| Choice | What it does |
|---|---|
| `read --region AU` | `GB`, `AU` or `IE`. Great Britain when left out |
| `read --track Romford` | Only this track, which takes far fewer calls. A dog's races at other tracks are then not known |
| `read --from 2024-01-01 --to 2025-12-31` | The days to read. Up to yesterday when `--to` is left out |
| `run --since 2026-01-01` | The first day to count. Earlier races are only there to be known about. Left out, the first fifth of the file is kept for that |
| `run --json` | The whole answer as JSON |

## How it stays fair

- **A whole day is asked about before any of it is known.** A result only counts from the next day on.
- **The runners stand by trap, not by place.** In the order of arrival, a rule that takes the first of two equals would be right far too often. [The tests](tests/test_engine.py) check that trap 1 wins no more than its share in made-up races.
- **The start is not counted.** With no past to go on, every rule would look poor there.
- **Dogs that did not run are taken out**, and so are reserves that got no trap. A dog that did not get round or was disqualified still counts as one that did not win. Races that were not finished, and dead heats for first, are left out.
- **Times are only compared at one track and distance.** A time from another track says nothing here.
- **The range comes from drawing whole days again and again.** Races of one day belong together, and treating them apart would make luck look like skill.
- **Try many rules and one will look good by chance.** Choose your rule on some years, then check it once on another: `--since` does that.

The trap is the one the dog ran from. A reserve that comes in late runs from the trap of the dog it replaces, which was known at the off, but maybe not the evening before.

## Use it in your own code

```python
from greyhound_backtest import report, run, verdict
from greyhound_backtest.collect import load

def pick(race, past):
    return past.chances(race) if all(past.starts(r.dog) for r in race.runners) else None

result = report(run(load("races.jsonl"), pick, since="2026-01-01"))
print(result["right"], result["basic_right"])
print(verdict(result))
```

For anything else in the API, there are [clients for Python, JavaScript, PHP and Go](https://github.com/GreyhoundAPI/sdk). For the traps alone, track by track, there is [greyhound-racing-trap-bias](https://github.com/GreyhoundAPI/greyhound-racing-trap-bias).

## The API calls it makes

| Call | How many |
|---|---|
| [`GET /v1/results`](https://greyhoundapi.com/documentation) | One for every fifty races, a month at a time |
| `GET /v1/tracks` | One, to find a track by its name |

One track takes a small part of the calls that a whole country does, and the tool says how many it made. Trying a rule makes none. Over the minute's limit it waits as long as the API asks.

## Questions

**Can it tell me who will win tomorrow?** No. It tests ideas on races already run.

**Does a rule see the price?** No. The tool asks whether a method finds winners, and has no prices in it.

**Why are Australian fields different?** Up to eight dogs run there and six in Great Britain, so drawing lots gives 12.5% there and 16.7% in Great Britain. Compare a rule within one country.

**My rule is right 25% of the time. Is it good?** In a field of six, drawing lots gives 16.7%. Look at the basic guess beside it: if that was right as often, the rule has only found the easy races.

**Something is wrong or missing.** For the data or your account, use the [support page](https://greyhoundapi.com/support). For this tool, open an [issue](https://github.com/GreyhoundAPI/greyhound-backtest-python/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The data is under the [API's terms](https://greyhoundapi.com/terms).
