import csv
from pathlib import Path
import pandas as pd
from src.utils.logger import logger

class DataLoader:
    """Handles loading CSV files into pandas DataFrames."""

    REQUIRED_COLUMNS = ("Date", "Product", "Region", "Revenue")

    TEXT_COLUMNS = ("Product", "Region")

    # Separators recognised in the header line. Excel saves CSV files with ';'
    # when the system uses the comma as decimal separator (e.g. Italian).
    SEPARATORS = ",;\t"

    @staticmethod
    def load_csv(file_path: str | Path) -> pd.DataFrame:
        """
        Load a CSV file into a pandas DataFrame.

        The separator (',', ';' or tab) is detected from the header line. The
        'Revenue' column is converted to numbers and the 'Date' column to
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

        separator = DataLoader._detect_separator(file_path)

        # Files separated by ';' usually write decimals with a comma ("1500,50").
        # Values written with a dot are still parsed later by pd.to_numeric.
        decimal = "," if separator == ";" else "."

        try:
            dataframe = pd.read_csv(file_path, sep=separator, decimal=decimal)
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
    def _detect_separator(file_path: Path) -> str:
        """
        Detect the column separator from the header line, defaulting to ','.
        """

        with file_path.open(encoding="utf-8-sig", errors="replace") as file:
            header = file.readline()

        try:
            return csv.Sniffer().sniff(header, delimiters=DataLoader.SEPARATORS).delimiter
        except csv.Error:
            return ","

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
        Validate the columns, converting 'Revenue' and 'Date' in place.
        """

        dataframe["Revenue"] = DataLoader._convert(dataframe["Revenue"], pd.to_numeric, "Revenue")
        dataframe["Date"] = DataLoader._convert(dataframe["Date"], pd.to_datetime, "Date")

        # Rows without a product or region would be left out of the rankings
        # while still counting in the average, so the totals would not match.
        for name in DataLoader.TEXT_COLUMNS:
            column = dataframe[name]
            empty_count = int((column.isna() | column.astype(str).str.strip().eq("")).sum())

            if empty_count:
                logger.error("Found %d empty %s values.", empty_count, name)
                raise ValueError(f"{name} column contains {empty_count} empty values.")

    @staticmethod
    def _convert(column: pd.Series, converter, name: str) -> pd.Series:
        converted = converter(column, errors="coerce")
        invalid_count = int(converted.isna().sum())

        if invalid_count:
            logger.error("Found %d invalid %s values.", invalid_count, name)
            raise ValueError(f"{name} column contains {invalid_count} invalid values.")

        return converted
