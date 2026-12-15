import json
from unittest.mock import Mock, patch
import httpx
import pytest
from openai import AuthenticationError
from src.llm.openai_client import OpenAIClient, build_schema

COLUMNS = [
    {"name": "Region", "type": "text", "examples": ["North", "South"]},
    {"name": "Revenue", "type": "number", "range": [200, 1700]}
]

def plan(answer: str | None = None, error: Exception | None = None):
    client = OpenAIClient()

    mock_response = Mock()
    mock_response.output_text = answer

    with patch.object(client.client.responses, "create", return_value=mock_response, side_effect=error) as create:
        return client.plan_analysis("Total revenue by region", COLUMNS), create

def test_plan_analysis_returns_the_request():
    answer = json.dumps({
        "supported": True,
        "reason": None,
        "operation": "sum",
        "value_column": "Revenue",
        "group_by": "Region",
        "time_grain": None,
        "filters": [],
        "sort": None,
        "limit": None,
        "chart": "bar"
    })

    request, _ = plan(answer)

    assert request.operation == "sum"
    assert request.group_by == "Region"
    assert request.chart == "bar"

def test_plan_analysis_sends_the_columns_and_the_schema():
    answer = json.dumps({"supported": False, "reason": "No forecasts."})

    _, create = plan(answer)

    arguments = create.call_args.kwargs

    assert '"name": "Region"' in arguments["instructions"]
    assert arguments["text"]["format"]["strict"] is True
    assert arguments["text"]["format"]["schema"] == build_schema(["Region", "Revenue"])

def test_schema_only_allows_existing_columns():
    schema = build_schema(["Region", "Revenue"])

    group_by = schema["properties"]["group_by"]["anyOf"][0]

    assert group_by["enum"] == ["Region", "Revenue"]
    assert schema["required"] == list(schema["properties"])

def test_plan_analysis_rejects_an_invalid_answer():
    with pytest.raises(RuntimeError, match="Failed to understand"):
        plan("not json")

def test_plan_analysis_handles_openai_failure():
    with pytest.raises(RuntimeError, match="Failed to understand"):
        plan(error=Exception("API error"))

def test_plan_analysis_reports_invalid_api_key():
    response = httpx.Response(401, request=httpx.Request("POST", "https://api.openai.com/v1/responses"))
    error = AuthenticationError("Incorrect API key provided", response=response, body=None)

    with pytest.raises(RuntimeError, match="API key is not valid"):
        plan(error=error)
