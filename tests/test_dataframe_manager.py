import pandas as pd
import pytest
from src.analysis_request import AnalysisRequest, Filter
from src.dataframe_manager import DataFrameManager

def analyze(dataframe: pd.DataFrame, **fields):
    return DataFrameManager(dataframe).analyze(AnalysisRequest(supported=True, **fields))

def test_column_types(sample_dataframe):
    manager = DataFrameManager(sample_dataframe)

    assert manager.column_type("Date") == "date"
    assert manager.column_type("Product") == "text"
    assert manager.column_type("Revenue") == "number"

def test_describe_columns(sample_dataframe):
    columns = {column["name"]: column for column in DataFrameManager(sample_dataframe).describe_columns()}

    assert columns["Product"]["examples"][0] == "Laptop"
    assert columns["Product"]["distinct_values"] == 4
    assert columns["Revenue"]["range"] == [200, 1700]
    assert columns["Date"]["range"] == ["2025-01-01", "2025-03-01"]

def test_single_value(sample_dataframe):
    result = analyze(sample_dataframe, operation="mean", value_column="Revenue")

    assert result.value == 910
    assert result.title == "Average Revenue"
    assert result.table is None

def test_count_rows(sample_dataframe):
    assert analyze(sample_dataframe, operation="count").value == 5

def test_count_distinct(sample_dataframe):
    assert analyze(sample_dataframe, operation="count_distinct", value_column="Product").value == 4

def test_group_by_text_is_sorted_by_value(sample_dataframe):
    result = analyze(sample_dataframe, operation="sum", value_column="Revenue", group_by="Region")

    assert result.table.columns.tolist() == ["Region", "Total Revenue"]
    assert result.table["Region"].tolist() == ["North", "East", "West", "South"]
    assert result.table["Total Revenue"].tolist() == [3200, 800, 350, 200]

def test_top_n(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="sum",
        value_column="Revenue",
        group_by="Product",
        sort="descending",
        limit=2
    )

    assert result.table["Product"].tolist() == ["Laptop", "Monitor"]
    assert result.title == "Top 2: Total Revenue by Product"

def test_bottom_n(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="sum",
        value_column="Revenue",
        group_by="Product",
        sort="ascending",
        limit=1
    )

    assert result.table["Product"].tolist() == ["Mouse"]

def test_group_by_month_is_in_date_order():
    dataframe = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2025-02-10", "2024-12-05", "2025-01-20", "2025-02-11"]),
            "Revenue": [100, 200, 300, 400]
        }
    )

    result = analyze(dataframe, operation="sum", value_column="Revenue", group_by="Date", time_grain="month")

    assert result.table["Date"].tolist() == ["2024-12", "2025-01", "2025-02"]
    assert result.table["Total Revenue"].tolist() == [200, 300, 500]
    assert result.title == "Total Revenue by month"

def test_group_by_date_defaults_to_month(sample_dataframe):
    result = analyze(sample_dataframe, operation="count", group_by="Date")

    assert result.table["Date"].tolist() == ["2025-01", "2025-02", "2025-03"]
    assert result.table["Number of rows"].tolist() == [2, 2, 1]

def test_group_by_week_uses_the_first_day(sample_dataframe):
    result = analyze(sample_dataframe, operation="count", group_by="Date", time_grain="week")

    assert result.table["Date"].iloc[0] == "2024-12-30"

def test_text_filter_ignores_case(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="sum",
        value_column="Revenue",
        filters=[Filter(column="Region", operator="equals", value=" north ")]
    )

    assert result.value == 3200
    assert result.title == "Total Revenue (Region =  north )"

def test_date_filters(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="sum",
        value_column="Revenue",
        filters=[
            Filter(column="Date", operator="greater_or_equal", value="2025-02-01"),
            Filter(column="Date", operator="less_than", value="2025-03-01")
        ]
    )

    assert result.value == 2050

def test_number_filter(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="count",
        filters=[Filter(column="Revenue", operator="greater_than", value="500")]
    )

    assert result.value == 3

def test_contains_filter(sample_dataframe):
    result = analyze(
        sample_dataframe,
        operation="count",
        filters=[Filter(column="Product", operator="contains", value="TOP")]
    )

    assert result.value == 2

def test_no_rows_match_the_filters(sample_dataframe):
    with pytest.raises(ValueError, match="No rows match"):
        analyze(
            sample_dataframe,
            operation="count",
            filters=[Filter(column="Region", operator="equals", value="Mars")]
        )

def test_sum_of_text_column_is_rejected(sample_dataframe):
    with pytest.raises(ValueError, match="'Product' does not contain only numbers"):
        analyze(sample_dataframe, operation="sum", value_column="Product")

def test_unknown_column_is_rejected(sample_dataframe):
    with pytest.raises(ValueError, match="'Profit' does not exist"):
        analyze(sample_dataframe, operation="sum", value_column="Profit")

def test_invalid_filter_value_is_rejected(sample_dataframe):
    with pytest.raises(ValueError, match="not a valid number"):
        analyze(
            sample_dataframe,
            operation="count",
            filters=[Filter(column="Revenue", operator="greater_than", value="a lot")]
        )

def test_missing_text_values_are_grouped_together():
    dataframe = pd.DataFrame({"Region": ["North", None, None], "Revenue": [1, 2, 3]})

    result = analyze(dataframe, operation="sum", value_column="Revenue", group_by="Region")

    assert result.table.values.tolist() == [["(missing)", 5], ["North", 1]]

def test_manager_does_not_modify_dataframe(sample_dataframe):
    original = sample_dataframe.copy()

    analyze(
        sample_dataframe,
        operation="sum",
        value_column="Revenue",
        group_by="Date",
        filters=[Filter(column="Region", operator="equals", value="North")]
    )

    pd.testing.assert_frame_equal(sample_dataframe, original)

def test_group_by_number_column_with_missing_values():
    # The column is float because of the empty cell: labels must stay 2024, not 2024.0.
    dataframe = pd.DataFrame({"Year": [2023, 2024, None], "Revenue": [10, 20, 5]})

    result = analyze(dataframe, operation="sum", value_column="Revenue", group_by="Year")

    assert result.table["Year"].tolist() == [2024, 2023]

def test_limit_on_dates_without_ranking_keeps_the_first_periods(sample_dataframe):
    result = analyze(sample_dataframe, operation="sum", value_column="Revenue", group_by="Date", limit=2)

    assert result.table["Date"].tolist() == ["2025-01", "2025-02"]
    assert result.title == "First 2: Total Revenue by month"

def test_long_text_examples_are_shortened():
    dataframe = pd.DataFrame({"Notes": ["x" * 200]})

    columns = DataFrameManager(dataframe).describe_columns()

    assert columns[0]["examples"] == ["x" * DataFrameManager.MAX_EXAMPLE_LENGTH]

def test_date_filter_without_time_matches_the_whole_day():
    dataframe = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2025-01-03 09:15", "2025-01-03 17:40", "2025-01-04 10:00"]),
            "Revenue": [10, 20, 30]
        }
    )

    def total(operator: str) -> float:
        return analyze(
            dataframe,
            operation="sum",
            value_column="Revenue",
            filters=[Filter(column="Date", operator=operator, value="2025-01-03")]
        ).value

    assert total("equals") == 30
    assert total("less_or_equal") == 30
    assert total("greater_than") == 30
    assert total("not_equals") == 30

def test_date_filter_with_time_is_exact():
    dataframe = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2025-01-03 09:15", "2025-01-03 17:40"]),
            "Revenue": [10, 20]
        }
    )

    result = analyze(
        dataframe,
        operation="sum",
        value_column="Revenue",
        filters=[Filter(column="Date", operator="greater_than", value="2025-01-03 12:00")]
    )

    assert result.value == 20

def test_column_descriptions_are_computed_once(sample_dataframe):
    first = DataFrameManager(sample_dataframe).describe_columns()

    # A new manager on the same data reuses the saved description.
    assert DataFrameManager(sample_dataframe).describe_columns() is first

