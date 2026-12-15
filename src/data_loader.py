from pathlib import Path
import pandas as pd
from src.utils.logger import logger

class DataLoader:
    """Handles loading CSV files into pandas DataFrames."""

    REQUIRED_COLUMNS = ("Date", "Product", "Region", "Revenue")

    @staticmethod
    def load_csv(file_path: str | Path) -> pd.DataFrame:
        """
        Load a CSV file into a pandas DataFrame.

        The 'Revenue' column is converted to numbers and the 'Date' column to
        datetimes, so the analysis does not have to parse them again.

        Args:
            file_path: Path to the CSV file.

        Returns:
            A pandas DataFrame.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If the CSV is invalid.
            RuntimeError: If the CSV cannot be loaded.
        """

        file_path = Path(file_path)

        logger.info("Loading CSV file: %s", file_path)

        if not file_path.is_file():
            logger.error("File not found: %s", file_path)
            raise FileNotFoundError(f"File '{file_path}' does not exist.")

        try:
            dataframe = pd.read_csv(file_path)
        except pd.errors.EmptyDataError:
            logger.error("CSV file contains no data.")
            raise ValueError("CSV file contains no data.") from None
        except (pd.errors.ParserError, UnicodeDecodeError) as e:
            logger.error("CSV file could not be parsed: %s", e)
            raise ValueError("The file is not a valid CSV.") from None
        except Exception as e:
            logger.exception("Unexpected error while loading CSV.")
            raise RuntimeError("Unable to load the CSV file.") from e

        # Header cells like " Revenue" would otherwise fail the column check.
        dataframe.columns = dataframe.columns.astype(str).str.strip()

        if dataframe.empty:
            logger.error("The uploaded CSV is empty.")
            raise ValueError("The uploaded CSV is empty.")

        DataLoader._validate_columns(dataframe)
        DataLoader._validate_data_types(dataframe)

        logger.info(
            "CSV loaded successfully (%d rows, %d columns).",
            len(dataframe),
            len(dataframe.columns)
        )

        return dataframe

    @staticmethod
    def _validate_columns(dataframe: pd.DataFrame) -> None:
        """
        Validate required CSV columns.
        """

        missing_columns = [column for column in DataLoader.REQUIRED_COLUMNS if column not in dataframe.columns]

        if missing_columns:
            logger.error("Missing columns: %s", missing_columns)
            raise ValueError("Missing required columns: " + ", ".join(missing_columns))

    @staticmethod
    def _validate_data_types(dataframe: pd.DataFrame) -> None:
        """
        Validate the 'Revenue' and 'Date' columns and convert them in place.
        """

        dataframe["Revenue"] = DataLoader._convert(dataframe["Revenue"], pd.to_numeric, "Revenue")
        dataframe["Date"] = DataLoader._convert(dataframe["Date"], pd.to_datetime, "Date")

    @staticmethod
    def _convert(column: pd.Series, converter, name: str) -> pd.Series:
        converted = converter(column, errors="coerce")
        invalid_count = int(converted.isna().sum())

        if invalid_count:
            logger.error("Found %d invalid %s values.", invalid_count, name)
            raise ValueError(f"{name} column contains {invalid_count} invalid values.")

        return converted
