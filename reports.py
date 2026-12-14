"""Menu 4: Reporting - the five required reports."""
import streamlit as st

from db import run_query
from ui import show_table

R1 = """
SELECT d.Category,
       DATE_FORMAT(e.TimeStamp, '%Y-%m') AS Month,
       COUNT(*)                          AS TotalEvents
FROM EVENT e
JOIN DEVICE d ON d.DID = e.DID
GROUP BY d.Category, DATE_FORMAT(e.TimeStamp, '%Y-%m')
ORDER BY Month, d.Category"""

R2 = """
SELECT ROUND(AVG(cnt), 2) AS AvgReadingsPerDevice
FROM (SELECT d.DID, COUNT(r.ReadID) AS cnt
      FROM DEVICE d
      LEFT JOIN READING r ON r.DID = d.DID
      GROUP BY d.DID) AS per_device"""

R2_DETAIL = """
SELECT d.DID, d.DevName, d.Category, COUNT(r.ReadID) AS Readings
FROM DEVICE d
LEFT JOIN READING r ON r.DID = d.DID
GROUP BY d.DID, d.DevName, d.Category
ORDER BY Readings DESC, d.DID"""

R3 = """
SELECT d.DID, d.DevName, d.Category, COUNT(*) AS EventCount
FROM DEVICE d
JOIN EVENT e ON e.DID = d.DID
GROUP BY d.DID, d.DevName, d.Category
ORDER BY EventCount DESC, d.DID
LIMIT 10"""

R4 = """
SELECT c.CID, c.Name,
       COUNT(h.HID) AS Hubs,
       SUM(p.Cost)  AS MonthlyCost
FROM CUSTOMER c
JOIN HUB  h ON h.CID = c.CID
JOIN PLAN p ON p.PID = h.PID
GROUP BY c.CID, c.Name
ORDER BY MonthlyCost DESC, c.CID
LIMIT %s"""

R5 = """
SELECT c.CID, c.Name, COUNT(r.RID) AS NumRules
FROM CUSTOMER c
LEFT JOIN HUB  h ON h.CID = c.CID
LEFT JOIN RULE r ON r.HID = h.HID
GROUP BY c.CID, c.Name
ORDER BY NumRules DESC, c.CID"""


def _sql(query):
    with st.expander("SQL used"):
        st.code(query.strip(), language="sql")


def render():
    tabs = st.tabs(["Events per category per month", "Avg readings per device", "Top 10 devices by events",
                    "Highest monthly cost", "Rules per customer"])

    with tabs[0]:
        st.subheader("Total number of events per device category per month")
        df = run_query(R1)
        if not df.empty:
            chart = df.pivot(index="Month", columns="Category", values="TotalEvents").fillna(0)
            st.bar_chart(chart.astype(int))
        show_table(df)
        _sql(R1)

    with tabs[1]:
        st.subheader("Average number of readings per device")
        avg = run_query(R2).iloc[0, 0]
        st.metric("Average readings per device", f"{float(avg or 0):.2f}")
        st.caption("Devices with no readings count as 0.")
        with st.expander("Readings per device"):
            show_table(run_query(R2_DETAIL))
        _sql(R2)

    with tabs[2]:
        st.subheader("Top 10 devices generating the most events")
        df = run_query(R3)
        show_table(df)
        if not df.empty:
            st.bar_chart(df.assign(Device=df.DevName + " (" + df.DID.astype(str) + ")")
                         .set_index("Device")["EventCount"], horizontal=True)
        _sql(R3)

    with tabs[3]:
        st.subheader("Customers with the highest monthly cost")
        n = st.slider("How many customers", 1, 15, 5, key="r4_n")
        df = run_query(R4, (n,))
        show_table(df)
        st.caption("Monthly cost = sum of the plan cost over all of the customer's hubs.")
        _sql(R4)

    with tabs[4]:
        st.subheader("Number of automation rules per customer")
        show_table(run_query(R5))
        st.caption("Customers with no rules are included with 0.")
        _sql(R5)
