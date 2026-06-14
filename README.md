# PathwayAI Backend

An AI-powered career coaching platform for aspiring cloud engineers. Built with FastAPI, LangGraph multi-agent orchestration, and any OpenAI-compatible LLM.

---

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI 0.115 + Uvicorn |
| Agents | LangGraph 1.x + LangChain 0.3 |
| Orchestrator | langgraph-supervisor 0.0.31 |
| LLM | Any OpenAI-compatible endpoint |
| Storage | SQLModel + SQLite |
| Package manager | uv |

---

## Project Structure

```
pathway-backend/
├── app/
│   ├── main.py              # FastAPI app, middleware, router mounts
│   ├── config.py            # Settings loaded from .env
│   ├── models.py            # All Pydantic request/response models
│   ├── store.py             # SQLite read/write via SQLModel
│   ├── data.py              # Wong seed profile (skills, milestones, jobs)
│   ├── llm.py               # Cached LLM factory
│   ├── agents/
│   │   ├── tools.py         # Shared @tool functions
│   │   ├── coach.py         # Career advice ReAct agent
│   │   ├── roadmap.py       # Milestone planner agent
│   │   ├── resume.py        # Resume scorer agent
│   │   ├── jobs.py          # Job match + cover letter agent
│   │   └── orchestrator.py  # Supervisor that routes to specialists
│   └── routers/
│       ├── coach.py         # POST /api/coach/chat
│       ├── roadmap.py       # POST /api/roadmap/generate|regenerate
│       ├── resume.py        # POST /api/resume/analyze
│       ├── jobs.py          # POST /api/jobs/match|cover-letter
│       ├── analytics.py     # GET  /api/analytics
│       └── interview.py     # POST /api/interview/score
├── scripts/
│   └── test_agents.py       # Direct agent invocation tests
├── .env.example
├── pyproject.toml
└── uv.lock
```

---

## Installation

### Option A — Local (uv)

**Prerequisites:** Python 3.10+, [uv](https://docs.astral.sh/uv/getting-started/installation/)

```bash
# Install uv (Windows)
winget install astral-sh.uv

# Install uv (macOS/Linux)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```bash
# 1. Clone the repo
git clone https://github.com/oggyng/Pathway.git
cd Pathway

# 2. Install dependencies
uv sync

# 3. Set up environment variables
copy .env.example .env      # Windows
cp .env.example .env        # macOS/Linux
```

Open `.env` and fill in your LLM credentials:

```env
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-your-key-here
LLM_MODEL=gpt-4o-mini
```

> Works with any OpenAI-compatible endpoint — OpenAI, Chutes AI, Ollama, etc.

---

### Option B — Docker

**Prerequisites:** [Docker Desktop](https://www.docker.com/products/docker-desktop/)

```bash
# 1. Clone the repo
git clone https://github.com/oggyng/Pathway.git
cd Pathway

# 2. Create your .env file
copy .env.example .env      # Windows
cp .env.example .env        # macOS/Linux
```

Fill in `.env` with your LLM credentials (same as above), then:

```bash
# Build and start
docker compose up --build

# Run in background
docker compose up --build -d

# Stop
docker compose down
```

The database is stored in a Docker volume (`db-data`) and persists across restarts. To wipe it and re-seed:

```bash
docker compose down -v
docker compose up --build
```

---

## Running the Server (local)

```bash
uv run uvicorn app.main:app --reload
```

Server starts at **http://localhost:8000**

- Interactive API docs (Swagger UI): **http://localhost:8000/docs**
- OpenAPI JSON schema: **http://localhost:8000/openapi.json**

---

## API Reference

### General

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/api/profile` | Full user profile (skills, milestones, jobs) |

---

### Coach — multi-agent chat

```
POST /api/coach/chat
```

```json
{
  "message": "Should I skip Docker and go straight to Kubernetes?",
  "history": []
}
```

The supervisor automatically routes your message to the right specialist (roadmap, resume, or jobs agent) and returns a reply with optional structured cards.

---

### Roadmap

Generate an optimised career milestone plan:

```
POST /api/roadmap/generate
```
```json
{ "constraint": "I only have 6 hours per week" }
```

Regenerate with updated preferences:

```
POST /api/roadmap/regenerate
```
```json
{
  "target_role": "Cloud Engineer",
  "seniority": "Fresh Graduate (0–1 years)",
  "hours_per_week": "8h",
  "learning_style": "Mixed"
}
```

---

### Resume

```
POST /api/resume/analyze
```
```json
{ "resume_text": "Jane Doe\nCloud Engineer\n..." }
```

Returns a score (0–100), section-by-section breakdown, ATS/content/alignment sub-scores, and the top 3 quick fixes.

---

### Jobs

Compute skill alignment for a job:

```
POST /api/jobs/match
```
```json
{ "job_id": 2 }
```

Generate a cover letter draft:

```
POST /api/jobs/cover-letter
```
```json
{ "job_id": 2 }
```

Available job IDs:

| ID | Company | Role |
|---|---|---|
| 1 | Axiata | Cloud Infrastructure Intern |
| 2 | Grab | Platform Engineering Intern |
| 3 | Maybank | Cloud Operations Analyst |
| 4 | Cloudaron | Junior Cloud Engineer |

---

### Analytics

```
GET /api/analytics
```

Returns 12-week readiness score history, radar chart vs. industry benchmarks across 8 skill categories, salary projection, and a summary. No LLM required.

---

### Interview

Score a STAR-format behavioral answer:

```
POST /api/interview/score
```
```json
{
  "question": "Tell me about a challenge you overcame.",
  "answer": "In my internship I faced a situation where...",
  "category": "Behavioral"
}
```

Scores 1–10 with specific did-well, improve, and overall feedback. Falls back to a keyword heuristic if the LLM is unavailable — the endpoint never returns a 500.

---

## Testing Agents Directly

```bash
# Test all agents
uv run python scripts/test_agents.py all

# Test individual agents
uv run python scripts/test_agents.py coach
uv run python scripts/test_agents.py roadmap
uv run python scripts/test_agents.py resume
uv run python scripts/test_agents.py jobs
```

---

## Endpoints That Work Without an LLM Key

| Endpoint | Reason |
|---|---|
| `GET /api/analytics` | Pure computation from stored profile |
| `POST /api/jobs/match` | Pure skill comparison, no generation |
| `POST /api/interview/score` | Keyword heuristic fallback |

---

## Seed Data

On first run, the database is seeded with a demo persona:

| Field | Value |
|---|---|
| Name | Wong |
| Age | 20 |
| Current role | CS Student |
| Target role | Cloud Engineer |
| Readiness | 67 / 100 |
| Skills | 11 (Python, AWS, Docker, Kubernetes, Terraform, CI/CD, …) |
| Milestones | 8 (2 completed) |
| Jobs | 4 (Axiata 71%, Grab 84%, Maybank 63%, Cloudaron 77%) |

To reset, delete `pathway.db` and restart the server.

---

## Frontend

CORS is pre-configured for **http://localhost:5173** (Vite default). Start your React frontend there and all API calls will work without any proxy configuration.
