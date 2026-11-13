"""
charts.py
---------
Chart builders for Ticket Scout. Every function takes a list of events
and returns an interactive Plotly figure, so the same charts work in the
command line script, the dashboard, and (later) the agent.

Color rule: each platform always gets the same color, no matter what is
filtered, so users learn "blue = Ticketmaster" once.
"""

import webbrowser
from pathlib import Path
from typing import Optional

import plotly.graph_objects as go

from tools import rank_events, search_events

# Colors from a tested, colorblind-checked palette. Fixed per platform.
PLATFORM_COLORS = {
    "Ticketmaster": "#2a78d6",  # blue
    "SeatGeek": "#eb6834",      # orange
}
FALLBACK_COLOR = "#1baf7a"      # aqua, for any platform added later
TEXT_PRIMARY = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
SURFACE = "#fcfcfb"
GRID = "#e6e5e0"

OUTPUT_FILE = Path(__file__).parent / "ticket_prices.html"


def _platform_order(events: list) -> list:
    """Platforms in a fixed order (known ones first), so legends never reshuffle."""
    found = {e["platform"] for e in events}
    known = [p for p in PLATFORM_COLORS if p in found]
    return known + sorted(found - set(known))


def _base_layout(fig: go.Figure, title: str, height: int) -> None:
    """Apply the shared look (colors, fonts, legend) to any figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(color=TEXT_PRIMARY, size=18)),
        plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE,
        font=dict(color=TEXT_PRIMARY),
        # Legend sits above the plot, clear of the budget label at the plot's top edge.
        legend=dict(orientation="h", yanchor="bottom", y=1.08, x=0, title_text=""),
        margin=dict(l=20, r=40, t=110, b=60),
        height=height,
    )


def price_range_figure(events: list, max_budget: Optional[float] = None, title: str = "Ticket price ranges") -> go.Figure:
    """
    One horizontal bar per show, from its cheapest to its most expensive ticket.

    Args:
        events:     Events to plot (already filtered by the caller).
        max_budget: Optional budget, drawn as a labeled dashed line.
        title:      Chart title.

    Returns:
        A Plotly figure.
    """
    events = rank_events(events)
    fig = go.Figure()

    # One trace per platform so each gets its own color and legend entry.
    for platform in _platform_order(events):
        rows = [e for e in events if e["platform"] == platform]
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
            textfont=dict(color="white"),
            customdata=[[e["platform"], e["city"], e["date"], e["min_price"], e["max_price"]] for e in rows],
            hovertemplate=(
                "<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                "%{customdata[2]}<br>"
                "$%{customdata[3]} – $%{customdata[4]}<extra></extra>"
            ),
        ))

    # Dashed budget line with a text label, so it's not identified by color alone.
    if max_budget is not None:
        fig.add_vline(
            x=max_budget,
            line=dict(color=TEXT_SECONDARY, width=2, dash="dash"),
            annotation_text=f"Your budget: ${max_budget:g}",
            annotation_position="top",
            annotation_font=dict(color=TEXT_SECONDARY),
        )

    # Keep bars in cheapest-first order from top to bottom.
    order = [f"{e['date']} · {e['city']} · {e['platform']}" for e in events]
    fig.update_yaxes(categoryorder="array", categoryarray=order, autorange="reversed", automargin=True)
    fig.update_xaxes(title="Ticket price (USD)", tickprefix="$", gridcolor=GRID,
                     zeroline=False, color=TEXT_SECONDARY, rangemode="tozero")
    _base_layout(fig, title, height=140 + 60 * len(events))
    fig.update_layout(bargap=0.35)
    return fig


def platform_comparison_figure(events: list) -> go.Figure:
    """
    Compare the cheapest ticket on each platform for the same show.

    A "show" is the same date in the same city. Bars are grouped by show,
    with one bar per platform, so price differences are easy to spot.

    Args:
        events: Events to compare (already filtered by the caller).

    Returns:
        A Plotly figure.
    """
    shows = sorted(dict.fromkeys(f"{e['date']} · {e['city']}" for e in events))
    fig = go.Figure()

    for platform in _platform_order(events):
        prices = {f"{e['date']} · {e['city']}": e["min_price"] for e in events if e["platform"] == platform}
        fig.add_trace(go.Bar(
            name=platform,
            x=shows,
            y=[prices.get(show) for show in shows],  # None = platform doesn't sell this show
            marker=dict(color=PLATFORM_COLORS.get(platform, FALLBACK_COLOR), cornerradius=4),
            text=[f"${prices[s]}" if s in prices else "" for s in shows],
            textposition="outside",
            textfont=dict(color=TEXT_PRIMARY),
            hovertemplate=f"<b>{platform}</b><br>%{{x}}<br>from $%{{y}}<extra></extra>",
        ))

    fig.update_yaxes(title="Cheapest ticket (USD)", automargin=True, tickprefix="$", gridcolor=GRID,
                     zeroline=False, color=TEXT_SECONDARY, rangemode="tozero")
    fig.update_xaxes(color=TEXT_PRIMARY)
    _base_layout(fig, "Same show, different platform: cheapest ticket", height=420)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08)  # small gap between paired bars
    return fig


if __name__ == "__main__":
    figure = price_range_figure(search_events(artist="Olivia Rodrigo"), max_budget=150,
                                title="Olivia Rodrigo: ticket price ranges by show")
    figure.write_html(OUTPUT_FILE)
    print(f"Chart saved to {OUTPUT_FILE}")
    webbrowser.open(OUTPUT_FILE.as_uri())