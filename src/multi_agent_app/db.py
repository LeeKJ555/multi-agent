import sqlite3
from pathlib import Path
import os
import time

import requests
from langchain_community.utilities.sql_database import SQLDatabase
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


CHINOOK_SQL_URL = (
    "https://raw.githubusercontent.com/lerocha/chinook-database/"
    "master/ChinookDatabase/DataSources/Chinook_Sqlite.sql"
)
CHINOOK_SQL_URL_MAIN = (
    "https://raw.githubusercontent.com/lerocha/chinook-database/"
    "main/ChinookDatabase/DataSources/Chinook_Sqlite.sql"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CACHED_CHINOOK_SQL_PATH = DATA_DIR / "Chinook_Sqlite.sql"


def _minimal_chinook_sql() -> str:
    # Fallback dataset keeps the app runnable when external download is unavailable.
    return """
BEGIN TRANSACTION;

CREATE TABLE IF NOT EXISTS Artist (
    ArtistId INTEGER PRIMARY KEY,
    Name NVARCHAR(120)
);

CREATE TABLE IF NOT EXISTS Album (
    AlbumId INTEGER PRIMARY KEY,
    Title NVARCHAR(160),
    ArtistId INTEGER
);

CREATE TABLE IF NOT EXISTS Genre (
    GenreId INTEGER PRIMARY KEY,
    Name NVARCHAR(120)
);

CREATE TABLE IF NOT EXISTS Track (
    TrackId INTEGER PRIMARY KEY,
    Name NVARCHAR(200),
    AlbumId INTEGER,
    GenreId INTEGER
);

CREATE TABLE IF NOT EXISTS Employee (
    EmployeeId INTEGER PRIMARY KEY,
    FirstName NVARCHAR(40),
    LastName NVARCHAR(40),
    Title NVARCHAR(60),
    Email NVARCHAR(60)
);

CREATE TABLE IF NOT EXISTS Customer (
    CustomerId INTEGER PRIMARY KEY,
    FirstName NVARCHAR(40),
    LastName NVARCHAR(40),
    Phone NVARCHAR(24),
    Email NVARCHAR(60),
    SupportRepId INTEGER
);

CREATE TABLE IF NOT EXISTS Invoice (
    InvoiceId INTEGER PRIMARY KEY,
    CustomerId INTEGER,
    InvoiceDate DATETIME,
    BillingAddress NVARCHAR(70),
    BillingCity NVARCHAR(40),
    BillingState NVARCHAR(40),
    BillingCountry NVARCHAR(40),
    BillingPostalCode NVARCHAR(10),
    Total NUMERIC(10,2)
);

CREATE TABLE IF NOT EXISTS InvoiceLine (
    InvoiceLineId INTEGER PRIMARY KEY,
    InvoiceId INTEGER,
    TrackId INTEGER,
    UnitPrice NUMERIC(10,2),
    Quantity INTEGER
);

DELETE FROM Artist;
DELETE FROM Album;
DELETE FROM Genre;
DELETE FROM Track;
DELETE FROM Employee;
DELETE FROM Customer;
DELETE FROM Invoice;
DELETE FROM InvoiceLine;

INSERT INTO Artist (ArtistId, Name) VALUES
  (1, 'U2'),
  (2, 'The Rolling Stones'),
  (3, 'Pink Floyd');

INSERT INTO Album (AlbumId, Title, ArtistId) VALUES
  (1, 'The Joshua Tree', 1),
  (2, 'Achtung Baby', 1),
  (3, 'Let It Bleed', 2),
  (4, 'Wish You Were Here', 3);

INSERT INTO Genre (GenreId, Name) VALUES
  (1, 'Rock'),
  (2, 'Alternative');

INSERT INTO Track (TrackId, Name, AlbumId, GenreId) VALUES
  (1, 'With or Without You', 1, 1),
  (2, 'Where the Streets Have No Name', 1, 1),
  (3, 'One', 2, 2),
  (4, 'Gimme Shelter', 3, 1),
  (5, 'Wish You Were Here', 4, 1);

INSERT INTO Employee (EmployeeId, FirstName, LastName, Title, Email) VALUES
  (3, 'Jane', 'Peacock', 'Sales Support Agent', 'jane@chinook.com');

INSERT INTO Customer (CustomerId, FirstName, LastName, Phone, Email, SupportRepId) VALUES
  (1, 'Luis', 'Rojas', '+55 (12) 3923-5555', 'luis@example.com', 3),
  (10, 'Aaron', 'Mitchell', '+1 (204) 452-6452', 'aaron.mitchell@example.com', 3);

INSERT INTO Invoice (
  InvoiceId, CustomerId, InvoiceDate, BillingAddress, BillingCity,
  BillingState, BillingCountry, BillingPostalCode, Total
) VALUES
  (1001, 10, '2025-08-12 00:00:00', 'Rua Dr. Falcao Filho, 155', 'Sao Paulo', 'SP', 'Brazil', '01007-010', 13.86),
  (1002, 10, '2025-07-02 00:00:00', 'Rua Dr. Falcao Filho, 155', 'Sao Paulo', 'SP', 'Brazil', '01007-010', 1.98),
  (1003, 10, '2024-01-09 00:00:00', 'Rua Dr. Falcao Filho, 155', 'Sao Paulo', 'SP', 'Brazil', '01007-010', 0.99),
  (1004, 1,  '2025-06-15 00:00:00', 'Av. Paulista, 1000', 'Sao Paulo', 'SP', 'Brazil', '01310-100', 7.92);

INSERT INTO InvoiceLine (InvoiceLineId, InvoiceId, TrackId, UnitPrice, Quantity) VALUES
  (1, 1001, 1, 0.99, 14),
  (2, 1002, 2, 0.99, 2),
  (3, 1003, 3, 0.99, 1),
  (4, 1004, 4, 0.99, 8);

COMMIT;
"""


def _download_and_cache_chinook_sql() -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    last_error = None
    urls = [CHINOOK_SQL_URL, CHINOOK_SQL_URL_MAIN]
    timeouts = [15, 30, 60]

    for url in urls:
        for timeout_seconds in timeouts:
            try:
                response = requests.get(url, timeout=timeout_seconds)
                response.raise_for_status()
                CACHED_CHINOOK_SQL_PATH.write_text(response.text, encoding="utf-8")
                return response.text
            except requests.RequestException as exc:
                last_error = exc
                time.sleep(1)

    raise RuntimeError("Failed to download Chinook SQL script") from last_error


def _load_chinook_sql_script() -> str:
    env_sql_path = os.getenv("CHINOOK_SQL_PATH")
    if env_sql_path:
        custom_path = Path(env_sql_path).expanduser().resolve()
        if custom_path.exists():
            return custom_path.read_text(encoding="utf-8")

    if CACHED_CHINOOK_SQL_PATH.exists():
        return CACHED_CHINOOK_SQL_PATH.read_text(encoding="utf-8")

    return _download_and_cache_chinook_sql()


def get_engine_for_chinook_db():
    sql_script = None
    try:
        sql_script = _load_chinook_sql_script()
    except Exception:
        sql_script = _minimal_chinook_sql()

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.executescript(sql_script)

    return create_engine(
        "sqlite://",
        creator=lambda: connection,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )


def get_db() -> SQLDatabase:
    return SQLDatabase(get_engine_for_chinook_db())
