from unittest.mock import Mock, patch
from src.ui import analyze_request

def test_analyze_request_without_file():
    message, table, chart = analyze_request(None, "Show the top 5 products")

    assert message == "Please upload a CSV file first."
    assert table is None and chart is None

def test_analyze_request_without_question(sample_dataframe):
    message, _, _ = analyze_request(sample_dataframe, "   ")

    assert message == "Please enter a question."

def test_analyze_request_shows_llm_failure(sample_dataframe):
    llm = Mock()
    llm.detect_action.side_effect = RuntimeError("Failed to classify the user request.")

    with patch("src.ui.get_llm_client", return_value=llm):
        message, table, chart = analyze_request(sample_dataframe, "Show the top 5 products")

    assert message == "Failed to classify the user request."
    assert table is None and chart is None

def test_analyze_request_returns_table_and_chart(sample_dataframe):
    llm = Mock()
    llm.detect_action.return_value = "top_products"

    with patch("src.ui.get_llm_client", return_value=llm):
        message, table, chart = analyze_request(sample_dataframe, "Show the top 5 products")

    assert message == "Top products by revenue."
    assert table.iloc[0]["Product"] == "Laptop"
    assert chart is not None
