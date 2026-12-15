# AI Data Analyst Agent

An AI-powered data analysis assistant built with Python, Gradio, Pandas and OpenAI.

Upload a CSV with your sales data, ask a question in plain English and get back an answer, a table and a chart.

<p align="center">
  <img src="docs/images/screenshot1.png" alt="Home screen: upload area, question box and example questions" width="49%">
  <img src="docs/images/screenshot2.png" alt="Result of 'Which region performs best?' with table and bar chart" width="49%">
</p>

You can ask things like:
- What are the top 5 products?
- Show average revenue.
- Which region performs best?
- Plot monthly revenue.

The goal of the project is to show a simple AI agent workflow: the LLM understands what the user wants, Pandas does the analysis, Matplotlib draws the chart and Gradio puts everything in a web page.

---

## Features

- CSV upload from the browser, with validation and clear error messages (missing columns, invalid revenue or dates, empty products or regions, files that are not CSV)
- CSV files separated by `,`, `;` or tab, including the ones saved by Excel with Italian settings
- Questions in natural language, classified by an OpenAI model
- Average revenue, top products, best region and monthly revenue analysis
- Charts generated automatically with Matplotlib
- The UI opens in the browser as soon as the app starts
- Logging to console and to `logs/app.log`
- Configuration through a `.env` file (Pydantic Settings), with a ready-made `.env.example`
- Unit tests with pytest

---

## How it works

```
CSV upload ──> Data Loader (validation)
                     │
User question ──> OpenAI client ──> action (e.g. best_region)
                     │
                     v
              DataFrame Manager (Pandas)
                     │
                     v
              Chart Generator (Matplotlib)
                     │
                     v
          Answer + table + chart in Gradio
```

1. The user uploads a CSV file. It is checked for required columns, valid revenue values, valid dates and non-empty products and regions. Spaces around the column names are ignored, and revenue and dates are converted once, when the file is loaded.
2. The user asks a question.
3. The OpenAI client maps the question to one of the supported actions.
4. The agent runs the matching Pandas analysis.
5. If it makes sense, a chart is generated.
6. The answer, the table and the chart are shown in the interface.

The model is only used to understand the question: all the numbers are computed locally with Pandas, so the results don't depend on the LLM. A single OpenAI client is shared by all the questions, so the connection to the API is reused. If the request to OpenAI fails, the interface shows the reason instead of a generic error.

---

## Main components

| Component | File | What it does |
|---|---|---|
| Agent | `src/agent.py` | Gets the action from the LLM and runs the right analysis |
| Data Loader | `src/data_loader.py` | Loads the CSV, validates columns, revenue and dates and converts them |
| OpenAI Client | `src/llm/openai_client.py` | Classifies the question into a supported action |
| DataFrame Manager | `src/dataframe_manager.py` | Pandas analysis logic |
| Chart Generator | `src/chart_generator.py` | Line and bar charts with Matplotlib |
| UI | `src/ui.py` | Gradio interface |

Supported actions:

```
average_revenue
top_products
best_region
monthly_revenue
unknown
```

---

## CSV format

The file must contain these columns:

| Column | Type | Example |
|---|---|---|
| `Date` | date | `2025-01-03` |
| `Product` | text, not empty | `Laptop` |
| `Region` | text, not empty | `North` |
| `Revenue` | number | `1500` |

Example:

```csv
Date,Product,Region,Revenue
2025-01-03,Laptop,North,1500
2025-01-08,Monitor,East,800
2025-01-15,Mouse,South,200
```

The separator is detected automatically: `,`, `;` and tab are supported. Files can be saved in UTF-8 or in the Windows encoding Excel uses for plain CSV files (cp1252).

Files separated by `;`, like the ones Excel saves with Italian settings, are read with the Italian conventions:
- numbers with a decimal comma and an optional `.` for the thousands: `1500,50`, `1.500` (one thousand five hundred), `1.500,50`
- dates as day/month/year: `03/01/2025` is 3 January 2025

ISO dates (`2025-01-03`) work with every separator.

The `data/` folder has a valid sample (`sales.csv`) and some broken files used to test the validation (`sales_dirty.csv`, `sales_empty.csv`, `sales_missing_columns.csv`, `sales_invalid.csv`).

---

## Installation

Requirements:
- Python 3.11+
- An OpenAI API key

Clone the repository:

```bash
git clone https://github.com/francescomv98/ai-data-analyst.git
cd ai-data-analyst
```

Create and activate a virtual environment:

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

If PowerShell refuses to run the activation script ("running scripts is disabled on this system"), allow local scripts for your user once and then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

---

## Configuration

The configuration is read from a `.env` file in the project root. Create it by copying the template `.env.example`:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# Windows (cmd)
copy .env.example .env

# Linux / macOS
cp .env.example .env
```

Then open `.env` and set your OpenAI API key. Only the API key is required: the other values are optional and the ones in the template are the defaults.

```env
# Required
OPENAI_API_KEY=your_openai_api_key

# Optional (the values below are the defaults)
APP_NAME=AI Data Analyst
APP_VERSION=1.0.0
CHAT_MODEL=gpt-4.1-mini
LOG_DIRECTORY=logs
```

The `.env` file is listed in `.gitignore`, so your key is never committed. Commit only `.env.example`.

Relative paths (like `LOG_DIRECTORY`) are relative to the project root.

If the `.env` file is missing or the key is still `your_openai_api_key`, the app does not start and prints what to do. If the key is set but not valid, the interface answers "The OpenAI API key is not valid".

---

## Running the application

```bash
python main.py
```

The interface opens automatically in your default browser. If it doesn't, go to:

```
http://localhost:7860
```

---

## Testing

```bash
pytest
```

The tests cover CSV loading and validation, the analysis operations, chart generation, the configuration, the OpenAI client and the interface handlers. The OpenAI API is always mocked, so the tests need no API key, no network and no `.env` file.

---

## Project structure

```
ai-data-analyst/
├── src/
│   ├── config/
│   │   └── settings.py          # configuration from .env
│   ├── llm/
│   │   └── openai_client.py     # OpenAI wrapper
│   ├── utils/
│   │   └── logger.py            # logging setup
│   ├── agent.py                 # orchestration
│   ├── data_loader.py           # CSV loading and validation
│   ├── dataframe_manager.py     # analysis logic
│   ├── chart_generator.py       # charts
│   └── ui.py                    # Gradio interface
├── tests/                       # pytest tests
├── data/                        # sample CSV files
├── docs/images/                 # screenshots
├── logs/                        # app.log (created at startup)
├── .env.example                 # template for .env
├── .env                         # your configuration (not committed)
├── requirements.txt
├── main.py
└── README.md
```

---

## Tech stack

- **Python**, **Pandas** for data processing
- **OpenAI API** for understanding the questions
- **Gradio** for the web interface
- **Matplotlib** for the charts
- **Pydantic Settings** and **python-dotenv** for configuration
- **pytest** for testing
