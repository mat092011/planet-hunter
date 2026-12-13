"""Unrelated synthetic tasks for checking the adapter outside astronomy."""

from random import Random


def examples():
    """Create five sets of short questions without a menu or an astronomy context."""
    rng = Random(82901)
    names = ["Ria", "Max", "Jo", "Cam", "Kai"]
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    for i in range(20):
        x, y = rng.sample(range(11, 99), 2)
        yield "addition", f"What is {x} + {y}? Answer with the number only.", str(x + y)
        prices = rng.sample(range(10, 100), len(names))
        labels = ", ".join(f"{n} {p}" for n, p in zip(names, prices, strict=True))
        who = i % len(names)
        yield "lookup", f"Scores are {labels}. Return only the score of {names[who]}.", str(prices[who])
        values = rng.sample(range(10, 99), 5)
        yield "median", f"Return only the median number in {values}.", str(sorted(values)[2])
        start = i % len(days)
        steps = i // len(days) + 1
        question = f"Today is {days[start]}. What day is it {steps} days later? Answer only with the weekday."
        yield "calendar", question, days[(start + steps) % len(days)]
        code = "".join(rng.sample("deghklmnpqrsuvxyz", 5))
        yield "letters", f"Convert {code} to uppercase. Output only the uppercase word.", code.upper()
