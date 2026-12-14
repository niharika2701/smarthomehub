"""Menu 3: Customer & Subscription Management.

Following the professor's schema, a subscription is the PID on each HUB
(SUBSCRIBES: PLAN 1:N HUB, every hub has exactly one plan). A customer's
monthly cost is the sum of the plan cost over all of their hubs.
Customer status is derived from the data (there is no status attribute in the schema).
"""
from datetime import date

import streamlit as st

from db import run_query, run_change
from ui import show_table, pick, done, db_error

# ----------------------------------------------------------------- SQL


def list_customers(search=""):
    if search:
        like = f"%{search}%"
        return run_query("""SELECT CID, Name, Address, Email FROM CUSTOMER
                            WHERE Name LIKE %s OR Email LIKE %s OR Address LIKE %s ORDER BY CID""",
                         (like, like, like))
    return run_query("SELECT CID, Name, Address, Email FROM CUSTOMER ORDER BY CID")


def add_customer(name, address, email):
    return run_change("INSERT INTO CUSTOMER (Name, Address, Email) VALUES (%s, %s, %s)", (name, address, email))


def update_customer(cid, name, address, email):
    run_change("UPDATE CUSTOMER SET Name = %s, Address = %s, Email = %s WHERE CID = %s", (name, address, email, cid))


def customer_dependents(cid):
    return run_query("""
        SELECT (SELECT COUNT(*) FROM HUB WHERE CID = %s) AS Hubs,
               (SELECT COUNT(*) FROM DEVICE d JOIN HUB h ON h.HID = d.HID WHERE h.CID = %s) AS Devices,
               (SELECT COUNT(*) FROM RULE r   JOIN HUB h ON h.HID = r.HID WHERE h.CID = %s) AS Rules""",
                     (cid, cid, cid)).iloc[0]


def delete_customer(cid):
    return run_change("DELETE FROM CUSTOMER WHERE CID = %s", (cid,))  # hubs, devices, rules... cascade


STATUS_SQL = """
    SELECT c.CID, c.Name, c.Email,
           COUNT(DISTINCT h.HID) AS Hubs,
           COUNT(DISTINCT d.DID) AS Devices,
           COUNT(DISTINCT CASE WHEN d.Status = 'Online'  THEN d.DID END) AS Online,
           COUNT(DISTINCT CASE WHEN d.Status = 'Offline' THEN d.DID END) AS Offline,
           COUNT(DISTINCT r.RID) AS Rules,
           COALESCE((SELECT SUM(p.Cost) FROM HUB h2 JOIN PLAN p ON p.PID = h2.PID
                     WHERE h2.CID = c.CID), 0) AS MonthlyCost,
           CASE
             WHEN COUNT(DISTINCT h.HID) = 0 THEN 'Inactive - no subscribed hubs'
             WHEN COUNT(DISTINCT CASE WHEN d.Status = 'Offline' THEN d.DID END) > 0
                  THEN 'Active - some devices offline'
             ELSE 'Active'
           END AS Status
    FROM CUSTOMER c
    LEFT JOIN HUB h    ON h.CID = c.CID
    LEFT JOIN DEVICE d ON d.HID = h.HID
    LEFT JOIN RULE r   ON r.HID = h.HID
"""


def customer_status(cid=None):
    if cid:
        return run_query(STATUS_SQL + " WHERE c.CID = %s GROUP BY c.CID, c.Name, c.Email", (cid,))
    return run_query(STATUS_SQL + " GROUP BY c.CID, c.Name, c.Email ORDER BY c.CID")


def customer_hubs(cid):
    return run_query("""
        SELECT h.HID, h.Location, h.Date AS Installed, p.PID, p.PName AS Plan, p.Cost AS MonthlyCost,
               (SELECT COUNT(*) FROM DEVICE d WHERE d.HID = h.HID) AS Devices,
               (SELECT COUNT(*) FROM DEVICE d WHERE d.HID = h.HID AND d.Status = 'Offline') AS Offline,
               (SELECT COUNT(*) FROM RULE r   WHERE r.HID = h.HID) AS Rules
        FROM HUB h JOIN PLAN p ON p.PID = h.PID
        WHERE h.CID = %s ORDER BY h.HID""", (cid,))


def plans():
    return run_query("""SELECT p.PID, p.PName, p.Cost, COUNT(h.HID) AS HubsSubscribed
                        FROM PLAN p LEFT JOIN HUB h ON h.PID = p.PID
                        GROUP BY p.PID, p.PName, p.Cost ORDER BY p.Cost""")


def change_plan(hid, pid):
    run_change("UPDATE HUB SET PID = %s WHERE HID = %s", (pid, hid))


def subscribe_hub(cid, location, install_date, pid):
    return run_change("INSERT INTO HUB (Location, Date, PID, CID) VALUES (%s, %s, %s, %s)",
                      (location, install_date, pid, cid))


def hub_dependents(hid):
    return run_query("""SELECT (SELECT COUNT(*) FROM DEVICE WHERE HID = %s) AS Devices,
                               (SELECT COUNT(*) FROM RULE   WHERE HID = %s) AS Rules""", (hid, hid)).iloc[0]


def cancel_hub(hid):
    return run_change("DELETE FROM HUB WHERE HID = %s", (hid,))

# ----------------------------------------------------------------- UI


def _cust_label(r):
    return f"{r['CID']} - {r['Name']} ({r['Email']})"


def _try(fn, msg):
    try:
        fn()
        done(msg)
    except Exception as e:
        db_error(e)


def render():
    tabs = st.tabs(["Query customers", "Add", "Update", "Remove", "Customer status", "Subscriptions"])

    with tabs[0]:
        st.subheader("Query customers")
        search = st.text_input("Search name, email or address", key="qc_search")
        df = list_customers(search)
        st.caption(f"{len(df)} customer(s)")
        show_table(df)

    with tabs[1]:
        st.subheader("Add a customer")
        with st.form("add_customer", clear_on_submit=True):
            name = st.text_input("Name")
            address = st.text_input("Address")
            email = st.text_input("Email", help="Must be unique - it is a secondary key.")
            if st.form_submit_button("Add customer", type="primary"):
                if not name.strip() or not email.strip():
                    st.warning("Name and email are required.")
                else:
                    _try(lambda: add_customer(name.strip(), address.strip(), email.strip()),
                         f"Customer '{name}' added.")

    with tabs[2]:
        st.subheader("Update a customer")
        cid = pick("Customer", list_customers(), "CID", _cust_label, key="uc_pick")
        if cid:
            c = list_customers().set_index("CID").loc[cid]
            name = st.text_input("Name", c.Name, key=f"uc_name_{cid}")
            address = st.text_input("Address", c.Address or "", key=f"uc_addr_{cid}")
            email = st.text_input("Email", c.Email, key=f"uc_email_{cid}")
            if st.button("Save changes", type="primary", key="uc_btn"):
                _try(lambda: update_customer(cid, name.strip(), address.strip(), email.strip()),
                     f"Customer {cid} updated.")

    with tabs[3]:
        st.subheader("Remove a customer")
        cid = pick("Customer", list_customers(), "CID", _cust_label, key="rc_pick_c")
        if cid:
            dep = customer_dependents(cid)
            st.warning(f"Removing customer {cid} also deletes their {dep.Hubs} hub(s), {dep.Devices} device(s) "
                       f"and {dep.Rules} rule(s), plus those devices' readings and events.")
            sure = st.checkbox("Yes, remove this customer", key=f"rc_ok_{cid}")
            if st.button("Remove customer", disabled=not sure, key="rc_btn"):
                _try(lambda: delete_customer(cid), f"Customer {cid} removed.")

    with tabs[4]:
        st.subheader("Customer status")
        overview = customer_status()
        cid = pick("Customer", overview, "CID", _cust_label, key="cs_pick", allow_none=True,
                   none_label="All customers (overview)")
        if cid is None:
            show_table(overview)
        else:
            s = customer_status(cid).iloc[0]
            st.markdown(f"### {s.Name}")
            st.markdown(f"**Status:** {s.Status}")
            m = st.columns(5)
            m[0].metric("Hubs", int(s.Hubs))
            m[1].metric("Devices online", int(s.Online))
            m[2].metric("Devices offline", int(s.Offline))
            m[3].metric("Rules", int(s.Rules))
            m[4].metric("Monthly cost", f"${float(s.MonthlyCost):.2f}")
            st.markdown("**Hubs and their plans**")
            show_table(customer_hubs(cid), "This customer has no hubs yet.")

    with tabs[5]:
        st.subheader("Subscriptions to service plans")
        st.markdown("**Service plans**")
        show_table(plans())
        all_plans = plans()
        plan_text = lambda r: f"{r['PName']} (${float(r['Cost']):.2f}/month)"
        cid = pick("Customer", list_customers(), "CID", _cust_label, key="sub_pick")
        if cid:
            hubs = customer_hubs(cid)
            st.markdown("**This customer's hubs and plans**")
            show_table(hubs, "No hubs yet - subscribe one below.")
            st.caption(f"Monthly cost: ${float(hubs.MonthlyCost.sum()) if not hubs.empty else 0:.2f}")

            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown("##### Change a hub's plan")
                if not hubs.empty:
                    hid = pick("Hub", hubs, "HID", lambda r: f"{r['HID']} - {r['Location']} ({r['Plan']})", key=f"cp_hub_{cid}")
                    pid = pick("New plan", all_plans, "PID", plan_text, key=f"cp_plan_{cid}")
                    if st.button("Change plan", key="cp_btn"):
                        _try(lambda: change_plan(hid, pid), f"Hub {hid} moved to plan {pid}.")
            with c2:
                st.markdown("##### Subscribe a new hub")
                loc = st.text_input("Hub location", placeholder="e.g. Garage", key=f"sh_loc_{cid}")
                d = st.date_input("Installation date", date.today(), key=f"sh_date_{cid}")
                pid = pick("Plan", all_plans, "PID", plan_text, key=f"sh_plan_{cid}")
                if st.button("Subscribe hub", key="sh_btn"):
                    if loc.strip():
                        _try(lambda: subscribe_hub(cid, loc.strip(), d, pid), f"New hub subscribed for customer {cid}.")
                    else:
                        st.warning("Enter a location.")
            with c3:
                st.markdown("##### Cancel a subscription")
                if not hubs.empty:
                    hid = pick("Hub", hubs, "HID", lambda r: f"{r['HID']} - {r['Location']} ({r['Plan']})", key=f"cx_hub_{cid}")
                    dep = hub_dependents(hid)
                    st.caption(f"Removes the hub with its {dep.Devices} device(s) and {dep.Rules} rule(s).")
                    sure = st.checkbox("Yes, cancel", key=f"cx_ok_{hid}")
                    if st.button("Cancel subscription", disabled=not sure, key="cx_btn"):
                        _try(lambda: cancel_hub(hid), f"Hub {hid} cancelled.")
