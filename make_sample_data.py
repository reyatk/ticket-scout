"""
make_sample_data.py
-------------------
Builds fake_events.json from REAL upcoming shows (SeatGeek API) with
SIMULATED prices, because no free API gives real ticket prices.

For each real show, one row is made per platform that lists it.
Every row is marked "price_source": "simulated" so nobody mistakes
the prices for real ones.

Run:  python make_sample_data.py
"""

import json
import random

from live_shows import search_live_shows

# Artists to pull real shows for. Artists with no upcoming shows are skipped.
ARTISTS = ["Olivia Rodrigo", "Sabrina Carpenter", "SZA", "Billie Eilish"]

OUTPUT_FILE = "fake_events.json"

# Same seed = same "random" prices every run, so results are repeatable.
random.seed(42)


def make_prices(base_price):
    """
    Make one platform's simulated prices for a show.

    Rule:
      - starting price = base price, nudged up or down a little
      - top price = 2 to 3 times the starting price

    Returns:
        (min_price, max_price) as whole dollars.
    """
    
    min_price = random.randint(base_price - 15, base_price + 15)

    
    max_price = random.randint(min_price * 2, min_price * 3)

    return min_price, max_price


def main():
    rows = []

    for artist in ARTISTS:
        shows = search_live_shows(artist)
        print(f"{artist}: {len(shows)} real shows")

        for show in shows:
            # One base price per show, shared by every platform.
            base_price = random.randint(60, 200)

            # SeatGeek always lists it, plus any platforms SeatGeek says also do.
            platforms = ["SeatGeek"] + show["also_listed_on"]

            for platform in platforms:
                min_price, max_price = make_prices(base_price)

                # Only the SeatGeek row gets a link: it's the only real link we have.
                if platform == "SeatGeek":
                    url = show["url"]
                else:
                    url = ""

                rows.append({
                    "platform": platform,
                    "artist": artist,
                    "city": show["city"],
                    "date": show["date"],
                    "venue": show["venue"],
                    "min_price": min_price,
                    "max_price": max_price,
                    "url": url,
                    "price_source": "simulated",
                })

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    print(f"Saved {len(rows)} rows to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
