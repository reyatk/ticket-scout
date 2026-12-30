"""
charts.py
---------
Chart builders for Ticket Scout. Every function takes a list of events
and returns an interactive Plotly figure, so the same charts work in the
command line script and the dashboard.

Prices in the data are SIMULATED (see make_sample_data.py), and every
chart title says so, because a chart can be screenshotted and shared
without the page around it.

Color rule: each platform always gets the same color, no matter what is
filtered, so users learn "blue = Ticketmaster" once.
"""

import webbrowser
from pathlib import Path
from typing import Optional

import plotly.graph_objects as go

from tools import rank_events, search_events

# Colors from a tested, colorblind-checked palette, in its fixed slot order.
# Each platform always keeps the same color, whatever is filtered.
PLATFORM_COLORS = {
    "Ticketmaster": "#257de0",  # slot 1: blue
    "SeatGeek": "#f47230",      # slot 2: orange
    "StubHub": "#00b894",       # slot 3: aqua
    "Vivid Seats": "#f2a600",   # slot 4: yellow
    "RapidSeats": "#ee7fac",    # slot 5: magenta
}
FALLBACK_COLOR = "#6a4ce2"      # slot 7: violet, for any platform added later

# White text is hard to read on yellow, so that one platform gets dark text.
DARK_TEXT_PLATFORMS = {"Vivid Seats"}

TEXT_PRIMARY = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
SURFACE = "#fcfcfb"
GRID = "#e6e5e0"

# The range chart shows at most this many listings, cheapest first,
# so it stays readable when an artist has dozens of shows.
MAX_RANGE_ROWS = 15

OUTPUT_FILE = Path(__file__).parent / "ticket_prices.html"


def _platform_order(events: list) -> list:
    """Platforms in a fixed order (known ones first), so legends never reshuffle."""
    found = {e["platform"] for e in events}
    known = [p for p in PLATFORM_COLORS if p in found]
    return known + sorted(found - set(known))


def _base_layout(fig: go.Figure, title: str, height: int) -> None:
    """Apply the shared look (colors, fonts, legend) to any figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(color=TEXT_PRIMARY, size=18), x=0.01, xanchor="left"),
        plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE,
        font=dict(color=TEXT_PRIMARY),
        # Legend in one row just above the plot, under the title.
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title_text="",
                    yref="paper"),
        margin=dict(l=20, r=40, t=110, b=60),
        height=height,
    )


def price_range_figure(events: list, max_budget: Optional[float] = None,
                       title: str = "Ticket price ranges") -> go.Figure:
    """
    One horizontal bar per listing, from its cheapest to its most expensive ticket.

    Only the MAX_RANGE_ROWS cheapest listings are drawn; the title says how
    many were left out, and the table view in the dashboard has them all.

    Args:
        events:     Events to plot (already filtered by the caller).
        max_budget: Optional budget, drawn as a dashed line.
        title:      Chart title (" (simulated prices)" is added).

    Returns:
        A Plotly figure.
    """
    all_ranked = rank_events(events)
    shown = all_ranked[:MAX_RANGE_ROWS]
    fig = go.Figure()

    # One trace per platform so each gets its own color and legend entry.
    for platform in _platform_order(shown):
        rows = [e for e in shown if e["platform"] == platform]
        fig.add_trace(go.Bar(
            name=platform,
            y=[f"{e['date']} · {e['city']} · {e['platform']}" for e in rows],
            x=[e["max_price"] - e["min_price"] for e in rows],  # bar length = price spread
            base=[e["min_price"] for e in rows],                 # bar starts at cheapest ticket
            orientation="h",
            marker=dict(color=PLATFORM_COLORS.get(platform, FALLBACK_COLOR), cornerradius=4),
            text=[f"from ${e['min_price']}" for e in rows],
            textposition="inside",
            insidetextanchor="start",
            textfont=dict(color=TEXT_PRIMARY if platform in DARK_TEXT_PLATFORMS else "white"),
            customdata=[[e["platform"], e["city"], e["date"], e["min_price"], e["max_price"]] for e in rows],
            hovertemplate=(
                "<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                "%{customdata[2]}<br>"
                "$%{customdata[3]} – $%{customdata[4]} (simulated)<extra></extra>"
            ),
        ))

    # Build the title: simulated label, budget line key, and how many rows are hidden.
    notes = ["simulated prices"]
    if max_budget is not None:
        notes.append(f"dashed line = your ${max_budget:g} budget")
    if len(all_ranked) > len(shown):
        notes.append(f"{len(shown)} cheapest of {len(all_ranked)} listings")
    full_title = f"{title}<br><sup>{' · '.join(notes)}</sup>"

    # Dashed budget line, drawn BEHIND the bars so it never crosses their labels.
    if max_budget is not None:
        fig.add_vline(x=max_budget, layer="below",
                      line=dict(color=TEXT_SECONDARY, width=2, dash="dash"))

    # Keep bars in cheapest-first order from top to bottom.
    order = [f"{e['date']} · {e['city']} · {e['platform']}" for e in shown]
    fig.update_yaxes(categoryorder="array", categoryarray=order, autorange="reversed", automargin=True)
    fig.update_xaxes(title="Ticket price (USD)", tickprefix="$", gridcolor=GRID,
                     zeroline=False, color=TEXT_SECONDARY, rangemode="tozero")
    _base_layout(fig, full_title, height=160 + 42 * len(shown))
    fig.update_layout(bargap=0.3)
    return fig


def platform_comparison_figure(events: list) -> go.Figure:
    """
    Compare the cheapest ticket on each platform for the same show.

    A "show" is the same date in the same city. Each show is one column,
    with one dot per platform that sells it, side by side, so you can see
    at a glance which platform is cheapest and by how much. (Dots instead
    of grouped bars: not every platform sells every show, and grouped bars
    would leave confusing empty gaps.)

    Args:
        events: Events to compare (already filtered by the caller).

    Returns:
        A Plotly figure.
    """
    shows = sorted(dict.fromkeys(f"{e['date']} · {e['city']}" for e in events))
    fig = go.Figure()

    for platform in _platform_order(events):
        rows = [e for e in events if e["platform"] == platform]
        fig.add_trace(go.Scatter(
            name=platform,
            x=[f"{e['date']} · {e['city']}" for e in rows],
            y=[e["min_price"] for e in rows],
            mode="markers",
            marker=dict(color=PLATFORM_COLORS.get(platform, FALLBACK_COLOR), size=12,
                        line=dict(color=SURFACE, width=2)),  # ring keeps overlapping dots apart
            hovertemplate=f"<b>{platform}</b><br>%{{x}}<br>from $%{{y}} (simulated)<extra></extra>",
        ))

    fig.update_yaxes(title="Cheapest ticket (USD)", automargin=True, tickprefix="$", gridcolor=GRID,
                     zeroline=False, color=TEXT_SECONDARY, rangemode="tozero")
    fig.update_xaxes(color=TEXT_PRIMARY, tickangle=-35, automargin=True,  # angled so many shows fit
                     categoryorder="array", categoryarray=shows)
    title = ("Same show, different platform: cheapest ticket"
             "<br><sup>simulated prices · lower dot = cheaper platform</sup>")
    _base_layout(fig, title, height=480)
    # Place each platform's dot side by side within a show, so close prices don't hide each other.
    fig.update_layout(scattermode="group", scattergap=0.4)
    return fig


if __name__ == "__main__":
    figure = price_range_figure(search_events(artist="Olivia Rodrigo"), max_budget=150,
                                title="Olivia Rodrigo: price range of each show")
    figure.write_html(OUTPUT_FILE)
    print(f"Chart saved to {OUTPUT_FILE}")
    webbrowser.open(OUTPUT_FILE.as_uri())
