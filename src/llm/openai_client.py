import json
from typing import get_args
from openai import AuthenticationError, OpenAI
from pydantic import ValidationError
from src.analysis_request import AnalysisRequest, ChartType, FilterOperator, Operation, SortOrder, TimeGrain
from src.config.settings import settings
from src.utils.logger import logger

SYSTEM_PROMPT = """
You turn a question about a table into an analysis request. You never compute
the numbers yourself: the application computes them from your request.

The table has these columns. Text columns list their most common values, number
and date columns their range:

{columns}

Fill the fields like this:

- operation: sum, mean (average), median, min, max, count or count_distinct.
  count counts the rows, or the non-empty values of value_column if one is set.
  count_distinct counts the different values of value_column.
- value_column: the column the operation is computed on. It must be a number
  column for sum, mean, median, min and max. Null to count rows.
- group_by: the column that splits the result ("per region", "by month", "for
  each product"). Null when the answer is a single number.
- time_grain: only when group_by is a date column: day, week, month, quarter or
  year. Use month if the question does not say.
- filters: conditions that keep only some rows.
  For text columns use equals, not_equals or contains, with the value written
  as in the examples above.
  For dates use ISO dates (YYYY-MM-DD); a period is two conditions, e.g.
  March 2025 is greater_or_equal 2025-03-01 and less_than 2025-04-01.
  For numbers write the value with a dot for decimals, e.g. 1500.5.
- sort and limit: "top 3" is descending with limit 3, "worst 2" is ascending
  with limit 2. Otherwise null.
- chart: for grouped results use line when grouping by a date, bar otherwise,
  and pie only when the question asks for shares, percentages or a pie chart.
  Use another type if the question asks for it. Null when the answer is a
  single number or the question asks for no chart.
- supported: false when the question cannot be answered this way, e.g. it
  asks for a forecast, an explanation, a correlation, or data that is not in
  the table. Then write the reason in reason, in the language of the question,
  and set the other fields to null. When supported is true, reason is null.

The question can be in any language.
""".strip()

class OpenAIClient:
    """
    Wrapper around the OpenAI API used to turn questions into analysis requests.
    """

    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.chat_model

    def plan_analysis(self, user_request: str, columns: list[dict]) -> AnalysisRequest:
        """
        Ask the model which analysis answers the question.

        Args:
            user_request: User natural language question.
            columns: The columns of the table, as described by
                DataFrameManager.describe_columns.

        Returns:
            The analysis to run.

        Raises:
            RuntimeError: If the OpenAI request fails or its answer is not valid.
        """

        logger.info("Sending request to OpenAI.")

        column_names = [column["name"] for column in columns]

        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=SYSTEM_PROMPT.format(
                    columns="\n".join(json.dumps(column, ensure_ascii=False) for column in columns)
                ),
                input=user_request,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "analysis_request",
                        "schema": build_schema(column_names),
                        "strict": True
                    }
                }
            )
        except AuthenticationError as e:
            logger.error("OpenAI rejected the API key: %s", e)
            raise RuntimeError(
                "The OpenAI API key is not valid. Check OPENAI_API_KEY in the .env file."
            ) from e
        except Exception as e:
            logger.error("OpenAI request failed: %s", e)
            raise RuntimeError("Failed to understand the question.") from e

        try:
            request = AnalysisRequest.model_validate_json(response.output_text)
        except ValidationError as e:
            logger.error("Invalid answer from OpenAI: %s", e)
            raise RuntimeError("Failed to understand the question.") from e

        logger.info("Analysis request: %s", request.model_dump_json(exclude_none=True))

        return request

def build_schema(column_names: list[str]) -> dict:
    """
    JSON schema of the answer. With strict mode the model can only use these
    operations and these column names, so it cannot invent a column.
    """

    def choice(values) -> dict:
        return {"type": "string", "enum": list(values)}

    def nullable(schema: dict) -> dict:
        return {"anyOf": [schema, {"type": "null"}]}

    filter_schema = {
        "type": "object",
        "properties": {
            "column": choice(column_names),
            "operator": choice(get_args(FilterOperator)),
            "value": {"type": "string"}
        },
        "required": ["column", "operator", "value"],
        "additionalProperties": False
    }

    properties = {
        "supported": {"type": "boolean"},
        "reason": nullable({"type": "string"}),
        "operation": nullable(choice(get_args(Operation))),
        "value_column": nullable(choice(column_names)),
        "group_by": nullable(choice(column_names)),
        "time_grain": nullable(choice(get_args(TimeGrain))),
        "filters": {"type": "array", "items": filter_schema},
        "sort": nullable(choice(get_args(SortOrder))),
        "limit": nullable({"type": "integer"}),
        "chart": nullable(choice(get_args(ChartType)))
    }

    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False
    }
