"""Menu 1: Device & Event Management."""
import pandas as pd
import streamlit as st

from db import run_query, run_change, transaction
from ui import show_table, pick, done, db_error

CATEGORIES = ["Camera", "Lock", "Thermostat", "Light", "Sensor", "Plug"]
SUBCLASS = {  # category -> (table, key column)   Option A mapping of the specialization
    "Camera": ("S_CAMERA", "SCID"),
    "Lock": ("S_LOCK", "SLID"),
    "Thermostat": ("THERMOSTAT", "THID"),
}

# ----------------------------------------------------------------- SQL

DEVICE_SQL = """
    SELECT d.DID, d.DevName, d.Category, d.Status, h.HID, h.Location AS Hub, c.Name AS Owner,
           cam.Resolution, cam.ViewField, l.LockType, l.BatteryLevel, t.MinTemp, t.MaxTemp
    FROM DEVICE d
    JOIN HUB h      ON h.HID = d.HID
    JOIN CUSTOMER c ON c.CID = h.CID
    LEFT JOIN S_CAMERA cam ON cam.SCID = d.DID
    LEFT JOIN S_LOCK   l   ON l.SLID   = d.DID
    LEFT JOIN THERMOSTAT t ON t.THID   = d.DID
"""


def list_devices(hid=None, category=None, status=None, name=""):
    where, params = [], []
    if hid:
        where.append("d.HID = %s"); params.append(hid)
    if category:
        where.append("d.Category = %s"); params.append(category)
    if status:
        where.append("d.Status = %s"); params.append(status)
    if name:
        where.append("d.DevName LIKE %s"); params.append(f"%{name}%")
    sql = DEVICE_SQL + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY d.DID"
    return run_query(sql, tuple(params))


def get_device(did):
    return run_query(DEVICE_SQL + " WHERE d.DID = %s", (did,)).iloc[0]


def all_hubs():
    return run_query("""SELECT h.HID, h.Location, c.Name AS Owner
                        FROM HUB h JOIN CUSTOMER c ON c.CID = h.CID ORDER BY h.HID""")


def _write_subclass(cur, did, category, extra):
    """Remove any old subclass row, then insert the one matching the category."""
    for table, key in SUBCLASS.values():
        cur.execute(f"DELETE FROM {table} WHERE {key} = %s", (did,))
    if category == "Camera":
        cur.execute("INSERT INTO S_CAMERA (SCID, Resolution, ViewField) VALUES (%s, %s, %s)",
                    (did, extra["Resolution"], extra["ViewField"]))
    elif category == "Lock":
        cur.execute("INSERT INTO S_LOCK (SLID, LockType, BatteryLevel) VALUES (%s, %s, %s)",
                    (did, extra["LockType"], extra["BatteryLevel"]))
    elif category == "Thermostat":
        cur.execute("INSERT INTO THERMOSTAT (THID, MinTemp, MaxTemp) VALUES (%s, %s, %s)",
                    (did, extra["MinTemp"], extra["MaxTemp"]))


def add_device(name, category, status, hid, extra):
    with transaction() as cur:
        cur.execute("INSERT INTO DEVICE (Status, Category, DevName, HID) VALUES (%s, %s, %s, %s)",
                    (status, category, name, hid))
        did = cur.lastrowid
        _write_subclass(cur, did, category, extra)
    return did


def update_device(did, name, category, status, hid, extra):
    with transaction() as cur:
        cur.execute("UPDATE DEVICE SET DevName = %s, Category = %s, Status = %s, HID = %s WHERE DID = %s",
                    (name, category, status, hid, did))
        _write_subclass(cur, did, category, extra)


def device_dependents(did):
    return run_query("""
        SELECT (SELECT COUNT(*) FROM READING  WHERE DID = %s) AS Readings,
               (SELECT COUNT(*) FROM EVENT    WHERE DID = %s) AS Events,
               (SELECT COUNT(*) FROM ACTION   WHERE DID = %s) AS Actions,
               (SELECT COUNT(*) FROM TRIGGERS WHERE DID = %s) AS Triggers""", (did, did, did, did)).iloc[0]


def delete_device(did):
    # Cascades remove its readings, events, subclass row and actions; its triggers get DID = NULL.
    return run_change("DELETE FROM DEVICE WHERE DID = %s", (did,))


def status_summary():
    return run_query("""SELECT Status, COUNT(*) AS Devices FROM DEVICE GROUP BY Status ORDER BY Status DESC""")


def status_by_category():
    return run_query("""
        SELECT Category,
               SUM(Status = 'Online')  AS Online,
               SUM(Status = 'Offline') AS Offline,
               COUNT(*)                AS Total
        FROM DEVICE GROUP BY Category ORDER BY Category""")


def device_events(did):
    return run_query("""SELECT EID, TimeStamp, Description FROM EVENT
                        WHERE DID = %s ORDER BY TimeStamp DESC""", (did,))


def device_readings(did):
    return run_query("""SELECT ReadID, TimeStamp, ReadingType, Value FROM READING
                        WHERE DID = %s ORDER BY TimeStamp DESC""", (did,))

# ----------------------------------------------------------------- UI


def _device_label(r):
    return f"{r['DID']} - {r['DevName']} ({r['Category']}, hub {r['HID']})"


def _subclass_inputs(category, key, current=None):
    """Extra fields for the three specialized device types."""
    cur = current if current is not None else {}
    val = lambda col, default: default if cur.get(col) is None or pd.isna(cur.get(col)) else cur.get(col)
    extra = {}
    if category == "Camera":
        c1, c2 = st.columns(2)
        res = ["720p", "1080p", "2K", "4K"]
        extra["Resolution"] = c1.selectbox("Resolution", res, key=f"{key}_res",
                                           index=res.index(val("Resolution", "1080p")) if val("Resolution", "1080p") in res else 1)
        extra["ViewField"] = c2.number_input("View field (degrees)", 30, 360, int(val("ViewField", 120)), key=f"{key}_vf")
    elif category == "Lock":
        c1, c2 = st.columns(2)
        extra["LockType"] = c1.text_input("Lock type", val("LockType", "Deadbolt"), key=f"{key}_lt")
        extra["BatteryLevel"] = c2.number_input("Battery level (%)", -10, 200, int(val("BatteryLevel", 100)), key=f"{key}_bl",
                                                help="The database only accepts 0-100.")
    elif category == "Thermostat":
        c1, c2 = st.columns(2)
        extra["MinTemp"] = c1.number_input("Min temp (F)", 30.0, 100.0, float(val("MinTemp", 62.0)), key=f"{key}_min")
        extra["MaxTemp"] = c2.number_input("Max temp (F)", 30.0, 100.0, float(val("MaxTemp", 78.0)), key=f"{key}_max",
                                           help="Must be higher than the minimum.")
    return extra


def render():
    tabs = st.tabs(["Query devices", "Add", "Update", "Remove", "Device status", "Events"])
    hubs = all_hubs()
    hub_text = lambda r: f"{r['HID']} - {r['Location']} ({r['Owner']})"

    with tabs[0]:
        st.subheader("Query devices")
        c1, c2, c3, c4 = st.columns(4)
        name = c1.text_input("Name contains", key="q_name")
        cat = c2.selectbox("Category", ["All"] + CATEGORIES, key="q_cat")
        status = c3.selectbox("Status", ["All", "Online", "Offline"], key="q_status")
        with c4:
            hid = pick("Hub", hubs, "HID", hub_text, key="q_hub", allow_none=True, none_label="All hubs")
        df = list_devices(hid, None if cat == "All" else cat, None if status == "All" else status, name)
        st.caption(f"{len(df)} device(s)")
        show_table(df)

    with tabs[1]:
        st.subheader("Add a device")
        name = st.text_input("Device name", key="a_name")
        c1, c2 = st.columns(2)
        cat = c1.selectbox("Category", CATEGORIES, key="a_cat")
        status = c2.selectbox("Status", ["Online", "Offline"], key="a_status")
        hid = pick("Hub", hubs, "HID", hub_text, key="a_hub")
        extra = _subclass_inputs(cat, "a")
        if st.button("Add device", type="primary", key="a_btn"):
            if not name.strip():
                st.warning("Enter a device name.")
            else:
                try:
                    did = add_device(name.strip(), cat, status, hid, extra)
                    done(f"Device {did} '{name}' added to hub {hid}.")
                except Exception as e:
                    db_error(e)

    with tabs[2]:
        st.subheader("Update a device")
        all_dev = list_devices()
        did = pick("Device", all_dev, "DID", _device_label, key="u_dev")
        if did:
            d = get_device(did).to_dict()
            name = st.text_input("Device name", d["DevName"], key=f"u_name_{did}")
            c1, c2 = st.columns(2)
            cat = c1.selectbox("Category", CATEGORIES, CATEGORIES.index(d["Category"]) if d["Category"] in CATEGORIES else 0,
                               key=f"u_cat_{did}")
            status = c2.selectbox("Status", ["Online", "Offline"], 0 if d["Status"] == "Online" else 1, key=f"u_st_{did}")
            hub_ids = [int(x) for x in hubs["HID"]]
            hid = st.selectbox("Hub", hub_ids, hub_ids.index(int(d["HID"])), key=f"u_hub_{did}",
                               format_func=lambda h: hub_text(hubs[hubs.HID == h].iloc[0]))
            extra = _subclass_inputs(cat, f"u{did}", d)
            if st.button("Save changes", type="primary", key="u_btn"):
                try:
                    update_device(did, name.strip(), cat, status, hid, extra)
                    done(f"Device {did} updated.")
                except Exception as e:
                    db_error(e)

    with tabs[3]:
        st.subheader("Remove a device")
        all_dev = list_devices()
        did = pick("Device", all_dev, "DID", _device_label, key="r_dev")
        if did:
            dep = device_dependents(did)
            st.warning(f"Removing device {did} also deletes {dep.Readings} reading(s), {dep.Events} event(s) "
                       f"and {dep.Actions} action(s). {dep.Triggers} trigger(s) will no longer point to a device.")
            sure = st.checkbox("Yes, remove this device", key=f"r_ok_{did}")
            if st.button("Remove device", disabled=not sure, key="r_btn"):
                try:
                    delete_device(did)
                    done(f"Device {did} removed.")
                except Exception as e:
                    db_error(e)

    with tabs[4]:
        st.subheader("Device status")
        summary = status_summary()
        cols = st.columns(3)
        counts = {r.Status: int(r.Devices) for r in summary.itertuples()}
        cols[0].metric("Online", counts.get("Online", 0))
        cols[1].metric("Offline", counts.get("Offline", 0))
        cols[2].metric("Total devices", sum(counts.values()))
        st.markdown("**By category**")
        show_table(status_by_category())
        st.markdown("**Every device: status, category and hub**")
        only = st.radio("Show", ["All", "Online", "Offline"], horizontal=True, key="s_filter")
        df = list_devices(status=None if only == "All" else only)
        show_table(df[["DID", "DevName", "Status", "Category", "HID", "Hub", "Owner"]])

    with tabs[5]:
        st.subheader("Events generated by a device")
        all_dev = list_devices()
        did = pick("Device", all_dev, "DID", _device_label, key="e_dev")
        if did:
            ev = device_events(did)
            st.caption(f"{len(ev)} event(s), newest first")
            show_table(ev, "This device has not generated any events.")
            with st.expander("Readings from this device"):
                show_table(device_readings(did), "No readings for this device.")
