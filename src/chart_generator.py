import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from src.analysis_request import ChartType
from src.utils.logger import logger

class ChartGenerator:
    """
    Generates charts from analysis results.

    Figures are built with the object-oriented API instead of pyplot: pyplot keeps
    every figure alive until it is closed, and it isn't safe to use from the worker
    threads Gradio runs the callbacks in.
    """

    @staticmethod
    def plot(table: pd.DataFrame, chart_type: ChartType, title: str) -> Figure:
        """
        Draw a chart of a two-column table: labels in the first column, values
        in the second.

        Args:
            table: The table to draw, e.g. regions and their total revenue.
            chart_type: 'bar', 'line' or 'pie'.
            title: The chart title.

        Returns:
            A Matplotlib Figure.

        Raises:
            ValueError: If the table cannot be drawn as the requested chart.
        """

        logger.info("Generating %s chart.", chart_type)

        if len(table.columns) != 2:
            raise ValueError("A chart needs a table with a label column and a value column.")

        label_column, value_column = table.columns
        labels = table[label_column].astype(str)
        values = table[value_column]

        fig = Figure(figsize=(8, 5), constrained_layout=True)
        ax = fig.subplots()

        if chart_type == "pie":
            # A group whose values are all empty has no value (NaN) and no slice.
            if values.isna().any() or (values < 0).any() or values.sum() <= 0:
                raise ValueError("A pie chart needs a positive value for every group.")

            ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90, counterclock=False)
            ax.set_title(title)
        else:
            if chart_type == "line":
                ax.plot(labels, values, marker="o", linewidth=2)
            else:
                ax.bar(labels, values)

            ChartGenerator._style(ax, title, label_column, value_column)

        logger.info("Chart generated successfully.")

        return fig

    @staticmethod
    def _style(ax: Axes, title: str, x_label: str, y_label: str) -> None:
        ax.set_title(title)
        ax.set_xlabel(x_label)
        ax.set_ylabel(y_label)

        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.grid(axis="y", linestyle="--", alpha=0.4)

        # Right-align the rotated labels so each one ends under its own tick.
        ax.tick_params(axis="x", labelrotation=30)

        for label in ax.get_xticklabels():
            label.set_horizontalalignment("right")
