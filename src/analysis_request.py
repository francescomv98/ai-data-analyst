from typing import Literal
from pydantic import BaseModel, Field

Operation = Literal["sum", "mean", "median", "min", "max", "count", "count_distinct"]
FilterOperator = Literal[
    "equals",
    "not_equals",
    "contains",
    "greater_than",
    "greater_or_equal",
    "less_than",
    "less_or_equal"
]
TimeGrain = Literal["day", "week", "month", "quarter", "year"]
ChartType = Literal["bar", "line", "pie"]
SortOrder = Literal["descending", "ascending"]

class Filter(BaseModel):
    """
    A condition on one column, e.g. Region equals "North".
    """

    column: str
    operator: FilterOperator
    value: str

class AnalysisRequest(BaseModel):
    """
    The analysis the LLM chose for a question. The numbers are always computed
    with Pandas from this description, never by the LLM.
    """

    supported: bool
    reason: str | None = None
    operation: Operation | None = None
    value_column: str | None = None
    group_by: str | None = None
    time_grain: TimeGrain | None = None
    filters: list[Filter] = Field(default_factory=list)
    sort: SortOrder | None = None
    limit: int | None = Field(default=None, ge=1)
    chart: ChartType | None = None
