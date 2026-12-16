
import sqlite3
from pathlib import Path


# Locate the project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Database location
DB_PATH = PROJECT_ROOT / "data" / "sales_agent.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)

    # Return database rows as dictionary-like objects
    connection.row_factory = sqlite3.Row

    # Enable foreign key enforcement
    connection.execute("PRAGMA foreign_keys = ON")

    return connection
