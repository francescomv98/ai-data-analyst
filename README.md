# AI Data Analyst Agent

An AI-powered data analysis assistant built with Python, Gradio, Pandas and OpenAI.

Upload a CSV with any columns, ask a question in plain language (English, Italian or another language) and get back an answer, a table and a chart.

<p align="center">
  <img src="docs/images/screenshot1.png" alt="Home screen: upload area, question box and example questions" width="49%">
  <img src="docs/images/screenshot2.png" alt="Result of 'Which region performs best?' with table and bar chart" width="49%">
</p>

With the sample file `data/sales.csv` you can ask things like:
- Show the top 5 products by revenue.
- What is the average revenue?
- Plot monthly revenue in the North region.
- Share of revenue by region as a pie chart.
- Quanti prodotti diversi ci sono?

The goal of the project is to show a simple AI agent workflow: the LLM understands what the user wants, Pandas does the analysis, Matplotlib draws the chart and Gradio puts everything in a web page.

---

## Features

- CSV upload from the browser, with any columns: the type of each column (number, date or text) is detected automatically
- CSV files separated by `,`, `;` or tab, including the ones saved by Excel with Italian settings
- Questions in natural language, turned into an analysis by an OpenAI model
- Totals, averages, medians, minimums, maximums, counts and distinct counts, on the whole table or split by a column
- Trends over time by day, week, month, quarter or year
- Filters (e.g. only one region, only one period), rankings (top or bottom N)
- Bar, line and pie charts generated with Matplotlib
- Clear messages when a question cannot be answered with the data
- The UI opens in the browser as soon as the app starts
- Logging to console and to `logs/app.log`
- Configuration through a `.env` file (Pydantic Settings), with a ready-made `.env.example`
- Unit tests with pytest

---

## How it works

```
CSV upload ──> Data Loader (column types)
                     │
User question ──> OpenAI client ──> analysis request (JSON)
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

1. The user uploads a CSV file. Each column becomes a number, date or text column, and the interface lists the columns with their type.
2. The user asks a question.
3. The OpenAI client sends the question and a description of the columns to the model, which answers with an analysis request: what to compute, on which column, split by which column, with which filters and which chart. For example, "Plot monthly revenue in the North region" becomes:

   ```json
   {"operation": "sum", "value_column": "Revenue", "group_by": "Date", "time_grain": "month",
    "filters": [{"column": "Region", "operator": "equals", "value": "North"}], "chart": "line"}
   ```

4. The DataFrame Manager checks that the request fits the data (e.g. a sum needs a number column) and runs it with Pandas.
5. If the result is a table, the chart is generated.
6. The answer, the table and the chart are shown in the interface.

The model is only used to understand the question: all the numbers are computed locally with Pandas, so the results don't depend on the LLM. The answer of the model must follow a strict JSON schema that only allows the columns of the file, so it cannot invent a column. Questions that cannot be answered with these operations (forecasts, explanations, correlations) get a message that explains why.

**Data sent to OpenAI:** the question, the column names and types, up to 10 of the most common values of each text column and the range (minimum and maximum) of number and date columns. The rows of the file are never sent.

A single OpenAI client is shared by all the questions, so the connection to the API is reused. If the request to OpenAI fails, the interface shows the reason instead of a generic error.

---

## Main components

| Component | File | What it does |
|---|---|---|
| Agent | `src/agent.py` | Gets the analysis request from the LLM, runs it and builds the answer |
| Analysis request | `src/analysis_request.py` | The structure of an analysis: operation, columns, filters, sorting, chart |
| Data Loader | `src/data_loader.py` | Loads the CSV and detects the type of each column |
| OpenAI Client | `src/llm/openai_client.py` | Turns the question into an analysis request |
| DataFrame Manager | `src/dataframe_manager.py` | Checks and runs the analysis with Pandas |
| Chart Generator | `src/chart_generator.py` | Bar, line and pie charts with Matplotlib |
| UI | `src/ui.py` | Gradio interface |

---

## CSV format

Any columns are accepted. The first row must contain the column names, which must be different from each other.

The type of each column is detected from its values:

| Type | When | Example |
|---|---|---|
| number | all the values are numbers | `1500`, `1500.5`, `1,500.50`, `€ 1.500,00`, `12%` |
| date | all the values are dates | `2025-01-03`, `2025-01-03 10:30` |
| text | otherwise | `Laptop`, `North`, `+39 333 1234567` |

Excel saves numbers as they are displayed, so currency symbols (`€`, `$`, `£`), percent signs and thousands separators are removed: `€ 1.500,00` becomes 1500 and `12%` becomes 12. Dates with a UTC offset (`2025-07-03T10:00:00+02:00`) keep the time as written, without the offset.

Empty cells are missing values: they are skipped in the calculations, and in text columns they are grouped as `(missing)`. A column with even one value that is not a number (e.g. `abc`) is a text column, so it cannot be summed or averaged.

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

The `data/` folder has a sample (`sales.csv`) and two files that show how problems are handled: `sales_dirty.csv` (a `Revenue` column with a text value, so it cannot be summed) and `sales_empty.csv` (no rows).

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

The tests cover CSV loading and column types, the analysis operations and filters, chart generation, the configuration, the OpenAI client, the agent and the interface handlers. The OpenAI API is always mocked, so the tests need no API key, no network and no `.env` file.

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
│   ├── analysis_request.py      # structure of an analysis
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
