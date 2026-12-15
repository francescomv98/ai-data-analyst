import pandas as pd
from matplotlib.figure import Figure
from src.chart_generator import ChartGenerator
from src.dataframe_manager import DataFrameManager
from src.llm.openai_client import OpenAIClient
from src.utils.logger import logger

def _result(message: str, table: pd.DataFrame | None = None, chart: Figure | None = None) -> dict:
    return {"message": message, "table": table, "chart": chart}

def _format_value(value: float | int) -> str:
    if isinstance(value, int) or float(value).is_integer():
        return f"{int(value):,}"

    return f"{value:,.2f}"

class Agent:
    """
    Orchestrates the interaction between the LLM and the data analysis tools.

    The LLM only chooses the analysis; Pandas computes every number.
    """

    def __init__(self, dataframe: pd.DataFrame, llm: OpenAIClient | None = None) -> None:
        """
        Args:
            dataframe: The data to analyze.
            llm: Client used to understand the questions. Pass one to reuse it
                across requests; a new one is created otherwise.
        """
        self.manager = DataFrameManager(dataframe)
        self.llm = llm or OpenAIClient()

    def process_request(self, user_request: str) -> dict:
        """
        Process a user request.

        Args:
            user_request: User question.

        Returns:
            Dictionary with the 'message', 'table' and 'chart' of the response.

        Raises:
            ValueError: If the analysis does not fit the data.
            RuntimeError: If the question could not be sent to the LLM.
        """

        logger.info("Processing user request.")

        request = self.llm.plan_analysis(user_request, self.manager.describe_columns())

        if not request.supported:
            logger.warning("Unsupported request: %s", request.reason)
            reason = f" {request.reason}" if request.reason else ""
            return _result(f"Sorry, I can't answer this question with the data in the file.{reason}")

        result = self.manager.analyze(request)

        if result.table is None:
            return _result(f"{result.title}: {_format_value(result.value)}")

        chart = None

        if request.chart is not None:
            chart = ChartGenerator.plot(result.table, request.chart, result.title)

        return _result(f"{result.title}.", result.table, chart)
