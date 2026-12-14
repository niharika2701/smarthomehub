"""Menu 2: Rule & Automation Management."""
import streamlit as st

from db import run_query, run_change, transaction
from ui import show_table, pick, done, db_error


class RuleError(ValueError):
    """A business rule from our design that SQL keys alone can't enforce."""

# ----------------------------------------------------------------- SQL


def list_rules(cid=None):
    sql = """
        SELECT r.RID, r.RName, h.HID, h.Location AS Hub, c.CID, c.Name AS Owner,
               (SELECT COUNT(*) FROM EXECUTES x        WHERE x.RID = r.RID) AS Actions,
               (SELECT COUNT(*) FROM IS_ACTIVATED_BY i WHERE i.RID = r.RID) AS Triggers
        FROM RULE r
        JOIN HUB h      ON h.HID = r.HID
        JOIN CUSTOMER c ON c.CID = h.CID"""
    if cid:
        return run_query(sql + " WHERE c.CID = %s ORDER BY r.RID", (cid,))
    return run_query(sql + " ORDER BY r.RID")


def rule_hub(rid):
    return int(run_query("SELECT HID FROM RULE WHERE RID = %s", (rid,)).iloc[0, 0])


def rule_actions(rid):
    return run_query("""
        SELECT a.AID, a.ActionType, d.DID, d.DevName AS TargetDevice, d.Category
        FROM EXECUTES x
        JOIN ACTION a ON a.AID = x.AID
        JOIN DEVICE d ON d.DID = a.DID
        WHERE x.RID = %s ORDER BY a.AID""", (rid,))


def rule_triggers(rid):
    return run_query("""
        SELECT t.TID, t.TCondition AS `Condition`, d.DID, d.DevName AS InformingDevice
        FROM IS_ACTIVATED_BY i
        JOIN TRIGGERS t     ON t.TID = i.TID
        LEFT JOIN DEVICE d  ON d.DID = t.DID
        WHERE i.RID = %s ORDER BY t.TID""", (rid,))


def hubs_with_owner():
    return run_query("""SELECT h.HID, h.Location, c.Name AS Owner
                        FROM HUB h JOIN CUSTOMER c ON c.CID = h.CID ORDER BY h.HID""")


def devices_on_hub(hid):
    return run_query("SELECT DID, DevName, Category FROM DEVICE WHERE HID = %s ORDER BY DID", (hid,))


def actions_on_hub(hid):
    return run_query("""SELECT a.AID, a.ActionType, d.DevName FROM ACTION a
                        JOIN DEVICE d ON d.DID = a.DID WHERE d.HID = %s ORDER BY a.AID""", (hid,))


def triggers_for_hub(hid):
    # device-based triggers on this hub, plus triggers not tied to any device (time-based)
    return run_query("""SELECT t.TID, t.TCondition, d.DevName FROM TRIGGERS t
                        LEFT JOIN DEVICE d ON d.DID = t.DID
                        WHERE d.HID = %s OR t.DID IS NULL ORDER BY t.TID""", (hid,))


def all_actions():
    return run_query("""SELECT a.AID, a.ActionType, d.DID, d.DevName AS TargetDevice, d.HID,
                               (SELECT COUNT(*) FROM EXECUTES x WHERE x.AID = a.AID) AS UsedByRules
                        FROM ACTION a JOIN DEVICE d ON d.DID = a.DID ORDER BY a.AID""")


def all_triggers():
    return run_query("""SELECT t.TID, t.TCondition AS `Condition`, d.DID, d.DevName AS InformingDevice, d.HID,
                               (SELECT COUNT(*) FROM IS_ACTIVATED_BY i WHERE i.TID = t.TID) AS UsedByRules
                        FROM TRIGGERS t LEFT JOIN DEVICE d ON d.DID = t.DID ORDER BY t.TID""")


def _device_hub(cur, did):
    cur.execute("SELECT HID FROM DEVICE WHERE DID = %s", (did,))
    return cur.fetchone()[0]


def add_rule(name, hid, action_ids, trigger_ids, new_action=None, new_trigger=None):
    """Creates a rule with at least one action and one trigger (RULE has total participation
    in EXECUTES and IS_ACTIVATED_BY). new_action = (type, did); new_trigger = (condition, did or None)."""
    action_ids, trigger_ids = list(action_ids), list(trigger_ids)
    if not (action_ids or new_action) or not (trigger_ids or new_trigger):
        raise RuleError("A rule needs at least one action and at least one trigger.")
    with transaction() as cur:
        cur.execute("INSERT INTO RULE (RName, HID) VALUES (%s, %s)", (name, hid))
        rid = cur.lastrowid
        if new_action:
            cur.execute("INSERT INTO ACTION (ActionType, DID) VALUES (%s, %s)", new_action)
            action_ids.append(cur.lastrowid)
        if new_trigger:
            cur.execute("INSERT INTO TRIGGERS (TCondition, DID) VALUES (%s, %s)", new_trigger)
            trigger_ids.append(cur.lastrowid)
        for aid in action_ids:
            cur.execute("INSERT INTO EXECUTES (AID, RID) VALUES (%s, %s)", (aid, rid))
        for tid in trigger_ids:
            cur.execute("INSERT INTO IS_ACTIVATED_BY (TID, RID) VALUES (%s, %s)", (tid, rid))
    return rid


def update_rule(rid, name, hid):
    if hid != rule_hub(rid):
        clash = run_query("""
            SELECT COUNT(*) FROM (
                SELECT a.DID FROM EXECUTES x JOIN ACTION a ON a.AID = x.AID WHERE x.RID = %s
                UNION ALL
                SELECT t.DID FROM IS_ACTIVATED_BY i JOIN TRIGGERS t ON t.TID = i.TID
                WHERE i.RID = %s AND t.DID IS NOT NULL) used
            JOIN DEVICE d ON d.DID = used.DID WHERE d.HID <> %s""", (rid, rid, hid)).iloc[0, 0]
        if clash:
            raise RuleError("This rule uses devices on its current hub. A rule can only use devices "
                            "on its own hub, so detach those actions/triggers before moving it.")
    run_change("UPDATE RULE SET RName = %s, HID = %s WHERE RID = %s", (name, hid, rid))


def delete_rule(rid):
    return run_change("DELETE FROM RULE WHERE RID = %s", (rid,))  # EXECUTES / IS_ACTIVATED_BY rows cascade


def attach_action(rid, aid):
    with transaction() as cur:
        cur.execute("SELECT DID FROM ACTION WHERE AID = %s", (aid,))
        if _device_hub(cur, cur.fetchone()[0]) != rule_hub(rid):
            raise RuleError("That action targets a device on another hub. A rule can only use devices on its own hub.")
        cur.execute("INSERT INTO EXECUTES (AID, RID) VALUES (%s, %s)", (aid, rid))


def attach_trigger(rid, tid):
    with transaction() as cur:
        cur.execute("SELECT DID FROM TRIGGERS WHERE TID = %s", (tid,))
        did = cur.fetchone()[0]
        if did is not None and _device_hub(cur, did) != rule_hub(rid):
            raise RuleError("That trigger reads a device on another hub. A rule can only use devices on its own hub.")
        cur.execute("INSERT INTO IS_ACTIVATED_BY (TID, RID) VALUES (%s, %s)", (tid, rid))


def detach_action(rid, aid):
    if len(rule_actions(rid)) <= 1:
        raise RuleError("A rule must keep at least one action. Attach another one first.")
    run_change("DELETE FROM EXECUTES WHERE AID = %s AND RID = %s", (aid, rid))


def detach_trigger(rid, tid):
    if len(rule_triggers(rid)) <= 1:
        raise RuleError("A rule must keep at least one trigger. Attach another one first.")
    run_change("DELETE FROM IS_ACTIVATED_BY WHERE TID = %s AND RID = %s", (tid, rid))


def create_action(action_type, did):
    return run_change("INSERT INTO ACTION (ActionType, DID) VALUES (%s, %s)", (action_type, did))


def create_trigger(condition, did):
    return run_change("INSERT INTO TRIGGERS (TCondition, DID) VALUES (%s, %s)", (condition, did))


def customers():
    return run_query("SELECT CID, Name, Email FROM CUSTOMER ORDER BY CID")

# ----------------------------------------------------------------- UI


def _rule_label(r):
    return f"{r['RID']} - {r['RName']} (hub {r['HID']}, {r['Owner']})"


def _run(fn, msg):
    try:
        fn()
        done(msg)
    except RuleError as e:
        st.error(str(e))
    except Exception as e:
        db_error(e)


def render():
    tabs = st.tabs(["Query rules", "Add", "Update", "Remove", "Triggers & actions", "Rules of a customer"])
    hubs = hubs_with_owner()
    hub_text = lambda r: f"{r['HID']} - {r['Location']} ({r['Owner']})"

    with tabs[0]:
        st.subheader("Query automation rules")
        rules = list_rules()
        search = st.text_input("Rule name contains", key="qr_name")
        if search:
            rules = rules[rules.RName.str.contains(search, case=False)]
        show_table(rules)
        rid = pick("Show details for rule", list_rules(), "RID", _rule_label, key="qr_pick", allow_none=True)
        if rid:
            c1, c2 = st.columns(2)
            c1.markdown("**Triggers** (IS_ACTIVATED_BY)")
            with c1:
                show_table(rule_triggers(rid))
            c2.markdown("**Actions** (EXECUTES)")
            with c2:
                show_table(rule_actions(rid))

    with tabs[1]:
        st.subheader("Add a rule")
        name = st.text_input("Rule name", key="ar_name")
        hid = pick("Hub that administers the rule", hubs, "HID", hub_text, key="ar_hub")
        if hid:
            devs = devices_on_hub(hid)
            if devs.empty:
                st.warning("This hub has no devices, so a rule on it would have nothing to act on. Add a device first.")
            else:
                dev_text = lambda r: f"{r['DID']} - {r['DevName']} ({r['Category']})"
                st.markdown("**Actions** - pick existing ones and/or create one")
                acts = actions_on_hub(hid)
                aids = st.multiselect("Existing actions on this hub", [int(x) for x in acts.AID], key=f"ar_acts_{hid}",
                                      format_func=lambda a: f"{a} - {acts[acts.AID == a].iloc[0].ActionType} "
                                                            f"→ {acts[acts.AID == a].iloc[0].DevName}")
                c1, c2 = st.columns(2)
                new_atype = c1.text_input("New action type (optional)", placeholder="e.g. Lock door", key="ar_atype")
                with c2:
                    new_adid = pick("Device it targets", devs, "DID", dev_text, key=f"ar_adev_{hid}")
                st.markdown("**Triggers** - pick existing ones and/or create one")
                trs = triggers_for_hub(hid)
                tids = st.multiselect("Existing triggers", [int(x) for x in trs.TID], key=f"ar_trs_{hid}",
                                      format_func=lambda t: f"{t} - {trs[trs.TID == t].iloc[0].TCondition}")
                c1, c2 = st.columns(2)
                new_cond = c1.text_input("New trigger condition (optional)", placeholder="e.g. Motion detected", key="ar_cond")
                with c2:
                    new_tdid = pick("Device that informs it", devs, "DID", dev_text, key=f"ar_tdev_{hid}",
                                    allow_none=True, none_label="(none - e.g. a time trigger)")
                if st.button("Create rule", type="primary", key="ar_btn"):
                    if not name.strip():
                        st.warning("Enter a rule name.")
                    else:
                        new_action = (new_atype.strip(), new_adid) if new_atype.strip() else None
                        new_trigger = (new_cond.strip(), new_tdid) if new_cond.strip() else None
                        _run(lambda: add_rule(name.strip(), hid, aids, tids, new_action, new_trigger),
                             f"Rule '{name}' created on hub {hid}.")

    with tabs[2]:
        st.subheader("Update a rule")
        rid = pick("Rule", list_rules(), "RID", _rule_label, key="ur_pick")
        if rid:
            cur = list_rules()
            cur = cur[cur.RID == rid].iloc[0]
            name = st.text_input("Rule name", cur.RName, key=f"ur_name_{rid}")
            hub_ids = [int(x) for x in hubs.HID]
            hid = st.selectbox("Hub", hub_ids, hub_ids.index(int(cur.HID)), key=f"ur_hub_{rid}",
                               format_func=lambda h: hub_text(hubs[hubs.HID == h].iloc[0]))
            if st.button("Save changes", type="primary", key="ur_btn"):
                _run(lambda: update_rule(rid, name.strip(), hid), f"Rule {rid} updated.")

    with tabs[3]:
        st.subheader("Remove a rule")
        rid = pick("Rule", list_rules(), "RID", _rule_label, key="rr_pick")
        if rid:
            st.warning("The rule's links to its triggers and actions are removed with it. "
                       "The triggers and actions themselves stay, so other rules can still use them.")
            sure = st.checkbox("Yes, remove this rule", key=f"rr_ok_{rid}")
            if st.button("Remove rule", disabled=not sure, key="rr_btn"):
                _run(lambda: delete_rule(rid), f"Rule {rid} removed.")

    with tabs[4]:
        st.subheader("Manage a rule's triggers and actions")
        rid = pick("Rule", list_rules(), "RID", _rule_label, key="ta_pick")
        if rid:
            hid = rule_hub(rid)
            devs = devices_on_hub(hid)
            dev_text = lambda r: f"{r['DID']} - {r['DevName']} ({r['Category']})"
            cur_t, cur_a = rule_triggers(rid), rule_actions(rid)
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Current triggers**")
                show_table(cur_t)
            with c2:
                st.markdown("**Current actions**")
                show_table(cur_a)

            st.divider()
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("##### Triggers")
                trs = triggers_for_hub(hid)
                trs = trs[~trs.TID.isin(cur_t.TID)]
                tid = pick("Attach an existing trigger", trs, "TID",
                           lambda r: f"{r['TID']} - {r['TCondition']}", key=f"ta_tid_{rid}")
                if tid and st.button("Attach trigger", key="ta_tatt"):
                    _run(lambda: attach_trigger(rid, tid), f"Trigger {tid} attached to rule {rid}.")
                cond = st.text_input("Or create a new trigger", placeholder="e.g. Door left open 5 min", key=f"ta_cond_{rid}")
                tdid = pick("Device that informs it", devs, "DID", dev_text, key=f"ta_tdev_{rid}",
                            allow_none=True, none_label="(none - e.g. a time trigger)")
                if st.button("Create and attach trigger", key="ta_tnew"):
                    if cond.strip():
                        _run(lambda: attach_trigger(rid, create_trigger(cond.strip(), tdid)),
                             f"New trigger attached to rule {rid}.")
                    else:
                        st.warning("Enter a condition.")
                if not cur_t.empty:
                    dt = pick("Detach a trigger", cur_t, "TID", lambda r: f"{r['TID']} - {r['Condition']}", key=f"ta_tdet_{rid}")
                    if st.button("Detach trigger", key="ta_tdetb"):
                        _run(lambda: detach_trigger(rid, dt), f"Trigger {dt} detached from rule {rid}.")
            with c2:
                st.markdown("##### Actions")
                acts = actions_on_hub(hid)
                acts = acts[~acts.AID.isin(cur_a.AID)]
                aid = pick("Attach an existing action", acts, "AID",
                           lambda r: f"{r['AID']} - {r['ActionType']} → {r['DevName']}", key=f"ta_aid_{rid}")
                if aid and st.button("Attach action", key="ta_aatt"):
                    _run(lambda: attach_action(rid, aid), f"Action {aid} attached to rule {rid}.")
                atype = st.text_input("Or create a new action", placeholder="e.g. Turn on porch light", key=f"ta_atype_{rid}")
                adid = pick("Device it targets", devs, "DID", dev_text, key=f"ta_adev_{rid}")
                if st.button("Create and attach action", key="ta_anew"):
                    if atype.strip() and adid:
                        _run(lambda: attach_action(rid, create_action(atype.strip(), adid)),
                             f"New action attached to rule {rid}.")
                    else:
                        st.warning("Enter an action type and pick a device.")
                if not cur_a.empty:
                    da = pick("Detach an action", cur_a, "AID", lambda r: f"{r['AID']} - {r['ActionType']}", key=f"ta_adet_{rid}")
                    if st.button("Detach action", key="ta_adetb"):
                        _run(lambda: detach_action(rid, da), f"Action {da} detached from rule {rid}.")

        with st.expander("All triggers and actions in the system"):
            st.markdown("**Triggers**")
            show_table(all_triggers())
            st.markdown("**Actions**")
            show_table(all_actions())

    with tabs[5]:
        st.subheader("Rules associated with a customer")
        cid = pick("Customer", customers(), "CID", lambda r: f"{r['CID']} - {r['Name']} ({r['Email']})", key="rc_pick")
        if cid:
            df = list_rules(cid)
            st.caption(f"{len(df)} rule(s) across this customer's hubs")
            show_table(df.drop(columns=["CID", "Owner"]), "This customer has no automation rules.")
