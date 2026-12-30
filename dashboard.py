"""
dashboard.py
------------
Ticket Scout visual analytics dashboard, driven by the AI agent.

Run with:  python -m streamlit run dashboard.py

How it fits together:
    - Type a request in plain English. The agent searches, then writes a
      ranked answer with savings tips.
    - The filters in the sidebar jump to whatever the agent searched for,
      so the charts show the same results the agent is talking about.
    - You can still change any filter by hand to explore further.
    - If the agent looked up real shows (SeatGeek), they appear in their own
      "Live shows" table, kept separate from the sample-price charts.

What makes this visual analytics (not just a chart):
    - Filters (artist, city, platform, budget) let the user explore.
    - Every view reads the same filters, so they always stay in sync.
    - Built-in analysis: best deal, how many shows fit the budget, and how
      much you save by picking the cheaper platform for the same show.
"""

import pandas as pd
import streamlit as st

from agent import run_agent
from live_shows import search_live_shows
from charts import platform_comparison_figure, price_range_figure
from tools import find_platform_savings, load_events, rank_events

BUDGET_STEP = 5  # the budget slider moves in $5 steps


def match_option(value: str, options: list):
    """Return the option that matches value ignoring upper/lower case, or None."""
    for option in options:
        if option.lower() == str(value).strip().lower():
            return option
    return None


def apply_agent_search(search: dict, all_events: list) -> None:
    """
    Copy the agent's search into the sidebar filters (stored in session state).

    Anything the agent left out keeps a sensible default: every city,
    every platform, and the current budget.

    Args:
        search:     The arguments the agent passed to find_tickets.
        all_events: Every event, used to check the agent's values are real.
    """
    artist = match_option(search.get("artist", ""), sorted({e["artist"] for e in all_events}))
    if artist is None:
        return  # agent searched for an artist we have no data on; leave filters alone

    artist_events = [e for e in all_events if e["artist"] == artist]
    cities = sorted({e["city"] for e in artist_events})
    city = match_option(search.get("city") or "", cities)

    st.session_state.artist = artist
    st.session_state.cities = [city] if city else cities
    st.session_state.platforms = sorted({e["platform"] for e in artist_events})

    budget = search.get("max_budget")
    if budget not in (None, ""):
        highest = int(max(e["max_price"] for e in artist_events))
        rounded = int(round(float(budget) / BUDGET_STEP) * BUDGET_STEP)
        st.session_state.budget = max(0, min(highest, rounded))


# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Ticket Scout", layout="wide")
st.title("Ticket Scout")
st.caption("Find real upcoming shows (SeatGeek API) and compare prices across platforms (sample prices).")

all_events = load_events()

# ---------------------------------------------------------------------------
# Ask the agent
# ---------------------------------------------------------------------------
with st.form("ask_agent"):
    request = st.text_input("Ask Ticket Scout",
                            placeholder="e.g. olivia rodrigo in atlanta, budget 150")
    asked = st.form_submit_button("Search")

if asked and request.strip():
    with st.spinner("Ticket Scout is searching..."):
        try:
            result = run_agent(request)
            st.session_state.agent_answer = result["answer"]
            st.session_state.live_shows = None

            for search in result["searches"]:
                if search["tool"] == "find_tickets":
                    # Price search: point the sidebar filters at it.
                    apply_agent_search(search["args"], all_events)
                elif search["tool"] == "find_live_shows":
                    # Live search: fetch the same shows for the live table.
                    args = search["args"]
                    try:
                        st.session_state.live_shows = {
                            "artist": args.get("artist", ""),
                            "shows": search_live_shows(args.get("artist", ""), args.get("city") or None),
                        }
                    except Exception as error:  # e.g. bad key or no internet
                        st.warning(f"Couldn't load the live shows table from SeatGeek ({error}).")
        except Exception as error:  # e.g. Ollama app not open
            st.session_state.agent_answer = None
            st.error(f"The agent couldn't run. Is the Ollama app open? ({error})")

if st.session_state.get("agent_answer"):
    with st.container(border=True):
        st.markdown(st.session_state.agent_answer)

# ---------------------------------------------------------------------------
# Live shows (real data from SeatGeek; shown only after a live search)
# ---------------------------------------------------------------------------
live = st.session_state.get("live_shows")
if live:
    st.subheader(f"Live shows: {live['artist']} ({len(live['shows'])} found)")
    st.caption("Real upcoming shows from the SeatGeek API. SeatGeek's free API has no prices, "
               "so price analysis below uses sample data.")
    if live["shows"]:
        live_table = pd.DataFrame(live["shows"])
        live_table["also_listed_on"] = live_table["also_listed_on"].apply(lambda p: ", ".join(p) or "SeatGeek only")
        st.dataframe(
            live_table[["date", "time", "city", "state", "venue", "also_listed_on", "url"]],
            hide_index=True,
            width="stretch",
            column_config={
                "also_listed_on": st.column_config.TextColumn("Also listed on"),
                "url": st.column_config.LinkColumn("Link", display_text="Open"),
            },
        )
    st.divider()

st.subheader("Price analysis (simulated prices)")

# ---------------------------------------------------------------------------
# Filters (one place, used by every view below)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Filters")
    artists = sorted({e["artist"] for e in all_events})
    if st.session_state.get("artist") not in artists:
        st.session_state.artist = artists[0]
    artist = st.selectbox("Artist", artists, key="artist")

    artist_events = [e for e in all_events if e["artist"] == artist]
    cities = sorted({e["city"] for e in artist_events})
    platforms = sorted({e["platform"] for e in artist_events})

    # Keep saved choices valid when the artist changes (an old city may not exist).
    st.session_state.cities = [c for c in st.session_state.get("cities", cities) if c in cities] or cities
    st.session_state.platforms = [p for p in st.session_state.get("platforms", platforms) if p in platforms] or platforms

    chosen_cities = st.multiselect("City", cities, key="cities")
    chosen_platforms = st.multiselect("Platform", platforms, key="platforms")

    highest_price = int(max(e["max_price"] for e in artist_events))
    st.session_state.budget = min(st.session_state.get("budget", 150), highest_price)
    budget = st.slider("Budget per ticket (USD)", min_value=0, max_value=highest_price,
                       step=BUDGET_STEP, key="budget")

# Apply city and platform filters. Budget is NOT a filter here on purpose:
# the charts show over-budget shows too, with the budget line for context.
events = rank_events([
    e for e in artist_events
    if e["city"] in chosen_cities and e["platform"] in chosen_platforms
])

if not events:
    st.warning("No shows match these filters. Try adding a city or platform.")
    st.stop()

affordable = [e for e in events if e["min_price"] <= budget]

# ---------------------------------------------------------------------------
# Headline numbers
# ---------------------------------------------------------------------------
col1, col2, col3 = st.columns(3)
col1.metric("Listings found", len(events))
col2.metric("Within your budget", f"{len(affordable)} of {len(events)}")
best = events[0]
col3.metric("Cheapest ticket", f"${best['min_price']}",
            help=f"{best['platform']} · {best['city']} · {best['date']}")

# ---------------------------------------------------------------------------
# View 1: price ranges vs budget
# theme=None keeps the chart's own colors so text stays readable in dark mode.
# ---------------------------------------------------------------------------
st.plotly_chart(price_range_figure(events, max_budget=budget,
                                   title=f"{artist}: price range of each show"),
                width="stretch", theme=None)

# ---------------------------------------------------------------------------
# View 2: same show, different platform
# ---------------------------------------------------------------------------
savings = find_platform_savings(events)
st.plotly_chart(platform_comparison_figure(events), width="stretch", theme=None)
if savings:
    for s in savings[:3]:  # top 3 biggest savings
        st.info(f"**{s['show']}**: {s['cheapest_platform']} starts at ${s['cheapest_price']}, "
                f"${s['savings']} less than {s['priciest_platform']}.")
else:
    st.caption("No show is sold on more than one platform with these filters.")

# ---------------------------------------------------------------------------
# Table view: same data as the charts, for exact numbers
# ---------------------------------------------------------------------------
st.subheader("All matching shows")
table = pd.DataFrame(events)[["date", "city", "platform", "min_price", "max_price", "url"]]
table["within_budget"] = table["min_price"] <= budget
st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    column_config={
        "min_price": st.column_config.NumberColumn("From", format="$%d"),
        "max_price": st.column_config.NumberColumn("Up to", format="$%d"),
        "url": st.column_config.LinkColumn("Link", display_text="Open"),
        "within_budget": st.column_config.CheckboxColumn("In budget"),
    },
)
