
import sqlite3


def create_company(connection: sqlite3.Connection, company_data: dict):
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO companies (
            company_name,
            website,
            industry,
            business_model,
            city,
            country,
            company_size
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        company_data["company_name"],
        company_data.get("website"),
        company_data.get("industry"),
        company_data.get("business_model"),
        company_data.get("city"),
        company_data.get("country"),
        company_data.get("company_size")
    ))

    connection.commit()

    company_id = cursor.lastrowid

    return get_company_by_id(connection, company_id)


def get_company_by_id(connection: sqlite3.Connection, company_id: int):
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM companies
        WHERE id = ?
    """, (company_id,))

    company = cursor.fetchone()

    if company is None:
        return None

    return dict(company)


def get_all_companies(connection: sqlite3.Connection):
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM companies
        ORDER BY created_at DESC
    """)

    companies = cursor.fetchall()

    return [dict(company) for company in companies]


def search_companies(connection: sqlite3.Connection, search_term: str):
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM companies
        WHERE company_name LIKE ?
        ORDER BY company_name
    """, (f"%{search_term}%",))

    companies = cursor.fetchall()

    return [dict(company) for company in companies]
