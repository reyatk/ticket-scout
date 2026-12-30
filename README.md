# Ticket Scout

Ticket Scout is an AI agent that helps people find concerts and compare ticket prices across platforms. It has 2 tools: one gets real shows from SeatGeek, and one compares ticket prices. The agent reads the question and picks the right tool using the tools' descriptions and its instructions. A key design choice was that the AI handles language while Python handles the math, so prices are never made up.

![Ticket Scout dashboard](docs/dashboard.png)

> **About the data:** the shows are **real** (dates, cities, venues, and which platforms list them come from the SeatGeek API). The **prices are simulated**, because no free API provides real ticket prices. `make_sample_data.py` builds the price data from real shows, and every chart and table labels the prices as simulated.

## Example questions

- *"When is Olivia Rodrigo playing in Brooklyn?"* → `find_live_shows`: real upcoming shows and the platforms that list them
- *"Cheapest Olivia Rodrigo tickets in Inglewood under $150?"* → `find_tickets`: listings ranked cheapest first, with a savings tip when the same show is cheaper on another platform

## How it works

```
You ──► Agent (local LLM, qwen2.5:7b via Ollama)
            │  picks a tool and fills in its inputs
            ├──► find_live_shows(artist, city)          ← SeatGeek API (real shows)
            └──► find_tickets(artist, city, max_budget) ← plain Python (simulated prices)
                    filter → rank → platform savings
            ▼
        Agent writes the answer from tool results only
            ▼
        Dashboard updates → live shows table, price charts, metrics
```

**Agent loop** (`agent.py`): the model reads the question and asks for a tool, the code runs it and sends back the result, and the model writes the final answer. The loop stops after 5 steps, and tool errors go back to the model so it can explain them instead of crashing.

**Visual analytics dashboard** (`dashboard.py`, Streamlit + Plotly):
- Filters for artist, city, platform and budget, all driving the same views
- Headline numbers: listings found, listings within budget, cheapest ticket
- A price-range chart with a budget line, and a same-show comparison across 5 platforms
- Savings tips and a full table view

## Design decisions

- **The AI handles language, Python handles the math.** The model understands the question and explains results. Filtering, sorting and savings are plain Python, so prices are never miscalculated or invented.
- **The agent picks between tools.** "When/where" questions go to real show data; "how much" questions go to the price tool. Tool descriptions and the system prompt decide which.
- **Honest data labels.** Simulated prices are labeled in every chart title, so a screenshot can't be mistaken for real prices.
- **A human makes the purchase.** The agent only returns links. Automating ticket queues or purchases can violate the U.S. BOTS Act and platform terms, so the project stops at recommendations.
- **Secrets stay out of code.** The SeatGeek Client ID lives in a git-ignored `.env` file.
- **Local model.** Runs on Ollama: no AI API cost, and questions never leave the machine.
- **Colorblind-safe, fixed colors.** Each platform keeps one color across every chart and filter.

## Run it

Requires Python 3.11+, [Ollama](https://ollama.com), and a free SeatGeek Client ID from [seatgeek.com/account/develop](https://seatgeek.com/account/develop).

```bash
echo "SEATGEEK_CLIENT_ID=your_client_id" > .env
ollama pull qwen2.5:7b
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python make_sample_data.py             # build price data from real shows
python -m streamlit run dashboard.py   # dashboard + agent
python agent.py                        # agent in the terminal
```

## Project structure

| File | Purpose |
|---|---|
| `agent.py` | Agent loop, system prompt, tool definitions |
| `live_shows.py` | SeatGeek API client (real shows) |
| `make_sample_data.py` | Builds `fake_events.json`: real shows with simulated prices |
| `tools.py` | Price search, ranking, savings analysis |
| `charts.py` | Plotly chart builders |
| `dashboard.py` | Streamlit visual analytics dashboard |

## Roadmap

- [x] Real show data from the SeatGeek API
- [ ] Tool-choice test: measure how often the agent picks the right tool
- [ ] Real prices (Ticketmaster Discovery API, pending developer approval)
- [ ] Multi-agent version: one agent per platform plus a coordinator that merges results
