from pathlib import Path
import pytest
import pandas as pd
from src.data_loader import DataLoader

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

def test_load_valid_csv():
    dataframe = DataLoader.load_csv(DATA_DIR / "sales.csv")

    assert list(dataframe.columns) == ["Date", "Product", "Region", "Revenue"]
    assert len(dataframe) == 14

def test_column_types_are_detected():
    dataframe = DataLoader.load_csv(DATA_DIR / "sales.csv")

    assert pd.api.types.is_datetime64_any_dtype(dataframe["Date"])
    assert pd.api.types.is_numeric_dtype(dataframe["Revenue"])
    assert pd.api.types.is_string_dtype(dataframe["Product"])

def test_load_missing_file():
    with pytest.raises(FileNotFoundError):
        DataLoader.load_csv(DATA_DIR / "missing.csv")

def test_load_empty_csv():
    with pytest.raises(ValueError, match="empty"):
        DataLoader.load_csv(DATA_DIR / "sales_empty.csv")

def test_load_file_without_data(write_csv):
    with pytest.raises(ValueError, match="no data"):
        DataLoader.load_csv(write_csv(""))

def test_any_columns_are_accepted(write_csv):
    dataframe = DataLoader.load_csv(write_csv(
        "Employee,Department,Salary\n"
        "Anna,Sales,2350.5\n"
        "Luca,IT,2900\n"
    ))

    assert list(dataframe.columns) == ["Employee", "Department", "Salary"]
    assert dataframe["Salary"].tolist() == [2350.5, 2900]

def test_column_with_some_text_stays_text():
    """
    sales_dirty.csv has 'abc' and an empty cell in Revenue: the column is not
    numeric, and the empty cell is a missing value.
    """

    dataframe = DataLoader.load_csv(DATA_DIR / "sales_dirty.csv")

    assert not pd.api.types.is_numeric_dtype(dataframe["Revenue"])
    assert dataframe["Revenue"].isna().sum() == 1

def test_empty_cells_are_missing_values(write_csv):
    dataframe = DataLoader.load_csv(write_csv(
        "Product,Revenue\n"
        "Laptop,1500\n"
        " ,\n"
    ))

    assert dataframe["Product"].isna().tolist() == [False, True]
    assert pd.api.types.is_numeric_dtype(dataframe["Revenue"])
    assert dataframe["Revenue"].isna().tolist() == [False, True]

def test_words_are_not_read_as_dates(write_csv):
    # pandas would read "May" as 1 May of year 1.
    dataframe = DataLoader.load_csv(write_csv("Month,Revenue\nMay,10\nJune,20\n"))

    assert not pd.api.types.is_datetime64_any_dtype(dataframe["Month"])

def test_mixed_date_formats_stay_text(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Date,Revenue\n2025-01-03,10\nnot a date 1,20\n"))

    assert not pd.api.types.is_datetime64_any_dtype(dataframe["Date"])

def test_load_csv_with_spaces_in_header(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Date, Product , Revenue\n2025-01-03,Laptop,1500\n"))

    assert list(dataframe.columns) == ["Date", "Product", "Revenue"]

def test_duplicate_columns_are_rejected(write_csv):
    with pytest.raises(ValueError, match="Duplicate column names: Revenue"):
        DataLoader.load_csv(write_csv("Revenue, Revenue\n1,2\n"))

def test_load_csv_with_semicolon_separator(write_csv):
    """
    CSV saved by Excel with Italian settings: ';' separator and decimal comma.
    """

    dataframe = DataLoader.load_csv(write_csv(
        "Date;Product;Revenue\n"
        "2025-01-03;Laptop;1500,50\n"
        "2025-01-08;Mouse;200\n"
    ))

    assert list(dataframe.columns) == ["Date", "Product", "Revenue"]
    assert dataframe["Revenue"].tolist() == [1500.5, 200]

def test_load_semicolon_csv_with_dot_decimals(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Product;Revenue\nLaptop;1500.50\n"))

    assert dataframe["Revenue"].tolist() == [1500.5]

def test_load_semicolon_csv_with_thousands_separator(write_csv):
    """
    In Italian files '.' groups the thousands: "1.500" is 1500, not 1.5.
    """

    dataframe = DataLoader.load_csv(write_csv("Product;Revenue\nLaptop;1.500\nLaptop;1.234.567,89\n"))

    assert dataframe["Revenue"].tolist() == [1500, 1234567.89]

def test_load_semicolon_csv_with_day_first_dates(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Date;Revenue\n03/01/2025;10\n15/02/2025;20\n"))

    assert dataframe["Date"].dt.strftime("%Y-%m-%d").tolist() == ["2025-01-03", "2025-02-15"]

def test_load_semicolon_csv_with_iso_dates(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Date;Revenue\n2025-01-03;10\n"))

    assert dataframe["Date"].dt.strftime("%Y-%m-%d").tolist() == ["2025-01-03"]

def test_load_csv_saved_in_cp1252(write_csv):
    """
    Excel on Windows saves plain CSV files in cp1252, not UTF-8.
    """

    dataframe = DataLoader.load_csv(write_csv("Città;Prodotto\nMilano;Caffè\n", encoding="cp1252"))

    assert list(dataframe.columns) == ["Città", "Prodotto"]
    assert dataframe["Prodotto"].tolist() == ["Caffè"]

def test_load_csv_with_tab_separator(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Product\tRevenue\nLaptop\t1500\n"))

    assert dataframe["Revenue"].tolist() == [1500]

@pytest.mark.parametrize("separator", [",", ";"])
def test_load_csv_keeps_names_like_na(write_csv, separator):
    """
    "NA" (North America) and "None" are real names, not missing values.
    """

    dataframe = DataLoader.load_csv(write_csv(
        separator.join(["Product", "Region"]) + "\n"
        + separator.join(["None", "NA"]) + "\n"
    ))

    assert dataframe["Product"].tolist() == ["None"]
    assert dataframe["Region"].tolist() == ["NA"]

def test_currency_and_percent_values_are_numbers(write_csv):
    """
    Excel saves numbers as they are displayed, with symbols.
    """

    dataframe = DataLoader.load_csv(write_csv(
        "Product;Price;Discount\n"
        "A;€ 1.500,00;12%\n"
        "B;250,50\u00a0€;5,5%\n"
    ))

    assert dataframe["Price"].tolist() == [1500, 250.5]
    assert dataframe["Discount"].tolist() == [12, 5.5]

def test_english_thousands_separator(write_csv):
    dataframe = DataLoader.load_csv(write_csv('Product,Revenue\nA,"$1,500.50"\nB,200\n'))

    assert dataframe["Revenue"].tolist() == [1500.5, 200]

def test_phone_numbers_stay_text(write_csv):
    dataframe = DataLoader.load_csv(write_csv("Name,Phone\nAnna,+39 333 1234567\nLuca,+39 347 7654321\n"))

    assert dataframe["Phone"].tolist() == ["+39 333 1234567", "+39 347 7654321"]

def test_dates_with_different_utc_offsets(write_csv):
    """
    Daylight saving time mixes +01:00 and +02:00: the time is kept as written.
    """

    dataframe = DataLoader.load_csv(write_csv(
        "Date,Revenue\n"
        "2025-01-03T10:00:00+01:00,10\n"
        "2025-07-03T10:00:00+02:00,20\n"
    ))

    assert dataframe["Date"].dt.strftime("%Y-%m-%d %H:%M").tolist() == ["2025-01-03 10:00", "2025-07-03 10:00"]

