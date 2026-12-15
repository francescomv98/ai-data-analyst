import os

# The settings need an API key at import time. The tests never call the real
# API, so a placeholder lets them run without a .env file.
os.environ.setdefault("OPENAI_API_KEY", "test-key")

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")

@pytest.fixture
def sample_dataframe() -> pd.DataFrame:
    """
    Provides a DataFrame like the ones DataLoader returns: dates already
    converted, numbers numeric and text as text.
    """

    return pd.DataFrame(
        {
            "Date": pd.to_datetime([
                "2025-01-01",
                "2025-01-15",
                "2025-02-01",
                "2025-02-15",
                "2025-03-01"
            ]),
            "Product": [
                "Laptop",
                "Mouse",
                "Laptop",
                "Keyboard",
                "Monitor"
            ],
            "Region": [
                "North",
                "South",
                "North",
                "West",
                "East"
            ],
            "Revenue": [
                1500,
                200,
                1700,
                350,
                800
            ]
        }
    )

@pytest.fixture
def write_csv(tmp_path):
    """
    Writes a CSV file from its text and returns its path.
    """

    def write(text: str, encoding: str = "utf-8"):
        file_path = tmp_path / "data.csv"
        file_path.write_text(text, encoding=encoding)
        return file_path

    return write
