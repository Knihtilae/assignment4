"""Front end for Assignment 4 (Streamlit).
Written with the help of an AI assistant (Claude).

Run:  py -m streamlit run app.py
"""

import pandas as pd
import streamlit as st

import assignment4 as db

st.set_page_config(page_title="Assignment 4 – SQL + NoSQL", layout="wide")
st.title("Sales transactions – SQL (SQLite) + NoSQL (TinyDB)")

# ---------------------------------------------------------------- sidebar: data
with st.sidebar:
    st.header("Data")
    if st.button("Load CSV into databases"):
        with st.spinner("Loading..."):
            loaded, duplicates = db.initialize_dbs()
        st.success(f"{loaded} transactions loaded ({duplicates} duplicate rows removed).")

    amounts = db.counts()
    if amounts:
        st.metric("SQL (SQLite)", amounts[0])
        st.metric("NoSQL (TinyDB)", amounts[1])
        st.caption("1/3 only in SQL, 1/3 only in NoSQL, 1/3 in both.")
    else:
        st.info("Databases are empty. Press the button to load the CSV.")

if not amounts:
    st.stop()

search_tab, modify_tab = st.tabs(["Search", "Modify"])

# ---------------------------------------------------------------- search
with search_tab:
    c1, c2, c3 = st.columns([1, 1, 2])
    database = c1.radio("Database", ["All", db.SQL, db.NOSQL])
    column = c2.selectbox("Column", db.COLUMNS, index=db.COLUMNS.index("Customer_Name"))
    value = c3.text_input("Value (empty = all rows)")
    try:
        rows = db.search(database, column, value)
        st.write(f"**{len(rows)}** transactions found")
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True)
    except ValueError:
        st.error(f"{column} is a number column – give a number.")

# ---------------------------------------------------------------- modify
with modify_tab:
    tid = st.text_input("Transaction_ID", "T02011617")
    pg_copy, mongo_copy = db.get_copies(tid.strip())
    if pg_copy and mongo_copy:
        st.write("Location: **Both** – SQL is the primary copy, NoSQL the replica.")
    elif pg_copy:
        st.write("Location: **SQL (SQLite)**")
    elif mongo_copy:
        st.write("Location: **NoSQL (TinyDB)**")
    else:
        st.warning("Transaction not found.")

    if pg_copy or mongo_copy:
        changeable = [c for c in db.COLUMNS if c != "Transaction_ID"]
        m_column = st.selectbox("Column to change", changeable, index=changeable.index("City"))
        current = (pg_copy or mongo_copy)[m_column]
        with st.form("modify", clear_on_submit=True):
            new_value = st.text_input(f"New value (now: {current})")
            if st.form_submit_button("Save"):
                if not new_value.strip():
                    st.error("Give a new value.")
                else:
                    try:
                        st.session_state["message"] = db.modify(tid.strip(), m_column, new_value)
                        st.rerun()
                    except ValueError:
                        st.error(f"{m_column} is a number column – give a number.")

        if "message" in st.session_state:
            st.success(st.session_state.pop("message"))

        # show both copies side by side so replication can be checked
        st.subheader("Stored copies")
        pg_copy, mongo_copy = db.get_copies(tid.strip())
        table = pd.DataFrame({"Column": db.COLUMNS,
                              "SQL (SQLite)": [str(pg_copy[c]) if pg_copy else "–" for c in db.COLUMNS],
                              "NoSQL (TinyDB)": [str(mongo_copy[c]) if mongo_copy else "–" for c in db.COLUMNS]})
        st.dataframe(table, hide_index=True, height=600)
