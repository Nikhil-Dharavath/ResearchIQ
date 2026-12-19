from app.database.connection import get_connection

def get_db():
    connection = None

    try:
        connection = get_connection()
        yield connection
    finally:
        if connection is not None:
            connection.close()