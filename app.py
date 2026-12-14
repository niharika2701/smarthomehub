"""
SmartHomeHub - CS631 Deliverable 3, Group 4
Start with:   streamlit run app.py
"""
import streamlit as st

import customers
import devices
import reports
import rules
from ui import show_flash

st.set_page_config(page_title="SmartHomeHub", page_icon="🏠", layout="wide")

MENUS = {
    "Device & Event Management": devices.render,
    "Rule & Automation Management": rules.render,
    "Customer & Subscription Management": customers.render,
    "Reporting": reports.render,
}

st.sidebar.title("SmartHomeHub")
st.sidebar.caption("CS631-001 · Group 4")
choice = st.sidebar.radio("Main menu", list(MENUS))

st.title(choice)
show_flash()
try:
    MENUS[choice]()
except Exception as e:  # e.g. MySQL not running or wrong password in db.py
    st.error(f"Could not reach the database: {e}")
    st.caption("Check that MySQL is running and that the password in db.py is correct.")
