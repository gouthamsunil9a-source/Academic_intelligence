# StudentIQ – AI Student Performance Assistant

**Smarter Insights. Better Student Performance.**

StudentIQ is a Flask dashboard and chat interface backed by the existing Pandas/LangChain/Ollama chatbot logic, packaged in `chatbot_logic.py`. It reads the two class CSV files in `student_marks/`. Counts, averages, rankings, and other numerical summaries are calculated from those records; other questions use the existing `InMemoryVectorStore` retrieval and Ollama chat model.

## Project layout

```text
studentiq/
├── app.py
├── chatbot.py
├── chatbot_logic.py
├── requirements.txt
├── student_marks/
├── templates/
├── static/
└── test_app.py
```

## Requirements

- Python 3.10 or later
- Ollama installed locally for semantic chat
- `nomic-embed-text` and `llama3.2` pulled into Ollama
- Browser access to the CDN-hosted Chart.js, Lucide icons, and Google Fonts used by the interface

If Ollama is offline, dashboards and deterministic Pandas-based chat answers continue to work. Semantic questions display a clear unavailable message rather than fabricating an answer.

## Setup

From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
ollama pull nomic-embed-text
ollama pull llama3.2
```

Start Ollama in a separate terminal if it is not already running:

```bash
ollama serve
```

Then start StudentIQ:

```bash
cd /path/to/studentiq
python3 app.py
```

Open <http://127.0.0.1:5000>. The server binds to localhost by default. For local development only, `FLASK_DEBUG=1` enables Flask debug mode.

## Tests

Run the API and data integration tests from this directory:

```bash
python3 -m unittest -v
```

The test suite uses the real CSV files and verifies API responses, class filtering, statistics, no-Ollama behavior, and page rendering. Ollama is not required for the tests.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/dashboard` | Student totals, class counts, averages, high/low marks, and chart data |
| GET | `/api/students` | Student records; optional `?class=Class%20A` or `?class=Class%20B` filter |
| GET | `/api/analytics` | Class summaries, score distributions, and ranked students |
| POST | `/api/chat` | Answer a question from deterministic calculations or retrieved CSV context |
| GET | `/api/health` | Ollama, models, CSV, vector store, and chat readiness |
| POST | `/api/clear-chat` | Clear the browser conversation (chat answers are stateless on the server) |
| GET | `/api/reports.csv` | Download a report containing the available CSV fields |

Example chat request:

```bash
curl -X POST http://127.0.0.1:5000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Who scored the highest marks?"}'
```

## Configuration

Optional environment variables:

- `OLLAMA_BASE_URL` – Ollama HTTP endpoint (default `http://localhost:11434`)
- `OLLAMA_EMBED_MODEL` – embedding model name (default `nomic-embed-text`)
- `OLLAMA_CHAT_MODEL` – chat model name (default `llama3.2`)
- `CHATBOT_TOP_K` – number of retrieved records for semantic questions (default `5`)
- `PASS_MARK` – explicitly configure a pass mark if the dataset defines one
- `FLASK_HOST` / `FLASK_PORT` – bind address and port (defaults `127.0.0.1:5000`)

Keep the CSV headers and records in `student_marks/` up to date. StudentIQ reads the available CSV fields and does not synthesize missing columns.
