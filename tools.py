"""
tools.py
--------
The "tools" the ticket-scout agent is allowed to call.

Right now the data comes from a local fake file (fake_events.json).
Later, search_events() can be pointed at the real Ticketmaster or
SeatGeek API without changing anything that calls it.
"""

import json
from pathlib import Path
from typing import Optional

# Path to the fake data file, found relative to this script so the
# code works no matter which folder you run it from.
DATA_FILE = Path(__file__).parent / "fake_events.json"


def load_events() -> list:
    """Read every event from the fake data file and return them as a list."""
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def search_events(artist: str, city: Optional[str] = None, max_budget: Optional[float] = None) -> list:
    """
    Find events that match what the user asked for.

    Args:
        artist:     Artist name to search for (not case-sensitive).
        city:       Optional city to filter by (not case-sensitive).
        max_budget: Optional most the user wants to pay for one ticket.
                    An event passes if its CHEAPEST ticket fits the budget.

    Returns:
        A list of matching events. Empty list if nothing matches.
    """
    results = []

    for event in load_events():
        # Skip events for a different artist.
        if event["artist"].lower() != artist.lower():
            continue

        # Skip events in a different city (only if a city was given).
        if city is not None and event["city"].lower() != city.lower():
            continue

        # Skip events whose cheapest ticket is over budget (only if a budget was given).
        if max_budget is not None and event["min_price"] > max_budget:
            continue

        results.append(event)

    return results


def rank_events(events: list) -> list:
    """Sort events from cheapest to most expensive starting price."""
    return sorted(events, key=lambda e: e["min_price"])


def find_platform_savings(events: list) -> list:
    """
    For each show sold on 2+ platforms, work out which is cheaper and by how much.

    A "show" is the same date in the same city.

    Args:
        events: Events to analyze.

    Returns:
        A list of dicts (show, cheapest platform, priciest platform, savings),
        biggest savings first. Empty if no show is on more than one platform.
    """
    shows = {}
    for event in events:
        key = f"{event['date']} · {event['city']}"
        shows.setdefault(key, []).append(event)

    savings = []
    for show, listings in shows.items():
        if len(listings) < 2:
            continue  # only one platform sells it, nothing to compare
        listings = sorted(listings, key=lambda e: e["min_price"])
        cheapest, priciest = listings[0], listings[-1]
        savings.append({
            "show": show,
            "cheapest_platform": cheapest["platform"],
            "cheapest_price": cheapest["min_price"],
            "priciest_platform": priciest["platform"],
            "savings": priciest["min_price"] - cheapest["min_price"],
        })
    return sorted(savings, key=lambda s: s["savings"], reverse=True)


# ---------------------------------------------------------------------------
# Quick self-test: runs only when you type `python3 tools.py`,
# not when another file imports these functions.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    found = search_events(artist="olivia rodrigo", city="Atlanta", max_budget=150)
    for event in rank_events(found):
        print(f"{event['platform']:<13} {event['date']}  from ${event['min_price']}  {event['url']}")
