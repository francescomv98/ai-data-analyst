from pathlib import Path
import pytest
import pandas as pd
from src.data_loader import DataLoader

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

def test_load_valid_csv():
    """
    Test loading a valid CSV file.
    """

    file_path = DATA_DIR / "sales.csv"

    dataframe = DataLoader.load_csv(file_path)

    assert isinstance(dataframe, pd.DataFrame)
    assert not dataframe.empty

    assert list(dataframe.columns) == [
        "Date",
        "Product",
        "Region",
        "Revenue"
    ]

def test_load_missing_file():
    """
    Test loading a non-existing CSV file.
    """

    file_path = DATA_DIR / "missing.csv"

    with pytest.raises(FileNotFoundError):
        DataLoader.load_csv(file_path)

def test_load_empty_csv():
    """
    Test loading an empty CSV file.
    """

    file_path = DATA_DIR / "sales_empty.csv"

    with pytest.raises(ValueError):
        DataLoader.load_csv(file_path)

def test_load_csv_with_missing_columns():
    """
    Test loading a CSV missing required columns.
    """

    file_path = DATA_DIR / "sales_missing_columns.csv"

    with pytest.raises(ValueError):
        DataLoader.load_csv(file_path)

def test_load_dirty_csv():
    """
    Test loading a CSV containing invalid values.

    Revenue column contains non numeric values.
    """

    file_path = DATA_DIR / "sales_dirty.csv"

    with pytest.raises(ValueError):
        DataLoader.load_csv(file_path)

def test_load_csv_with_invalid_dates(tmp_path):
    file_path = tmp_path / "bad_dates.csv"
    file_path.write_text(
        "Date,Product,Region,Revenue\n"
        "2025-01-03,Laptop,North,1500\n"
        "not a date,Mouse,South,200\n"
    )

    with pytest.raises(ValueError, match="Date"):
        DataLoader.load_csv(file_path)

def test_revenue_is_numeric_after_loading():
    dataframe = DataLoader.load_csv(DATA_DIR / "sales.csv")

    assert pd.api.types.is_numeric_dtype(dataframe["Revenue"])

def test_dates_are_parsed_after_loading():
    dataframe = DataLoader.load_csv(DATA_DIR / "sales.csv")

    assert pd.api.types.is_datetime64_any_dtype(dataframe["Date"])

def test_load_invalid_csv():
    with pytest.raises(ValueError):
        DataLoader.load_csv(DATA_DIR / "sales_invalid.csv")

def test_load_csv_with_spaces_in_header(tmp_path):
    file_path = tmp_path / "spaces.csv"
    file_path.write_text(
        "Date, Product, Region, Revenue\n"
        "2025-01-03,Laptop,North,1500\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert list(dataframe.columns) == ["Date", "Product", "Region", "Revenue"]

def test_load_csv_with_semicolon_separator(tmp_path):
    """
    CSV saved by Excel with Italian settings: ';' separator and decimal comma.
    """

    file_path = tmp_path / "semicolon.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "2025-01-03;Laptop;North;1500,50\n"
        "2025-01-08;Mouse;South;200\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert list(dataframe.columns) == ["Date", "Product", "Region", "Revenue"]
    assert dataframe["Revenue"].tolist() == [1500.5, 200]

def test_load_semicolon_csv_with_dot_decimals(tmp_path):
    file_path = tmp_path / "semicolon_dot.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "2025-01-03;Laptop;North;1500.50\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Revenue"].tolist() == [1500.5]

def test_load_csv_with_tab_separator(tmp_path):
    file_path = tmp_path / "tabs.csv"
    file_path.write_text(
        "Date\tProduct\tRegion\tRevenue\n"
        "2025-01-03\tLaptop\tNorth\t1500\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Revenue"].tolist() == [1500]

@pytest.mark.parametrize(
    ("column", "rows"),
    [
        ("Product", "2025-01-04, ,North,1500\n2025-01-05,,North,300\n"),
        ("Region", "2025-01-04,Laptop, ,1500\n2025-01-05,Laptop,,300\n")
    ]
)
def test_load_csv_with_empty_text_values(tmp_path, column, rows):
    """
    Blank and missing Product or Region values are rejected.
    """

    file_path = tmp_path / "empty_text.csv"
    file_path.write_text(
        "Date,Product,Region,Revenue\n"
        "2025-01-03,Mouse,South,200\n" + rows
    )

    with pytest.raises(ValueError, match=f"{column} column contains 2 empty values"):
        DataLoader.load_csv(file_path)
