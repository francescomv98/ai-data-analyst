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

def test_load_semicolon_csv_with_thousands_separator(tmp_path):
    """
    In Italian files '.' groups the thousands: "1.500" is 1500, not 1.5.
    """

    file_path = tmp_path / "thousands.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "2025-01-03;Laptop;North;1.500\n"
        "2025-01-04;Laptop;North;1.234.567,89\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Revenue"].tolist() == [1500, 1234567.89]

def test_load_semicolon_csv_with_day_first_dates(tmp_path):
    file_path = tmp_path / "italian_dates.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "03/01/2025;Laptop;North;10\n"
        "15/02/2025;Mouse;South;20\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Date"].dt.strftime("%Y-%m-%d").tolist() == ["2025-01-03", "2025-02-15"]

def test_load_semicolon_csv_with_iso_dates(tmp_path):
    file_path = tmp_path / "iso_dates.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "2025-01-03;Laptop;North;10\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Date"].dt.strftime("%Y-%m-%d").tolist() == ["2025-01-03"]

def test_load_csv_saved_in_cp1252(tmp_path):
    """
    Excel on Windows saves plain CSV files in cp1252, not UTF-8.
    """

    file_path = tmp_path / "cp1252.csv"
    file_path.write_text(
        "Date;Product;Region;Revenue\n"
        "2025-01-03;Caffè;Città;10\n",
        encoding="cp1252"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Product"].tolist() == ["Caffè"]
    assert dataframe["Region"].tolist() == ["Città"]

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

@pytest.mark.parametrize("separator", [",", ";"])
def test_load_csv_keeps_names_like_na(tmp_path, separator):
    """
    "NA" (North America) and "None" are real names, not missing values.
    """

    file_path = tmp_path / "na.csv"
    file_path.write_text(
        separator.join(["Date", "Product", "Region", "Revenue"]) + "\n"
        + separator.join(["2025-01-03", "None", "NA", "10"]) + "\n"
    )

    dataframe = DataLoader.load_csv(file_path)

    assert dataframe["Product"].tolist() == ["None"]
    assert dataframe["Region"].tolist() == ["NA"]
