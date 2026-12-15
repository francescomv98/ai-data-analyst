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

    # UTF-8 first; Excel on Windows saves plain "CSV" files in cp1252.
    ENCODINGS = ("utf-8", "cp1252")

    # A number written the Italian way: optional '.' thousands groups and an
    # optional ',' decimal part, e.g. "1500", "1.500", "1.500,50", "200,5".
    ITALIAN_NUMBER = r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"

    @staticmethod
    def load_csv(file_path: str | Path) -> pd.DataFrame:
        """
        Load a CSV file into a pandas DataFrame.

        The separator (',', ';' or tab) is detected from the header line. Files
        separated by ';' are read with the Italian conventions of Excel: decimal
        comma, '.' for thousands and day/month/year dates. The 'Revenue' column
        is converted to numbers and the 'Date' column to datetimes, so the
        analysis does not have to parse them again.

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
        italian = separator == ";"

        try:
            dataframe = DataLoader._read(file_path, separator, italian)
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
        DataLoader._validate_data_types(dataframe, italian)

        logger.info(
            "CSV loaded successfully (%d rows, %d columns).",
            len(dataframe),
            len(dataframe.columns)
        )

        return dataframe

    @staticmethod
    def _read(file_path: Path, separator: str, italian: bool) -> pd.DataFrame:
        """
        Read the CSV, trying each supported encoding in turn.

        Italian files are read as text so that numbers like "1.500" (one
        thousand five hundred) are not turned into 1.5 by the CSV parser.

        Only empty cells count as missing: by default pandas would also drop
        real names such as "NA" (North America) or "None".
        """

        options = {
            "sep": separator,
            "dtype": str if italian else None,
            "keep_default_na": False,
            "na_values": [""]
        }

        *first_encodings, last_encoding = DataLoader.ENCODINGS

        for encoding in first_encodings:
            try:
                return pd.read_csv(file_path, encoding=encoding, **options)
            except UnicodeDecodeError:
                logger.info("File is not %s, trying the next encoding.", encoding)

        return pd.read_csv(file_path, encoding=last_encoding, **options)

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
    def _validate_data_types(dataframe: pd.DataFrame, italian: bool = False) -> None:
        """
        Validate the columns, converting 'Revenue' and 'Date' in place.
        """

        dataframe["Revenue"] = DataLoader._check_invalid(
            DataLoader._parse_revenue(dataframe["Revenue"], italian),
            "Revenue"
        )

        dataframe["Date"] = DataLoader._check_invalid(
            DataLoader._parse_dates(dataframe["Date"], dayfirst=italian),
            "Date"
        )

        # Rows without a product or region would be left out of the rankings
        # while still counting in the average, so the totals would not match.
        for name in DataLoader.TEXT_COLUMNS:
            column = dataframe[name]
            empty_count = int((column.isna() | column.astype(str).str.strip().eq("")).sum())

            if empty_count:
                logger.error("Found %d empty %s values.", empty_count, name)
                raise ValueError(f"{name} column contains {empty_count} empty values.")

    @staticmethod
    def _parse_revenue(column: pd.Series, italian: bool) -> pd.Series:
        """
        Convert revenue values to numbers; invalid values become NaN.
        """

        if not italian:
            return pd.to_numeric(column, errors="coerce")

        values = column.str.strip()

        # In an Italian file "1.500,50" means 1500.5 and "1.500" means 1500.
        # Values that do not follow that format, like "1500.50", can only be
        # dot decimals, so they are left to pd.to_numeric as they are.
        italian_values = values.str.fullmatch(DataLoader.ITALIAN_NUMBER, na=False)

        normalized = values.where(
            ~italian_values,
            values.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        )

        return pd.to_numeric(normalized, errors="coerce")

    @staticmethod
    def _parse_dates(column: pd.Series, dayfirst: bool) -> pd.Series:
        """
        Convert dates; invalid values become NaT.

        ISO dates (2025-01-03) are tried first because they are never ambiguous:
        pandas would read them as year-day-month when dayfirst is set.
        """

        parsed = pd.to_datetime(column, format="ISO8601", errors="coerce")

        if parsed.isna().any():
            parsed = pd.to_datetime(column, errors="coerce", dayfirst=dayfirst)

        return parsed

    @staticmethod
    def _check_invalid(converted: pd.Series, name: str) -> pd.Series:
        invalid_count = int(converted.isna().sum())

        if invalid_count:
            logger.error("Found %d invalid %s values.", invalid_count, name)
            raise ValueError(f"{name} column contains {invalid_count} invalid values.")

        return converted
