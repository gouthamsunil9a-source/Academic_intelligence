# StudentIQ — AI Student Performance Assistant

**Smarter Insights. Better Student Performance.**

StudentIQ is a Flask dashboard for exploring student records and asking questions about academic performance. It combines Pandas-based calculations with LangChain retrieval and locally hosted Ollama models.

## Features

- Dashboard with student totals, class counts, averages, and charts.
- AI chat for student lookups and questions grounded in CSV records.
- Searchable, filterable, sortable student directory with pagination.
- Class A and Class B analytics, including score distributions and rankings.
- Performance reports with CSV download.
- Responsive interface, dark mode, and local Ollama/model status indicators.
- Deterministic calculations continue to work when Ollama is offline.

## Project structure

```text
.
├── README.md
├── multi.py                    # Existing terminal chatbot
├── class_a.csv                 # Original input data
├── class_b.csv                 # Original input data
└── studentiq/
    ├── app.py                  # Flask application and API
    ├── chatbot.py              # Adapter between Flask and chatbot logic
    ├── chatbot_logic.py        # Packaged chatbot logic
    ├── requirements.txt
    ├── student_marks/
    │   ├── class_a.csv
    │   └── class_b.csv
    ├── templates/
    ├── static/
    └── test_app.py
```

The web app reads its data from `studentiq/student_marks/`. The existing terminal application remains available from the repository root with `python3 multi.py`.

## Requirements

- Python 3.10+
- Ollama for semantic chat (the dashboard and deterministic answers do not require it)
- Browser internet access for the CDN-hosted Chart.js, Lucide icons, and Google Fonts

## Installation and startup

From the repository root:

```bash
cd studentiq
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
ollama pull nomic-embed-text
ollama pull llama3.2
```

If Ollama is not already running, start it in a separate terminal:

```bash
ollama serve
```

Run StudentIQ from the `studentiq/` directory:

```bash
python3 app.py
```

Open <http://127.0.0.1:5000>. The app binds to localhost by default.

## Tests

With the virtual environment active and the current directory set to `studentiq/`:

```bash
python3 -m unittest -v
```

The tests use the included CSV data and do not require Ollama.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/dashboard` | Dashboard statistics and chart data |
| `GET` | `/api/students` | Student records; optionally filter with `?class=Class%20A` or `?class=Class%20B` |
| `GET` | `/api/analytics` | Class summaries, score distributions, and ranked students |
| `POST` | `/api/chat` | Answer a question using deterministic calculations or retrieved CSV context |
| `GET` | `/api/health` | Ollama, model, CSV, vector store, and chat readiness |
| `POST` | `/api/clear-chat` | Clear the browser conversation |
| `GET` | `/api/reports.csv` | Download the student records as a CSV report |

Example:

```bash
curl -X POST http://127.0.0.1:5000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Who scored the highest marks?"}'
```

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API URL |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model |
| `OLLAMA_CHAT_MODEL` | `llama3.2` | Chat model |
| `CHATBOT_TOP_K` | `5` | Number of records retrieved for semantic questions |
| `PASS_MARK` | unset | Optional pass-mark threshold; failed status is not inferred unless configured |
| `FLASK_HOST` | `127.0.0.1` | Flask bind address |
| `FLASK_PORT` | `5000` | Flask port |

## Data and privacy

The dashboard and assistant use the CSV files as their source of truth. They do not generate missing student records or infer a pass/fail threshold. **Before publishing this repository publicly, confirm that you have permission to share the student data. The supplied CSVs contain personal information, including phone numbers; remove or anonymize it if you are not authorized to publish it.**

## License

No license is currently specified. Add a license file if you intend to grant others permission to reuse or distribute this project.
