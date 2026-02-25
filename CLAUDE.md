# CLAUDE.md

## Project Overview

**Endless Animals** — a kid-friendly (ages 9-10) web app where two real animal photos appear side by side and the user picks the cuter one. When done, the winning animal is displayed on top of a "pile" of all the losers.

Runs locally via Flask at `http://localhost:5051/`. Primarily played on a tablet.

## Build & Run

```bash
# Use the macOS system Python (has flask and requests installed):
/Library/Developer/CommandLineTools/usr/bin/python3 app.py
```

Server starts at `http://localhost:5051/`. No debug mode (disabled due to macOS sandbox permission issues with multiprocessing).

Dependencies (`flask`, `requests`) are already installed in the system Python 3.9. If needed:
```bash
/Library/Developer/CommandLineTools/usr/bin/python3 -m pip install -r requirements.txt
```

## Code Style

- Python 3.9 compatible — use `Optional[dict]` not `dict | None`
- No external audio files — all sounds synthesized via Web Audio API
- No external image assets beyond `placeholder.png` — animal photos come from free APIs
- Vanilla JS, no frameworks — keep it simple

## Project Structure

```
cute-animals/
├── app.py                      # Flask backend: routes, API integration, vote tracking
├── requirements.txt            # flask, requests
├── static/
│   ├── css/
│   │   └── style.css           # Kid-friendly theme (Baloo 2 font), animations, tablet layout
│   ├── js/
│   │   ├── game.js             # Voting flow, 10s timer, pair fetching, leaderboard
│   │   ├── confetti.js         # Canvas-based confetti burst on vote
│   │   └── sounds.js           # Web Audio API: boop, buzzer, whoosh, fanfare
│   └── images/
│       └── placeholder.png     # Fallback if an image fails to load
└── templates/
    ├── index.html              # Voting page
    └── results.html            # Winner + loser pile end screen
```

## Key Design Decisions

- **Port 5051** (not 5050) to avoid conflicting with the to-do list app
- **Wide animal variety** — primary source is Wikipedia/Wikimedia Commons (170+ species list including insects, rodents, jungle animals, savannah animals, marine life, etc.), supplemented by dedicated APIs (Dog CEO, The Cat API, Random Fox, Shibe Online, Random Duck). All free, no auth keys.
- **Specific breed/species names** — dogs show breed (e.g., "Golden Retriever"), cats show breed from API, Wikipedia animals show species name
- **In-memory state** — all data resets on server restart, no database
- **Background caching** — pre-fetches ~20 images on startup; refills when cache drops below 10
- **No-repeat guarantee** — `used_urls` set tracks every URL served per session
- **Variety enforcement** — pairs prefer different animal types (dog vs cat, not dog vs dog)
- **API resilience** — 5s timeout per call; source disabled for 60s after 3 consecutive failures
- **10-second timer** — auto-picks randomly on timeout; 3 consecutive timeouts → auto-end

## API Routes

| Route | Method | Purpose |
|---|---|---|
| `GET /` | — | Voting page |
| `GET /results` | — | Winner + loser pile end screen |
| `GET /api/pair` | JSON | Two animal objects `{id, url, label}` |
| `POST /api/vote` | JSON | Record `{winner_id, loser_id}` |
| `GET /api/leaderboard` | JSON | All animals ranked by votes |
| `GET /api/results` | JSON | Winner + losers for end screen |
| `POST /api/reset` | JSON | Clear all state, start fresh |
