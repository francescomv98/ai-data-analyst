from dataclasses import dataclass
from typing import Literal
import pandas as pd
from src.analysis_request import AnalysisRequest, Filter
from src.utils.logger import logger

ColumnType = Literal["number", "date", "text"]

MISSING_LABEL = "(missing)"

# Operations that need a numeric column.
NUMERIC_OPERATIONS = {"sum", "mean", "median", "min", "max"}

OPERATION_LABELS = {
    "sum": "Total {column}",
    "mean": "Average {column}",
    "median": "Median {column}",
    "min": "Minimum {column}",
    "max": "Maximum {column}",
    "count": "Count of {column}",
    "count_distinct": "Distinct {column}"
}

OPERATOR_SYMBOLS = {
    "equals": "=",
    "not_equals": "≠",
    "contains": "contains",
    "greater_than": ">",
    "greater_or_equal": "≥",
    "less_than": "<",
    "less_or_equal": "≤"
}

COMPARISONS = {
    "equals": "eq",
    "not_equals": "ne",
    "greater_than": "gt",
    "greater_or_equal": "ge",
    "less_than": "lt",
    "less_or_equal": "le"
}

PERIODS = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}

@dataclass
class AnalysisResult:
    """
    The result of an analysis: a single value, or a table with one row per group.
    """

    title: str
    value: float | int | None = None
    table: pd.DataFrame | None = None

class DataFrameManager:
    """
    Runs the analyses described by an AnalysisRequest on a pandas DataFrame.

    The DataFrame is only read, never modified, so it is not copied. Only the
    description of its columns is saved in its attrs, to reuse it.
    """

    # How many values of a text column are shown to the LLM as examples, and
    # how long each one can be (a column of notes would fill the prompt).
    MAX_EXAMPLES = 10
    MAX_EXAMPLE_LENGTH = 50

    # Key of the column descriptions saved in DataFrame.attrs.
    DESCRIPTIONS_KEY = "column_descriptions"

    def __init__(self, dataframe: pd.DataFrame) -> None:
        """
        Initialize the DataFrame manager.

        Args:
            dataframe: The DataFrame to analyze, as returned by DataLoader.
        """
        self.df = dataframe

    def column_type(self, column: str) -> ColumnType:
        """
        Return the type of a column: number, date or text.
        """
        self._check_column(column)

        series = self.df[column]

        if pd.api.types.is_bool_dtype(series):
            return "text"

        if pd.api.types.is_numeric_dtype(series):
            return "number"

        if pd.api.types.is_datetime64_any_dtype(series):
            return "date"

        return "text"

    def describe_columns(self) -> list[dict]:
        """
        Describe the columns for the LLM: name, type and, to help it write
        filters, the most common values of text columns or the range of number
        and date columns.

        The description takes seconds on large files and the data never
        changes, so it is computed once and saved in the DataFrame's attrs.
        """

        cached = self.df.attrs.get(self.DESCRIPTIONS_KEY)

        if cached is not None:
            return cached

        descriptions = []

        for column in self.df.columns:
            column_type = self.column_type(column)
            values = self.df[column].dropna()
            description = {"name": column, "type": column_type}

            if column_type == "text":
                counts = values.value_counts()
                description["distinct_values"] = len(counts)
                description["examples"] = [
                    str(value)[:self.MAX_EXAMPLE_LENGTH] for value in counts.index[:self.MAX_EXAMPLES]
                ]
            elif not values.empty:
                low, high = values.min(), values.max()

                if column_type == "date":
                    low, high = low.date().isoformat(), high.date().isoformat()
                else:
                    low, high = _plain_number(low), _plain_number(high)

                description["range"] = [low, high]

            descriptions.append(description)

        self.df.attrs[self.DESCRIPTIONS_KEY] = descriptions

        return descriptions

    def analyze(self, request: AnalysisRequest) -> AnalysisResult:
        """
        Run the analysis described by the request.

        Raises:
            ValueError: If the request does not fit the data, e.g. a sum of a
                text column, or if no rows match the filters.
        """

        operation = request.operation

        if operation is None:
            raise ValueError("The question does not say what to compute.")

        self._check_operation(operation, request.value_column)

        logger.info(
            "Running analysis: %s of %s by %s.",
            operation,
            request.value_column,
            request.group_by
        )

        data = self._apply_filters(request.filters)

        if data.empty:
            raise ValueError("No rows match the filters" + self._filters_text(request.filters) + ".")

        value_label = self._value_label(operation, request.value_column)

        if request.group_by is None:
            value = self._aggregate(data, operation, request.value_column)
            return AnalysisResult(title=value_label + self._filters_text(request.filters), value=value)

        table = self._grouped(data, request, value_label)

        by_date = self.column_type(request.group_by) == "date"

        if by_date:
            title = f"{value_label} by {request.time_grain or 'month'}"
        else:
            title = f"{value_label} by {request.group_by}"

        if request.limit is not None:
            # Without a ranking, dates keep their order: the limit keeps the first ones.
            if by_date and request.sort is None:
                position = "First"
            else:
                position = "Bottom" if request.sort == "ascending" else "Top"

            title = f"{position} {request.limit}: {title}"

        return AnalysisResult(title=title + self._filters_text(request.filters), table=table)

    def _check_column(self, column: str) -> None:
        if column not in self.df.columns:
            logger.error("Unknown column: %s", column)
            raise ValueError(f"Column '{column}' does not exist.")

    def _check_operation(self, operation: str, value_column: str | None) -> None:
        if value_column is None:
            if operation != "count":
                raise ValueError(f"The operation '{operation}' needs a column to compute it on.")
            return

        self._check_column(value_column)

        if operation in NUMERIC_OPERATIONS and self.column_type(value_column) != "number":
            raise ValueError(
                f"Column '{value_column}' does not contain only numbers, "
                f"so its {OPERATION_LABELS[operation].split()[0].lower()} cannot be computed."
            )

    def _apply_filters(self, filters: list[Filter]) -> pd.DataFrame:
        mask = pd.Series(True, index=self.df.index)

        for condition in filters:
            mask &= self._filter_mask(condition)

        return self.df[mask]

    def _filter_mask(self, condition: Filter) -> pd.Series:
        column_type = self.column_type(condition.column)
        series = self.df[condition.column]
        operator = condition.operator

        if column_type == "text":
            text = series.astype("string").str.strip().str.casefold()
            value = condition.value.strip().casefold()

            if operator == "contains":
                return text.str.contains(value, regex=False).fillna(False).astype(bool)

            if operator in ("equals", "not_equals"):
                return getattr(text, COMPARISONS[operator])(value).fillna(operator == "not_equals").astype(bool)

            raise ValueError(f"Column '{condition.column}' contains text, so it cannot be compared with '{condition.value}'.")

        if operator == "contains":
            raise ValueError(f"Column '{condition.column}' does not contain text, so 'contains' cannot be used on it.")

        value = self._filter_value(condition, column_type)

        # A date without a time means the whole day: "equals 2025-01-03" also
        # matches 2025-01-03 17:40, and "less_or_equal" includes that day.
        if column_type == "date" and value == value.normalize():
            series = series.dt.normalize()

        return getattr(series, COMPARISONS[operator])(value)

    @staticmethod
    def _filter_value(condition: Filter, column_type: ColumnType) -> float | pd.Timestamp:
        try:
            if column_type == "number":
                return float(condition.value)

            return pd.Timestamp(condition.value)
        except ValueError:
            raise ValueError(
                f"'{condition.value}' is not a valid {column_type} for column '{condition.column}'."
            ) from None

    @staticmethod
    def _aggregate(data: pd.DataFrame, operation: str, value_column: str | None) -> float | int:
        if value_column is None:
            return len(data)

        series = data[value_column]

        if operation == "count":
            return int(series.count())

        if operation == "count_distinct":
            return int(series.nunique())

        value = getattr(series, operation)()

        if pd.isna(value):
            raise ValueError(f"Column '{value_column}' has no values to compute.")

        return round(float(value), 2)

    def _grouped(self, data: pd.DataFrame, request: AnalysisRequest, value_label: str) -> pd.DataFrame:
        group_by = request.group_by
        column_type = self.column_type(group_by)
        keys = data[group_by]

        if column_type == "date":
            grain = request.time_grain or "month"
            keys = keys.dt.to_period(PERIODS[grain])
        elif column_type == "text":
            keys = keys.fillna(MISSING_LABEL)

        grouped = data.groupby(keys, sort=True)

        if request.value_column is None:
            result = grouped.size()
        else:
            aggregation = "nunique" if request.operation == "count_distinct" else request.operation
            result = grouped[request.value_column].agg(aggregation)

        if column_type == "date":
            # Periods sort by date; their labels are only built afterwards.
            if request.time_grain == "week":
                result.index = result.index.start_time.strftime("%Y-%m-%d")
            else:
                result.index = result.index.astype(str)
        elif column_type == "number" and (result.index % 1 == 0).all():
            # A number column with empty cells is float: show 2024, not 2024.0.
            result.index = result.index.astype("int64")

        # Dates stay in date order unless a ranking was asked for.
        if request.sort is not None or column_type != "date":
            result = result.sort_values(ascending=request.sort == "ascending")

        if request.limit is not None:
            result = result.head(request.limit)

        if pd.api.types.is_float_dtype(result):
            result = result.round(2)

        return result.rename(value_label).rename_axis(group_by).reset_index()

    @staticmethod
    def _value_label(operation: str, value_column: str | None) -> str:
        if value_column is None:
            return "Number of rows"

        return OPERATION_LABELS[operation].format(column=value_column)

    @staticmethod
    def _filters_text(filters: list[Filter]) -> str:
        if not filters:
            return ""

        conditions = ", ".join(
            f"{condition.column} {OPERATOR_SYMBOLS[condition.operator]} {condition.value}"
            for condition in filters
        )

        return f" ({conditions})"

def _plain_number(value) -> float | int:
    """
    Turn a NumPy number into a plain Python one, so it can be sent as JSON.
    """
    number = float(value)
    return int(number) if number.is_integer() else round(number, 2)
