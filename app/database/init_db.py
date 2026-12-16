
from pathlib import Path

from app.database.connection import get_connection
from app.database.migrations import (
    migrate_validation_attempts,
    migrate_research_review_decisions,
    migrate_research_dimensions,
)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def init_db():
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    connection = get_connection()

    try:
        connection.executescript(schema)

        migrate_validation_attempts(connection)
        migrate_research_review_decisions(connection)
        migrate_research_dimensions(connection)

        print("Database initialized and migrations applied successfully!")

    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
