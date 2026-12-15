from collections.abc import Callable
import pandas as pd
from matplotlib.figure import Figure
from src.chart_generator import ChartGenerator
from src.dataframe_manager import DataFrameManager
from src.llm.openai_client import OpenAIClient
from src.utils.logger import logger

def _result(message: str, table: pd.DataFrame | None = None, chart: Figure | None = None) -> dict:
    return {"message": message, "table": table, "chart": chart}

class Agent:
    """
    Orchestrates the interaction between the LLM and the data analysis tools.
    """

    def __init__(self, dataframe: pd.DataFrame, llm: OpenAIClient | None = None) -> None:
        """
        Args:
            dataframe: The data to analyze.
            llm: Client used to classify the requests. Pass one to reuse it
                across requests; a new one is created otherwise.
        """
        self.manager = DataFrameManager(dataframe)
        self.llm = llm or OpenAIClient()

        self.actions: dict[str, Callable[[], dict]] = {
            "average_revenue": self._average_revenue,
            "top_products": self._top_products,
            "best_region": self._best_region,
            "monthly_revenue": self._monthly_revenue
        }

    def process_request(self, user_request: str) -> dict:
        """
        Process a user request.

        Args:
            user_request: User question.

        Returns:
            Dictionary with the 'message', 'table' and 'chart' of the response.
        """

        logger.info("Processing user request.")

        action = self.llm.detect_action(user_request)

        handler = self.actions.get(action)

        if handler is None:
            logger.warning("Unsupported action: %s", action)
            return _result("Sorry, I couldn't understand your request.")

        return handler()

    def _average_revenue(self) -> dict:
        average = self.manager.get_average_revenue()

        return _result(f"Average revenue: {average:,.2f}")

    def _top_products(self) -> dict:
        dataframe = self.manager.get_top_products()

        return _result(
            "Top products by revenue.",
            dataframe,
            ChartGenerator.plot_top_products(dataframe)
        )

    def _best_region(self) -> dict:
        dataframe = self.manager.get_best_region()

        return _result(
            "Regions ranked by revenue.",
            dataframe,
            ChartGenerator.plot_best_region(dataframe)
        )

    def _monthly_revenue(self) -> dict:
        dataframe = self.manager.get_monthly_revenue()

        return _result(
            "Monthly revenue.",
            dataframe,
            ChartGenerator.plot_monthly_revenue(dataframe)
        )
