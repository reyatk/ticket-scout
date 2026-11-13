# Ticket Scout

An AI agent that finds concerts and compares ticket prices across platforms, plus a visual analytics dashboard the agent drives.

Ask *"when is olivia rodrigo playing in nashville?"* and the agent pulls **real upcoming shows from the SeatGeek API**, including which other platforms (Ticketmaster, StubHub, Vivid Seats) list each show. Ask *"cheapest olivia rodrigo tickets in atlanta under $150"* and it switches to its price tool, ranks shows cheapest first, and points out when the same show is cheaper on another platform. The dashboard updates to match whatever the agent searched.

![Ticket Scout dashboard](docs/dashboard.png)

> **Data:** show schedules, venues and platform listings are **live** (SeatGeek Platform API). SeatGeek's free API does not return prices, so the price comparison uses **sample prices** (`fake_events.json`) and is labeled that way everywhere. The price data layer is isolated in `tools.py` so a pricing API can replace it without changing the agent or dashboard.

## How it works

```
You ──► Agent (local LLM, qwen2.5:7b via Ollama)
            │  chooses a tool and fills in structured arguments
            ├──► find_live_shows(artist, city)          ← SeatGeek API (live)
            │       dates, venues, other platforms listing the show
            └──► find_tickets(artist, city, max_budget) ← plain Python (sample prices)
                    filter → rank → platform savings
            ▼
        Agent writes the answer from tool results only
            ▼
        Dashboard updates → live shows table, price charts, metrics
```

**Agent loop** (`agent.py`): the model reads the request, emits a tool call, the code runs it and returns the results, and the model writes the final answer. It is capped at 5 steps and reports tool errors back to the model instead of crashing.

**Visual analytics dashboard** (`dashboard.py`, Streamlit + Plotly):
- Filters for artist, city, platform and budget, all driving the same views
- Headline metrics: shows found, shows within budget, cheapest ticket
- Price-range chart with a budget line, and a same-show cross-platform comparison
- Automatic savings callouts and a full table view

## Design decisions

- **The LLM handles language, code handles math.** The model interprets requests and explains results. Filtering, sorting and savings are deterministic Python, so prices are never miscalculated or invented.
- **A human makes the purchase.** The agent only returns links. Automating ticket queues or purchases can violate the U.S. BOTS Act and platform terms, so the project deliberately stops at recommendations.
- **Multiple tools, agent decides.** "When/where" questions go to live data; "how much" questions go to the price tool. The system prompt forces the agent to label sample prices.
- **Secrets stay out of code.** The SeatGeek Client ID lives in a git-ignored `.env` file.
- **Local model.** Runs on Ollama: no LLM API cost, and prompts never leave the machine.
- **Colorblind-safe, consistent colors.** Each platform keeps one fixed color across every chart and filter state.

## Run it

Requires Python 3.11+, [Ollama](https://ollama.com), and a free SeatGeek Client ID from [seatgeek.com/account/develop](https://seatgeek.com/account/develop).

```bash
echo "SEATGEEK_CLIENT_ID=your_client_id" > .env
ollama pull qwen2.5:7b
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m streamlit run dashboard.py   # dashboard + agent
python agent.py                        # agent in the terminal
```

## Project structure

| File | Purpose |
|---|---|
| `agent.py` | Agent loop, system prompt, tool definitions |
| `live_shows.py` | SeatGeek API client (live shows) |
| `tools.py` | Price search, ranking, savings analysis (sample prices) |
| `charts.py` | Plotly chart builders |
| `dashboard.py` | Streamlit visual analytics dashboard |
| `fake_events.json` | Sample price listings |

## Roadmap

- [x] Live show data from the SeatGeek API
- [ ] Live prices (Ticketmaster Discovery API, pending developer approval)
- [ ] Multi-agent version: one agent per platform plus a coordinator that merges results
- [ ] Automated tests for the search and savings logic
