"""Create a program that uses a NoSQL and an SQL database.
Add the attached CSV file as data to your databases so that
1/3 exists in the NoSQL database,
1/3 exists in the SQL database and
1/3 exists in both.
Implement a front where
a user can search for all data that exists in the databases and individually each database.
Allow the user to modify the data and implement a replication protocol in your system.

Written with the help of an AI assistant (Claude).

This file contains the database logic. The front end is app.py (Streamlit).

SQL   = SQLite (relational database, file sql_data.db)
NoSQL = TinyDB (document database, JSON documents, file nosql_data.json)

Replication protocol: eager primary copy.
For a record that exists in both databases, SQLite holds the primary copy
and TinyDB the replica. An update is written to SQLite inside a transaction,
then to TinyDB. SQLite commits only if the TinyDB write succeeded; otherwise
it rolls back, so the two copies are always identical.
"""

import csv
import os
import sqlite3

from tinydb import Query, TinyDB

FOLDER = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(FOLDER, "Sales_transactions_2022_2025.csv")
SQL_FILE = os.path.join(FOLDER, "sql_data.db")
NOSQL_FILE = os.path.join(FOLDER, "nosql_data.json")

# Database connections
sql_db = sqlite3.connect(SQL_FILE, check_same_thread=False)
sql_cursor = sql_db.cursor()
nosql_db = TinyDB(NOSQL_FILE)
transactions = nosql_db.table("transactions")

# Column types from sales_data_dictionary.csv (all other columns are text)
INTEGER = ["Customer_Age", "Quantity", "Delivery_Days", "Inventory_Level", "Order_Year"]
DECIMAL = ["Unit_Price", "Discount_Percentage", "Sales_Amount", "Cost_Amount", "Profit", "Customer_Rating"]
SQL_TYPES = {**{c: "INTEGER" for c in INTEGER}, **{c: "REAL" for c in DECIMAL}}

with open(CSV_FILE, mode='r', newline='', encoding='utf-8') as f:
    COLUMNS = next(csv.reader(f))

SQL, NOSQL, BOTH = "SQL (SQLite)", "NoSQL (TinyDB)", "Both"


def convert(column, value):
    """Text from the CSV or the user -> correct type. Empty -> None.
    Raises ValueError if a number column gets text."""
    if value is None or str(value).strip() == "":
        return None
    value = str(value).strip()
    if column in INTEGER:
        return int(float(value))
    if column in DECIMAL:
        return float(value)
    return value


# ---------------------------------------------------------------- load data
def initialize_dbs():
    with open(CSV_FILE, mode='r', newline='', encoding='utf-8') as csvfile:
        data = list(csv.DictReader(csvfile))

    # the CSV contains some exact duplicate rows -> keep the first one
    rows, seen = [], set()
    for row in data:
        if row["Transaction_ID"] not in seen:
            seen.add(row["Transaction_ID"])
            rows.append({c: convert(c, row[c]) for c in COLUMNS})

    # SQL: create the table
    columns_sql = ", ".join(f"{c} {SQL_TYPES.get(c, 'TEXT')}" for c in COLUMNS)
    sql_cursor.execute("DROP TABLE IF EXISTS transactions")
    sql_cursor.execute(f"CREATE TABLE transactions ({columns_sql}, PRIMARY KEY (Transaction_ID))")
    transactions.truncate()

    # split: 1/3 SQL, 1/3 NoSQL, 1/3 both
    sql_rows, nosql_docs = [], []
    for i, row in enumerate(rows):
        if i % 3 == 0:                      # SQL only
            sql_rows.append(row)
        elif i % 3 == 1:                    # NoSQL only
            nosql_docs.append(dict(row))
        else:                               # both
            sql_rows.append(row)
            nosql_docs.append(dict(row))

    placeholders = ", ".join(["?"] * len(COLUMNS))
    sql_cursor.executemany(f"INSERT INTO transactions VALUES ({placeholders})",
                           [[row[c] for c in COLUMNS] for row in sql_rows])
    sql_db.commit()
    transactions.insert_multiple(nosql_docs)
    return len(rows), len(data) - len(rows)


def counts():
    """Number of transactions in each database (None if not loaded yet)."""
    try:
        sql_cursor.execute("SELECT count(*) FROM transactions")
    except sqlite3.OperationalError:
        return None
    return sql_cursor.fetchone()[0], len(transactions)


# ---------------------------------------------------------------- search
def search_sql(column, value):
    if not value:
        sql_cursor.execute("SELECT * FROM transactions ORDER BY Transaction_ID")
    elif column in INTEGER + DECIMAL:
        sql_cursor.execute(f"SELECT * FROM transactions WHERE {column} = ? ORDER BY Transaction_ID",
                           (convert(column, value),))
    else:   # text: case-insensitive "contains"
        sql_cursor.execute(f"SELECT * FROM transactions WHERE {column} LIKE ? ORDER BY Transaction_ID",
                           (f"%{value}%",))
    return [dict(zip(COLUMNS, row)) for row in sql_cursor.fetchall()]


def search_nosql(column, value):
    if not value:
        result = transactions.all()
    elif column in INTEGER + DECIMAL:
        result = transactions.search(Query()[column] == convert(column, value))
    else:   # text: case-insensitive "contains"
        word = value.lower()
        result = transactions.search(Query()[column].test(lambda v: v is not None and word in str(v).lower()))
    return sorted([dict(d) for d in result], key=lambda d: d["Transaction_ID"])


def search(database, column, value):
    """database: 'All', SQL or NOSQL. Every row gets a 'Location' field."""
    if database == SQL:
        return [{"Location": SQL} | r for r in search_sql(column, value)]
    if database == NOSQL:
        return [{"Location": NOSQL} | r for r in search_nosql(column, value)]

    sql = {r["Transaction_ID"]: r for r in search_sql(column, value)}
    nosql = {r["Transaction_ID"]: r for r in search_nosql(column, value)}
    rows = []
    for tid in sorted(set(sql) | set(nosql)):
        if tid in sql and tid in nosql:
            rows.append({"Location": BOTH} | sql[tid])      # primary copy is shown
        elif tid in sql:
            rows.append({"Location": SQL} | sql[tid])
        else:
            rows.append({"Location": NOSQL} | nosql[tid])
    return rows


# ---------------------------------------------------------------- modify + replication
def get_copies(tid):
    """Returns (SQL copy or None, NoSQL copy or None)."""
    if not tid:
        return None, None
    sql_cursor.execute("SELECT * FROM transactions WHERE Transaction_ID = ?", (tid,))
    row = sql_cursor.fetchone()
    sql_copy = dict(zip(COLUMNS, row)) if row else None
    doc = transactions.get(Query().Transaction_ID == tid)
    return sql_copy, (dict(doc) if doc else None)


def update_sql(tid, column, value):
    """Changes the row but does NOT commit (the caller decides)."""
    sql_cursor.execute(f"UPDATE transactions SET {column} = ? WHERE Transaction_ID = ?", (value, tid))


def update_nosql(tid, column, value):
    transactions.update({column: value}, Query().Transaction_ID == tid)


def modify(tid, column, new_value):
    """Update one column of a transaction. Returns a message for the user."""
    sql_copy, nosql_copy = get_copies(tid)
    if sql_copy is None and nosql_copy is None:
        return "Transaction not found."
    value = convert(column, new_value)      # may raise ValueError

    if sql_copy and nosql_copy:
        # Replication protocol (eager primary copy):
        # 1) primary copy in SQL, 2) replica in NoSQL, 3) commit only if both succeeded
        try:
            update_sql(tid, column, value)
            update_nosql(tid, column, value)
            sql_db.commit()
            return "Updated in SQL (primary copy) and replicated to NoSQL."
        except Exception as error:
            sql_db.rollback()
            return f"Update failed, nothing was changed: {error}"
    if sql_copy:
        update_sql(tid, column, value)
        sql_db.commit()
        return "Updated in SQL."
    update_nosql(tid, column, value)
    return "Updated in NoSQL."
