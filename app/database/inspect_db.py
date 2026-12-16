from app.database.connection import get_connection


def inspect_db():
    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """)

        tables = cursor.fetchall()

        print("Tables in Sales Agent database:")

        for table in tables:
            print("-", table["name"])

    finally:
        connection.close()


if __name__ == "__main__":
    inspect_db()