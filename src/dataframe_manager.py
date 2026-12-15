import pandas as pd
from src.utils.logger import logger

class DataFrameManager:
    """
    Provides data analysis operations on a pandas DataFrame.

    The DataFrame is only read, never modified, so it is not copied.
    """

    def __init__(self, dataframe: pd.DataFrame) -> None:
        """
        Initialize the DataFrame manager.

        Args:
            dataframe: The DataFrame to analyze.
        """
        self.df = dataframe

    def _validate_columns(self, *required_columns: str) -> None:
        """
        Validate that all required columns exist.

        Args:
            required_columns: Required column names.

        Raises:
            ValueError: If one or more columns are missing.
        """
        missing_columns = [column for column in required_columns if column not in self.df.columns]

        if missing_columns:
            logger.error("Missing required columns: %s", missing_columns)
            raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")

    def get_average_revenue(self) -> float:
        """
        Calculate the average revenue.

        Returns:
            Average revenue.
        """
        self._validate_columns("Revenue")

        logger.info("Calculating average revenue.")

        return float(self.df["Revenue"].mean())

    def get_top_products(self, top_n: int = 5) -> pd.DataFrame:
        """
        Return the top N products by total revenue.

        Args:
            top_n: Number of products to return.

        Returns:
            DataFrame containing the top products.
        """
        self._validate_columns("Product", "Revenue")

        logger.info("Calculating top %d products.", top_n)

        return (
            self.df
            .groupby("Product")["Revenue"]
            .sum()
            .nlargest(top_n)
            .reset_index()
        )

    def get_best_region(self) -> pd.DataFrame:
        """
        Return regions ordered by total revenue.

        Returns:
            DataFrame ordered by revenue.
        """
        self._validate_columns("Region", "Revenue")

        logger.info("Calculating revenue by region.")

        return (
            self.df
            .groupby("Region")["Revenue"]
            .sum()
            .sort_values(ascending=False)
            .reset_index()
        )

    def get_monthly_revenue(self) -> pd.DataFrame:
        """
        Aggregate revenue by month, in chronological order.

        Returns:
            DataFrame with monthly revenue.
        """
        self._validate_columns("Date", "Revenue")

        logger.info("Calculating monthly revenue.")

        # A no-op when the dates were already parsed by DataLoader.
        months = pd.to_datetime(self.df["Date"]).dt.to_period("M").rename("Month")

        # Grouping on the periods (not on strings) keeps the months in date order.
        result = self.df["Revenue"].groupby(months).sum().reset_index()
        result["Month"] = result["Month"].astype(str)

        return result
