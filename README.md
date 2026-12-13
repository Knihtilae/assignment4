# Assignment 4 – SQL + NoSQL with replication

A Python program with a Streamlit web front end. It stores sales transactions in an **SQL** database (SQLite) and a **NoSQL** database (TinyDB), lets the user search and modify the data, and replicates changes between the two databases.


**Demo video:** https://lut-my.sharepoint.com/:v:/g/personal/aku_knihtila_student_lut_fi/IQClrONVYGaeT5GBM4_q4Rp_ATikoK1XxnN5tNkNYNBFuYo?nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0&e=ffjW2C

## Files
- `app.py` – front end (Streamlit web page)
- `assignment4.py` – database logic: loading the CSV, search, modification and replication
- `Sales_transactions_2022_2025.csv` – data
- `requirements.txt` – Python packages

## Databases
- **SQL – SQLite** (relational): table `transactions` with typed columns (INTEGER, REAL, TEXT) and `Transaction_ID` as the primary key. Data file: `sql_data.db`.
- **NoSQL – TinyDB** (document database): each transaction is one JSON document. Data file: `nosql_data.json`.

Both data files are created in the project folder when the CSV is loaded.

## Data split
The CSV contains 18,045 rows. 45 of them are exact duplicates and are removed, which leaves 18,000 transactions:
- 1/3 (6,000) → SQL only
- 1/3 (6,000) → NoSQL only
- 1/3 (6,000) → both databases

## Front end
- **Sidebar:** load the CSV into the databases and show how many transactions each database holds.
- **Search tab:** choose *All*, *SQL* or *NoSQL*, a column and a value. The *Location* column shows where each transaction is stored.
- **Modify tab:** give a Transaction_ID, choose a column and give a new value. The SQL and NoSQL copies are shown side by side.

## Replication protocol: eager primary copy
For a transaction that exists in both databases, SQL holds the **primary copy** and NoSQL the **replica**. An update is written first to SQL (inside a transaction) and then to NoSQL. SQL commits only if the NoSQL update succeeds; otherwise it rolls back. This keeps the two copies identical at all times.

## How to run (Windows)
```
py -m pip install -r requirements.txt
py -m streamlit run app.py
```
The page opens in the browser. Press **Load CSV into databases** in the sidebar.
