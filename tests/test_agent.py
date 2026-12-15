from unittest.mock import Mock
from matplotlib.figure import Figure
from src.agent import Agent
from src.analysis_request import AnalysisRequest

def run(dataframe, **fields):
    llm = Mock()
    llm.plan_analysis.return_value = AnalysisRequest(**fields)

    return Agent(dataframe, llm=llm).process_request("question"), llm

def test_single_value_answer(sample_dataframe):
    result, _ = run(sample_dataframe, supported=True, operation="sum", value_column="Revenue")

    assert result["message"] == "Total Revenue: 4,550"
    assert result["table"] is None and result["chart"] is None

def test_grouped_answer_with_chart(sample_dataframe):
    result, _ = run(
        sample_dataframe,
        supported=True,
        operation="sum",
        value_column="Revenue",
        group_by="Region",
        chart="pie"
    )

    assert result["message"] == "Total Revenue by Region."
    assert result["table"]["Region"].tolist()[0] == "North"
    assert isinstance(result["chart"], Figure)

def test_grouped_answer_without_chart(sample_dataframe):
    result, _ = run(sample_dataframe, supported=True, operation="count", group_by="Region")

    assert result["chart"] is None

def test_unsupported_question(sample_dataframe):
    result, _ = run(sample_dataframe, supported=False, reason="Forecasts are not possible.")

    assert result["message"].endswith("Forecasts are not possible.")
    assert result["table"] is None

def test_the_llm_receives_the_columns(sample_dataframe):
    _, llm = run(sample_dataframe, supported=True, operation="count")

    question, columns = llm.plan_analysis.call_args.args

    assert question == "question"
    assert [column["name"] for column in columns] == ["Date", "Product", "Region", "Revenue"]
