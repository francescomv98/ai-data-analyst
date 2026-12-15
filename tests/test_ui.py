from pathlib import Path
from unittest.mock import Mock, patch
from src.analysis_request import AnalysisRequest
from src.ui import analyze_request, upload_csv

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

def test_upload_shows_the_columns():
    dataframe, message = upload_csv(str(DATA_DIR / "sales.csv"))

    assert dataframe is not None
    assert message == (
        "File loaded: 14 rows. Columns: `Date` (date), `Product` (text), "
        "`Region` (text), `Revenue` (number)"
    )

def test_upload_shows_loading_errors():
    dataframe, message = upload_csv(str(DATA_DIR / "sales_empty.csv"))

    assert dataframe is None
    assert message == "Could not load the file: The uploaded CSV is empty."

def test_analyze_request_without_file():
    message, table, chart = analyze_request(None, "Total revenue")

    assert message == "Please upload a CSV file first."
    assert table is None and chart is None

def test_analyze_request_without_question(sample_dataframe):
    message, _, _ = analyze_request(sample_dataframe, "   ")

    assert message == "Please enter a question."

def test_analyze_request_shows_llm_failure(sample_dataframe):
    llm = Mock()
    llm.plan_analysis.side_effect = RuntimeError("Failed to understand the question.")

    with patch("src.ui.get_llm_client", return_value=llm):
        message, table, chart = analyze_request(sample_dataframe, "Total revenue")

    assert message == "Failed to understand the question."
    assert table is None and chart is None

def test_analyze_request_shows_analysis_errors(sample_dataframe):
    llm = Mock()
    llm.plan_analysis.return_value = AnalysisRequest(supported=True, operation="sum", value_column="Product")

    with patch("src.ui.get_llm_client", return_value=llm):
        message, _, _ = analyze_request(sample_dataframe, "Sum of products")

    assert "'Product' does not contain only numbers" in message

def test_analyze_request_returns_table_and_chart(sample_dataframe):
    llm = Mock()
    llm.plan_analysis.return_value = AnalysisRequest(
        supported=True,
        operation="sum",
        value_column="Revenue",
        group_by="Product",
        sort="descending",
        limit=5,
        chart="bar"
    )

    with patch("src.ui.get_llm_client", return_value=llm):
        message, table, chart = analyze_request(sample_dataframe, "Top 5 products")

    assert message == "Top 5: Total Revenue by Product."
    assert table.iloc[0]["Product"] == "Laptop"
    assert chart is not None
