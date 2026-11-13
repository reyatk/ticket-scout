"""
live_shows.py
-------------
Live concert data from the SeatGeek Platform API.

SeatGeek's free API returns real shows (dates, venues, cities, links and
which other platforms list each show) but no ticket prices, so this module
answers "when and where", while tools.py answers "how much".

The Client ID is read from the .env file (SEATGEEK_CLIENT_ID=...), never
written in code, so it can't leak to GitHub.
"""

import os
from typing import Optional

import requests
from dotenv import load_dotenv

API_URL = "https://api.seatgeek.com/2/events"
REQUEST_TIMEOUT_SECONDS = 10
MAX_RESULTS = 50

# SeatGeek's internal provider codes -> names people recognize.
# Codes not listed here (e.g. "open", "open_domain") are internal and skipped.
PROVIDER_NAMES = {
    "ticketmaster": "Ticketmaster",
    "stubhub": "StubHub",
    "vividseats": "Vivid Seats",
    "rapidseats": "RapidSeats",
}

load_dotenv()  # reads .env in the project folder into environment variables


def _client_id() -> str:
    """Return the SeatGeek Client ID from .env, or raise a clear error."""
    client_id = os.getenv("SEATGEEK_CLIENT_ID")
    if not client_id:
        raise RuntimeError("SEATGEEK_CLIENT_ID is missing. Add it to the .env file.")
    return client_id


def _simplify(event: dict) -> dict:
    """Keep only the fields the agent and dashboard need from one SeatGeek event."""
    venue = event.get("venue", {})
    other_platforms = sorted({
        PROVIDER_NAMES[link["provider"]]
        for link in event.get("links", [])
        if link.get("provider") in PROVIDER_NAMES
    })
    return {
        "title": event.get("title", ""),
        "date": event.get("datetime_local", "")[:10],   # "2026-11-15T19:00:00" -> "2026-11-15"
        "time": event.get("datetime_local", "")[11:16],  # -> "19:00"
        "venue": venue.get("name", ""),
        "city": venue.get("city", ""),
        "state": venue.get("state", ""),
        "also_listed_on": other_platforms,
        "url": event.get("url", ""),
    }


def search_live_shows(artist: str, city: Optional[str] = None) -> list:
    """
    Find real upcoming shows for an artist on SeatGeek.

    Args:
        artist: Artist to search for (not case-sensitive).
        city:   Optional city to filter by (not case-sensitive).

    Returns:
        A list of simplified show dicts, soonest first.

    Raises:
        RuntimeError: if the Client ID is missing.
        requests.RequestException: if SeatGeek can't be reached or rejects the request.
    """
    response = requests.get(
        API_URL,
        params={"q": artist, "per_page": MAX_RESULTS, "client_id": _client_id()},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()  # turns 403 (bad key) or 500 errors into exceptions

    shows = []
    for event in response.json().get("events", []):
        # Keyword search can return loosely related events, so require the
        # artist to actually be one of the performers.
        performers = {p.get("name", "").lower() for p in event.get("performers", [])}
        if artist.strip().lower() not in performers:
            continue

        show = _simplify(event)
        if city and show["city"].lower() != city.strip().lower():
            continue
        shows.append(show)

    return sorted(shows, key=lambda s: (s["date"], s["time"]))


# ---------------------------------------------------------------------------
# Quick self-test: `python live_shows.py`
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    for show in search_live_shows("Olivia Rodrigo"):
        platforms = ", ".join(show["also_listed_on"]) or "SeatGeek only"
        print(f"{show['date']} {show['time']}  {show['city']}, {show['state']:<3} {show['venue']:<25} also on: {platforms}")
