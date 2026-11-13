"""
agent.py
--------
Ticket Scout: a single AI agent that finds concert tickets for you.

How it works (the "agent loop"):
    1. You type a request in plain English.
    2. The AI model reads it and decides whether to call a tool.
    3. If it calls a tool, our Python code runs the tool and hands the
       results back to the AI.
    4. The AI writes a final answer from the tool results.

Two tools, and the agent chooses:
    find_live_shows  real upcoming shows from the SeatGeek API (dates, venues,
                     which platforms list them). No prices: SeatGeek's free
                     API doesn't provide them.
    find_tickets     price comparison and platform savings, on sample prices
                     until a pricing API is approved.

Design rule: the AI understands the request and explains the results,
but plain Python does the filtering, sorting and savings math, because
code does math the same way every time. The agent never buys anything;
it only returns links so a human makes the final choice.

Run in Terminal:   python agent.py
Used by dashboard: from agent import run_agent
"""

import json
from typing import Optional

import ollama

from live_shows import search_live_shows
from tools import find_platform_savings, rank_events, search_events

# The local model we downloaded with `ollama pull qwen2.5:7b`.
MODEL = "qwen2.5:7b"

# Safety limit so the agent can't get stuck calling tools forever.
MAX_STEPS = 5

# Instructions the AI sees before every conversation.
SYSTEM_PROMPT = """You are Ticket Scout, an assistant that finds concert tickets.

You have two tools. Pick the one that fits the question:
- find_live_shows: REAL upcoming shows (dates, venues, cities, which platforms
  list them). Use it for "when", "where", "is X touring", "shows near me".
  It has no prices.
- find_tickets: price comparison and savings between platforms. Use it for
  budgets, "cheapest", "how much". Its prices are SAMPLE data: always say so.
If a question needs both, call both.

Rules:
- Always call a tool before answering. Never make up shows, dates or prices.
- Only use facts the tools returned.
- If a tool returns nothing, say so and suggest loosening the city or budget.
- If platform_savings is not empty, add a "Savings tip" line for each one.
- You never buy tickets. End by reminding the user to click a link to buy.
- Use a numbered list. Keep each item to one or two lines.
"""


def find_tickets(artist: str, city: Optional[str] = None, max_budget: Optional[float] = None) -> str:
    """
    Search all ticket platforms for concerts, sorted cheapest first, with platform savings.

    Args:
        artist: Name of the artist or band, for example "Olivia Rodrigo".
        city: City the user wants to see the show in, for example "Atlanta". Leave out if not given.
        max_budget: Most the user will pay for one ticket, in US dollars. Leave out if not given.

    Returns:
        A JSON string with "events" (matching shows) and "platform_savings"
        (shows sold on more than one platform, and how much the cheaper one saves).
    """
    # Models sometimes send empty strings or numbers as text, so clean the inputs.
    city = city or None
    if max_budget in ("", None):
        max_budget = None
    else:
        max_budget = float(max_budget)

    events = rank_events(search_events(artist=artist, city=city, max_budget=max_budget))
    return json.dumps({"events": events, "platform_savings": find_platform_savings(events)})


def find_live_shows(artist: str, city: Optional[str] = None) -> str:
    """
    Get real upcoming shows for an artist from SeatGeek: date, time, venue, city, and other platforms that list it. No prices.

    Args:
        artist: Name of the artist or band, for example "Olivia Rodrigo".
        city: City to filter by, for example "Nashville". Leave out to see every city.

    Returns:
        A JSON string with "shows" (soonest first) and "total".
    """
    shows = search_live_shows(artist=artist, city=city or None)
    return json.dumps({"shows": shows, "total": len(shows)})


# Map tool names (as the AI sees them) to the real Python functions.
AVAILABLE_TOOLS = {"find_tickets": find_tickets, "find_live_shows": find_live_shows}


def run_agent(user_request: str) -> dict:
    """
    Run the agent loop for one request.

    Args:
        user_request: What the user typed, in plain English.

    Returns:
        A dict with:
            "answer":   the agent's final text reply
            "searches": every successful tool call, as {"tool": name, "args": {...}},
                        so other code (like the dashboard) can reuse them
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_request},
    ]
    searches = []

    for step in range(MAX_STEPS):
        # Ask the AI what to do next, telling it which tools exist.
        response = ollama.chat(model=MODEL, messages=messages,
                               tools=[find_tickets, find_live_shows])
        messages.append(response.message)

        # No tool calls means the AI is done and this is the final answer.
        if not response.message.tool_calls:
            return {"answer": response.message.content, "searches": searches}

        # Run every tool the AI asked for and send the results back.
        for call in response.message.tool_calls:
            tool_name = call.function.name
            tool_args = dict(call.function.arguments)
            print(f"  [agent] step {step + 1}: calling {tool_name}({tool_args})")

            tool_function = AVAILABLE_TOOLS.get(tool_name)
            if tool_function is None:
                result = json.dumps({"error": f"Unknown tool: {tool_name}"})
            else:
                try:
                    result = tool_function(**tool_args)
                    searches.append({"tool": tool_name, "args": tool_args})
                except Exception as error:  # Report tool failures back to the AI instead of crashing.
                    result = json.dumps({"error": str(error)})

            messages.append({"role": "tool", "content": result, "tool_name": tool_name})

    return {"answer": "Sorry, I couldn't finish that search. Try rephrasing your request.",
            "searches": searches}


if __name__ == "__main__":
    print("Ticket Scout ready. Type a request, or 'quit' to exit.")
    while True:
        request = input("\nYou: ").strip()
        if request.lower() in ("quit", "exit"):
            break
        if request:
            print("\nTicket Scout:\n" + run_agent(request)["answer"])
