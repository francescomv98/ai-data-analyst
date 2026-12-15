import pandas as pd
import pytest
from matplotlib.figure import Figure
from src.chart_generator import ChartGenerator

@pytest.fixture
def table() -> pd.DataFrame:
    return pd.DataFrame({"Region": ["North", "South"], "Total Revenue": [3200, 200]})

@pytest.mark.parametrize("chart_type", ["bar", "line", "pie"])
def test_chart_types(table, chart_type):
    figure = ChartGenerator.plot(table, chart_type, "Total Revenue by Region")

    assert isinstance(figure, Figure)
    assert figure.axes[0].get_title() == "Total Revenue by Region"

def test_axis_labels_come_from_the_columns(table):
    axes = ChartGenerator.plot(table, "bar", "Title").axes[0]

    assert axes.get_xlabel() == "Region"
    assert axes.get_ylabel() == "Total Revenue"

def test_pie_chart_rejects_negative_values():
    table = pd.DataFrame({"Region": ["North", "South"], "Profit": [100, -50]})

    with pytest.raises(ValueError, match="positive"):
        ChartGenerator.plot(table, "pie", "Profit")

def test_pie_chart_rejects_groups_without_values():
    table = pd.DataFrame({"Region": ["North", "South"], "Average Qty": [2.5, float("nan")]})

    with pytest.raises(ValueError, match="positive value for every group"):
        ChartGenerator.plot(table, "pie", "Average Qty")

