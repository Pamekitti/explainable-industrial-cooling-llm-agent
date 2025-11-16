# ThermoTraceAI — Transparent Autonomous Agent for Industrial Cooling Control

<div align="center">

<img src="./thermotrace.jpeg" alt="ThermoTrace Screenshot" width="820" />

</div>

AI agent that perceives a chiller plant’s state, plans control actions, simulates outcomes, self‑evaluates decisions, and explains every step with traceable evidence. Built for Holistic AI Hackathon (Track A: Agent Iron Man • Track B: Agent Glass Box).


## Highlights

- End‑to‑end observability with LangSmith: every agent/tool/LLM step is traced
- FastAPI backend exposes aggregated traces, day timelines (96 slots per day), detailed runs, and human‑readable explanations
- Next.js (Turbopack) frontend with a 24h timeline, agent flowchart, chain‑of‑thought, and final insight
- Robust data interface with strict timestamp validation and clear error surfacing
- Cost/latency/token metrics per run and per day (extensible to carbon estimates)

<details>
<summary>Team</summary>

<img src="./team.jpeg" alt="Team" width="600" />

</details>


## Repository layout

```
explainable-industrial-cooling-llm-agent/
  agent/                         # Agent entry points and model provider wrappers
  api/                           # FastAPI server (observability API)
  physics/                       # (optional) physics/digital-twin hooks
  utils/                         # Data/model interfaces
  main.py                        # (batch) generate a day of traces (96 runs)
  extract_run.py                 # Inspect a specific run from LangSmith
  export_traces.py               # Export traces to JSON for submission
  pyproject.toml                 # Python dependencies (uv)

New/Uclhack-X-Thermotrace/       # Next.js frontend (pnpm)
```


## Prerequisites

- Python 3.12+ with [uv](https://docs.astral.sh/uv/) (preferred) installed
- Node 18+ and pnpm 8+ (Corepack or pnpm install)
- LangSmith account and API key (project can be EU/US region)


## Quick start

### 1) Backend (FastAPI)

1. Create and activate env with uv:
   ```bash
   cd "explainable-industrial-cooling-llm-agent"
   uv venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   uv pip install -r <(uv pip compile pyproject.toml -q)
   ```

2. Configure environment (.env in this directory):
   ```bash
   # LangSmith
   LANGSMITH_API_KEY=...
   LANGSMITH_TRACING=true
   LANGSMITH_PROJECT=cooling-control-agent
   # Set correct region endpoint for your key (EU/US)
   LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com

   # Holistic AI Bedrock Proxy (if used)
   HOLISTIC_TEAM_ID=...
   HOLISTIC_API_TOKEN=...
   ```

3. Start API:
   ```bash
   uvicorn api.server:app --reload --port 8000
   ```

4. Health check:
   ```bash
   curl http://localhost:8000/api/health
   ```


### 2) Frontend (Next.js)

The latest UI lives under `New/Uclhack-X-Thermotrace`.

```bash
cd "New/Uclhack-X-Thermotrace"
pnpm install
pnpm dev
```

Environment for frontend (create `.env.local` in `New/Uclhack-X-Thermotrace`):
```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

The app will start at `http://localhost:3000` (or the next free port, e.g. 3001).


## Generating traces (96 per day)

Run a full‑day simulation to populate LangSmith:
```bash
cd "explainable-industrial-cooling-llm-agent"
source .venv/bin/activate
python main.py
```

Troubleshooting:
- If you see 403s from LangSmith, verify `LANGSMITH_API_KEY` and `LANGSMITH_ENDPOINT` region.
- If tool errors show out‑of‑range timestamps, use the valid data window printed in error messages from `utils/environment_interface.py`.


## Observability API (FastAPI)

Base URL: `http://localhost:8000`

- `GET /api/health` – API health
- `GET /api/traces` – list recent traces (`?limit=20`)
- `GET /api/traces/day/{date}` – get all traces for a day (expected 96). Special values: `latest`, `today`, `recent`
- `GET /api/traces/{trace_id}` – detailed trace (tree of steps + flattened timeline)
- `GET /api/traces/{trace_id}/explain` – operator‑friendly explanation (decision flow, tool/LLM calls, final output)
- `GET /api/traces/dates` – dates that have traces (with counts)
- `GET /api/stats` – project stats (success rate, avg latency, cost, tokens)

The frontend consumes these endpoints to render:
- 24h timeline (96 slots): green=success, red=error, gray=empty slot
- Hover tooltip with trace ID, status, latency, cost, input preview
- Agent flowchart (tree from the run’s steps) with per‑node inputs/outputs/metadata
- Chain of Thought (decision flow) with matched tool/LLM details (cost, tokens, duration)
- Final Insight (LLM final_output or summary)


## Demo poster

<div align="center">

<img src="./poster.jpeg" alt="Project Poster" width="820" />

</div>


## Data & robustness

- `utils/environment_interface.py` enforces timestamp validation and reports the valid data range and nearest sample
- Tool wrappers surface clear ValueError messages to the agent and traces
- Failures are visible in the timeline and drill‑downs (Track A: robustness • Track B: transparency)


## Scripts

- `export_traces.py` – export LangSmith runs to JSON for submission
  ```bash
  python export_traces.py --project cooling-control-agent --limit 200 --out traces.json
  ```
- `extract_run.py` – dump a single run and its children for deep inspection
  ```bash
  python extract_run.py --run-id <RUN_ID>
  ```


## What to demo (judging‑ready)

1) Timeline (24h • 96 slots). Click a red slot → detail.
2) Flowchart. Highlight LLM/tool steps; show inputs/outputs, cost/tokens/duration badges.
3) Chain of Thought. Decision flow with matched tool/LLM entries; Final Insight.
4) Performance panel (optional extension): average/p95 latency, total tokens/cost, success rate.
5) Export traces JSON → reproducibility.


## Tech stack

- Agent & tracing: LangChain/LangGraph, LangSmith
- Backend: FastAPI, Pydantic, Uvicorn
- Frontend: Next.js 16 (App Router + Turbopack), TypeScript, pnpm
- Package mgmt: uv (Python), pnpm (Node)


## Deployment notes

- For remote demos, tunnel the API: `ngrok http 8000` and set `NEXT_PUBLIC_API_BASE_URL` to the ngrok URL.
- Ensure CORS is enabled in FastAPI (it is in `api/server.py`).


## Submission checklist (DevPost)

- [x] Repository link (this repo)
- [x] Poster PDF/JPEG (included as `poster.jpeg`)
- [x] Short demo flow in README
- [x] Reproducible steps (uv + pnpm)
- [x] Evidence of observability (LangSmith integration; `api/server.py` endpoints)
- [x] Explanation UI: chain‑of‑thought + final insight
- [x] Performance/robustness notes and failure surfacing


## Troubleshooting

- LangSmith 403: verify `LANGSMITH_API_KEY` and region `LANGSMITH_ENDPOINT` (EU vs US). Use `test_langsmith_key.py` if present.
- No traces for day: call `GET /api/traces/dates` to discover actual dates with data; use `/api/traces/day/latest` in the UI.
- Timestamp errors: `utils/environment_interface.py` prints valid data ranges and nearest sample.
- CORS/UI cannot reach API: ensure API runs on `:8000` and `NEXT_PUBLIC_API_BASE_URL` matches.


## FAQ

- Q: Do you store chain‑of‑thought?  
  A: We display an operator‑oriented explanation derived from the trace timeline (`/api/traces/{id}/explain`) with step references; sensitive internal prompts are not persisted verbatim.

- Q: Can I switch model providers?  
  A: Yes—see `agent/holistic_ai_bedrock.py` and `agent/agent.py`. The system supports Bedrock proxy or LangChain‑compatible providers.


## License

This repository is provided for hackathon purposes. See upstream licenses of included tools and datasets where applicable.


