import csv
import warnings
from pathlib import Path
import pandas as pd
from src.utils.logger import logger

class DataLoader:
    """Handles loading CSV files into pandas DataFrames."""

    # Separators recognised in the header line. Excel saves CSV files with ';'
    # when the system uses the comma as decimal separator (e.g. Italian).
    SEPARATORS = ",;\t"

    # UTF-8 first; Excel on Windows saves plain "CSV" files in cp1252.
    ENCODINGS = ("utf-8", "cp1252")

    # A number written the Italian way: optional '.' thousands groups and an
    # optional ',' decimal part, e.g. "1500", "1.500", "1.500,50", "200,5".
    ITALIAN_NUMBER = r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"

    # The same with ',' for thousands, as Excel writes formatted numbers in
    # English: "1,500", "1,500.50".
    ENGLISH_THOUSANDS = r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?"

    # Excel saves numbers as they are displayed, e.g. "€ 1.500,00" or "12%":
    # currency symbols, percent signs and non-breaking spaces are removed
    # before parsing. Ordinary spaces inside a value are kept, so that values
    # like phone numbers ("+39 333 1234567") stay text.
    NUMBER_DECORATIONS = r"[€$£%\u00a0\u202f]"

    # A UTC offset after a time, e.g. "10:00:00+01:00" or "10:00Z".
    TIME_WITH_OFFSET = r"(\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?)\s*(?:Z|[+-]\d{2}:?\d{2})$"

    @staticmethod
    def load_csv(file_path: str | Path) -> pd.DataFrame:
        """
        Load a CSV file into a pandas DataFrame.

        Any columns are accepted. The separator (',', ';' or tab) is detected
        from the header line, and the type of each column is detected from its
        values: columns whose values are all numbers become numeric, columns
        whose values are all dates become datetimes, the others stay text.
        Numbers can have currency symbols, a percent sign and thousands
        separators; dates keep the time as written, without the UTC offset.

        Files separated by ';' are read with the Italian conventions of Excel:
        decimal comma, '.' for thousands and day/month/year dates.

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
            dataframe = DataLoader._read(file_path, separator)
        except pd.errors.EmptyDataError:
            logger.error("CSV file contains no data.")
            raise ValueError("CSV file contains no data.") from None
        except (pd.errors.ParserError, UnicodeDecodeError) as e:
            logger.error("CSV file could not be parsed: %s", e)
            raise ValueError("The file is not a valid CSV.") from None
        except Exception as e:
            logger.exception("Unexpected error while loading CSV.")
            raise RuntimeError("Unable to load the CSV file.") from e

        DataLoader._clean_column_names(dataframe)

        if dataframe.empty:
            logger.error("The uploaded CSV is empty.")
            raise ValueError("The uploaded CSV is empty.")

        for column in dataframe.columns:
            dataframe[column] = DataLoader._convert_column(dataframe[column], italian)

        logger.info(
            "CSV loaded successfully (%d rows, %d columns).",
            len(dataframe),
            len(dataframe.columns)
        )

        return dataframe

    @staticmethod
    def _read(file_path: Path, separator: str) -> pd.DataFrame:
        """
        Read the CSV as text, trying each supported encoding in turn.

        Every value is read as text and converted later by _convert_column, so
        that numbers like "1.500" (one thousand five hundred in Italian) are not
        turned into 1.5 by the CSV parser. Only empty cells count as missing: by
        default pandas would also drop real names such as "NA" or "None".
        """

        options = {
            "sep": separator,
            "dtype": str,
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
    def _clean_column_names(dataframe: pd.DataFrame) -> None:
        """
        Strip spaces around the column names and reject duplicates.
        """

        dataframe.columns = dataframe.columns.astype(str).str.strip()

        duplicated = dataframe.columns[dataframe.columns.duplicated()].unique().tolist()

        if duplicated:
            logger.error("Duplicate columns: %s", duplicated)
            raise ValueError("Duplicate column names: " + ", ".join(duplicated))

    @staticmethod
    def _convert_column(column: pd.Series, italian: bool) -> pd.Series:
        """
        Convert a text column to numbers or dates when all its values allow it.
        """

        values = column.str.strip()

        # Cells with only spaces are missing values too.
        values = values.where(values.ne(""))
        present = values.notna()

        if not present.any():
            return values

        numbers = DataLoader._parse_numbers(values, italian)

        if numbers[present].notna().all():
            return numbers

        # Words like "May" would otherwise be read as dates of year 1.
        if values[present].str.contains(r"\d").all():
            dates = DataLoader._parse_dates(values, dayfirst=italian)

            if dates[present].notna().all():
                return dates

        return values

    @staticmethod
    def _parse_numbers(values: pd.Series, italian: bool) -> pd.Series:
        """
        Convert values to numbers; values that are not numbers become NaN.
        """

        values = values.str.replace(DataLoader.NUMBER_DECORATIONS, "", regex=True).str.strip()

        if italian:
            # In an Italian file "1.500,50" means 1500.5 and "1.500" means 1500.
            # Values that do not follow that format, like "1500.50", can only be
            # dot decimals, so they are left to pd.to_numeric as they are.
            italian_values = values.str.fullmatch(DataLoader.ITALIAN_NUMBER, na=False)

            values = values.where(
                ~italian_values,
                values.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
            )
        else:
            thousands = values.str.fullmatch(DataLoader.ENGLISH_THOUSANDS, na=False)
            values = values.where(~thousands, values.str.replace(",", "", regex=False))

        return pd.to_numeric(values, errors="coerce")

    @staticmethod
    def _parse_dates(values: pd.Series, dayfirst: bool) -> pd.Series:
        """
        Convert values to dates; values that are not dates become NaT.

        ISO dates (2025-01-03) are tried first because they are never ambiguous:
        pandas would read them as year-day-month when dayfirst is set.

        UTC offsets are removed and the time is kept as written: files exported
        in Italy mix +01:00 and +02:00 because of daylight saving time, and
        pandas rejects a column with different offsets.
        """

        values = values.str.replace(DataLoader.TIME_WITH_OFFSET, r"\1", regex=True)

        parsed = pd.to_datetime(values, format="ISO8601", errors="coerce")

        if (parsed.isna() & values.notna()).any():
            # Pandas warns when it cannot infer a single format for the column.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                parsed = pd.to_datetime(values, errors="coerce", dayfirst=dayfirst)

        return parsed
