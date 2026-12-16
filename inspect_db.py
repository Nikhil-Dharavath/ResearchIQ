import sqlite3
from app.database.connection import DB_PATH

connection = sqlite3.connect(DB_PATH)
connection.row_factory = sqlite3.Row

print("\nVALIDATION ATTEMPTS")

for row in connection.execute("""
    SELECT *
    FROM validation_attempts
    ORDER BY id
"""):
    print(dict(row))

print("\nVALIDATION RESULTS")

for row in connection.execute("""
    SELECT
        id,
        candidate_id,
        attempt_id,
        validation_type,
        status,
        validated_at
    FROM candidate_validation_results
    ORDER BY id
"""):
    print(dict(row))

print("\nVERIFICATION COUNTS")

print("Attempts:", connection.execute(
    "SELECT COUNT(*) FROM validation_attempts"
).fetchone()[0])

print("Total results:", connection.execute(
    "SELECT COUNT(*) FROM candidate_validation_results"
).fetchone()[0])

print("Unlinked results:", connection.execute(
    "SELECT COUNT(*) FROM candidate_validation_results WHERE attempt_id IS NULL"
).fetchone()[0])

connection.close()