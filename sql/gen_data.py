"""
Generates sql/data.sql: sample data for the SmartHomeHub database.

Run from the project folder:   python3 sql/gen_data.py
The fixed seed means every run produces exactly the same data.
"""
import random
from datetime import date, datetime, timedelta
from pathlib import Path

random.seed(631)
out = []


def q(v):
    """Format a Python value as a SQL literal."""
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (date, datetime)):
        return "'" + v.strftime("%Y-%m-%d %H:%M:%S" if isinstance(v, datetime) else "%Y-%m-%d") + "'"
    return "'" + str(v).replace("'", "''") + "'"


def insert(table, cols, rows):
    out.append(f"\n-- {table}: {len(rows)} rows")
    out.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES")
    out.append(",\n".join("  (" + ", ".join(q(v) for v in r) + ")" for r in rows) + ";")


# ---------------------------------------------------------------- PLAN
plans = [(1, "Basic", 9.99), (2, "Standard", 19.99), (3, "Premium", 34.99), (4, "Family", 49.99)]
insert("PLAN", ["PID", "PName", "Cost"], plans)

# ---------------------------------------------------------------- CUSTOMER
customers = [
    (1, "Priya Shah", "14 Mulberry St, Newark, NJ", "priya.shah@example.com"),
    (2, "Marcus Lee", "220 Grove St, Jersey City, NJ", "marcus.lee@example.com"),
    (3, "Sofia Alvarez", "9 Bloomfield Ave, Montclair, NJ", "sofia.alvarez@example.com"),
    (4, "Daniel Kim", "71 Washington St, Hoboken, NJ", "daniel.kim@example.com"),
    (5, "Aisha Bello", "305 Broad St, Newark, NJ", "aisha.bello@example.com"),
    (6, "Tom Becker", "48 Park Ave, Hoboken, NJ", "tom.becker@example.com"),
    (7, "Mei Chen", "12 Kearny Ave, Kearny, NJ", "mei.chen@example.com"),
    (8, "Rahul Verma", "560 Summit Ave, Jersey City, NJ", "rahul.verma@example.com"),
    (9, "Grace O'Neill", "33 Valley Rd, Clifton, NJ", "grace.oneill@example.com"),
    (10, "Omar Haddad", "7 Ferry St, Newark, NJ", "omar.haddad@example.com"),
    (11, "Lena Novak", "102 Main St, Bloomfield, NJ", "lena.novak@example.com"),
    (12, "Jordan Price", "88 Raymond Blvd, Newark, NJ", "jordan.price@example.com"),  # no hubs yet
]
insert("CUSTOMER", ["CID", "Name", "Address", "Email"], customers)

# ---------------------------------------------------------------- HUB
# (CID, number of hubs). Customer 12 has none; hub 18 is left empty (no devices).
hub_plan = [(1, 2), (2, 1), (3, 3), (4, 1), (5, 2), (6, 1), (7, 2), (8, 1), (9, 1), (10, 2), (11, 2)]
locations = ["Living Room", "Kitchen", "Garage", "Basement", "Office", "Backyard", "Bedroom", "Front Porch"]
hubs, hid = [], 1
for cid, n in hub_plan:
    for i in range(n):
        pid = random.choice([1, 2, 2, 3, 3, 4])
        d = date(2024, 1, 1) + timedelta(days=random.randint(0, 900))
        hubs.append((hid, locations[(hid + i) % len(locations)], d, pid, cid))
        hid += 1
insert("HUB", ["HID", "Location", "Date", "PID", "CID"], hubs)

# ---------------------------------------------------------------- DEVICE (45, on hubs 1-17)
categories = ["Camera"] * 8 + ["Lock"] * 7 + ["Thermostat"] * 6 + ["Light"] * 10 + ["Sensor"] * 8 + ["Plug"] * 6
random.shuffle(categories)
names = {
    "Camera": ["Front Door Cam", "Driveway Cam", "Backyard Cam", "Garage Cam", "Nursery Cam", "Porch Cam", "Side Gate Cam", "Hallway Cam"],
    "Lock": ["Front Door Lock", "Back Door Lock", "Garage Lock", "Side Door Lock", "Patio Lock", "Basement Lock", "Office Lock"],
    "Thermostat": ["Main Thermostat", "Upstairs Thermostat", "Basement Thermostat", "Office Thermostat", "Bedroom Thermostat", "Den Thermostat"],
    "Light": ["Ceiling Light", "Desk Lamp", "Porch Light", "Kitchen Light", "Hall Light", "Floor Lamp", "Garden Light", "Stair Light", "TV Backlight", "Closet Light"],
    "Sensor": ["Motion Sensor", "Door Sensor", "Window Sensor", "Leak Sensor", "Smoke Sensor", "Humidity Sensor", "Air Quality Sensor", "Glass Break Sensor"],
    "Plug": ["Coffee Maker Plug", "Heater Plug", "Fan Plug", "Lamp Plug", "Charger Plug", "Aquarium Plug"],
}
used = {c: 0 for c in names}
devices = []
for did, cat in enumerate(categories, start=1):
    hid = (did - 1) % 17 + 1                           # spreads devices over hubs 1-17
    name = names[cat][used[cat]]
    used[cat] += 1
    status = "Offline" if random.random() < 0.2 else "Online"
    devices.append((did, status, cat, name, hid))
insert("DEVICE", ["DID", "Status", "Category", "DevName", "HID"], devices)

by_cat = lambda c: [d for d in devices if d[2] == c]
insert("S_CAMERA", ["SCID", "Resolution", "ViewField"],
       [(d[0], random.choice(["720p", "1080p", "2K", "4K"]), random.choice([90, 110, 120, 140, 160])) for d in by_cat("Camera")])
insert("S_LOCK", ["SLID", "LockType", "BatteryLevel"],
       [(d[0], random.choice(["Deadbolt", "Lever", "Keypad", "Smart Latch"]), random.randint(5, 100)) for d in by_cat("Lock")])
thermo = []
for d in by_cat("Thermostat"):
    lo = random.choice([58, 60, 62, 64])
    thermo.append((d[0], lo, lo + random.choice([12, 14, 16, 18])))
insert("THERMOSTAT", ["THID", "MinTemp", "MaxTemp"], thermo)

# ---------------------------------------------------------------- RULE, ACTION, TRIGGERS
# Customers 2 and 6 get no rules, so "rules per customer" shows zeros.
action_for = {"Camera": "Start recording", "Lock": "Lock door", "Thermostat": "Set to 70F",
              "Light": "Turn on", "Sensor": "Arm sensor", "Plug": "Turn off"}
cond_for = {"Camera": "Motion detected", "Lock": "Door unlocked", "Thermostat": "Temperature below 62F",
            "Light": "Light left on 2h", "Sensor": "Sensor tripped", "Plug": "Power above 1500W"}
time_conds = ["Time is 22:00", "Time is 07:00", "Sunset", "Everyone left home", "Weekday 09:00"]
rule_names = ["Night lockdown", "Morning warm-up", "Away mode", "Welcome home", "Energy saver",
              "Intruder alert", "Vacation mode", "Movie night", "Leak response", "Wake-up lights",
              "Garage safety", "Pet watch", "Bedtime", "Porch light at dusk", "Heat guard",
              "Package watch", "Quiet hours", "Storm prep", "Guest mode", "Weekend schedule"]
cust_of_hub = {h[0]: h[4] for h in hubs}
rule_hubs = [h[0] for h in hubs if cust_of_hub[h[0]] not in (2, 6) and h[0] <= 17]
# 20 rules spread unevenly across the eligible hubs
weights = [4 if h in (1, 4, 5) else 1 for h in rule_hubs]
chosen = sorted(random.choices(rule_hubs, weights=weights, k=20))
rules, actions, triggers, executes, activated = [], [], [], [], []
aid = tid = 1
hub_devices = {}
for d in devices:
    hub_devices.setdefault(d[4], []).append(d)
for rid, hid in enumerate(chosen, start=1):
    rules.append((rid, rule_names[rid - 1], hid))
    devs = hub_devices[hid]
    # 1-2 actions, each targeting a device on the SAME hub as the rule (D1 constraint 2)
    for d in random.sample(devs, k=min(len(devs), random.choice([1, 1, 2]))):
        existing = [a for a in actions if a[2] == d[0]]
        if existing and random.random() < 0.5:          # reuse an action -> M:N in EXECUTES
            executes.append((existing[0][0], rid))
        else:
            actions.append((aid, action_for[d[2]], d[0]))
            executes.append((aid, rid))
            aid += 1
    # 1-2 triggers: device-based on the same hub (D1 constraint 3), or time-based (no device)
    for _ in range(random.choice([1, 1, 2])):
        if random.random() < 0.3:
            triggers.append((tid, random.choice(time_conds), None))
        else:
            d = random.choice(devs)
            triggers.append((tid, cond_for[d[2]], d[0]))
        activated.append((tid, rid))
        tid += 1
executes = sorted(set(executes))
insert("RULE", ["RID", "RName", "HID"], rules)
insert("ACTION", ["AID", "ActionType", "DID"], actions)
insert("TRIGGERS", ["TID", "TCondition", "DID"], triggers)
insert("EXECUTES", ["AID", "RID"], executes)
insert("IS_ACTIVATED_BY", ["TID", "RID"], activated)

# ---------------------------------------------------------------- READING (weak entity)
read_type = {"Camera": ("Motion", 0, 1), "Lock": ("Battery", 5, 100), "Thermostat": ("Temperature", 58, 80),
             "Light": ("Brightness", 0, 100), "Sensor": ("Signal", 0, 100), "Plug": ("Power", 0, 1800)}
start = datetime(2026, 7, 1)
span = (datetime(2026, 12, 12) - start).total_seconds()
readings = []
for d in devices:
    n = 0 if d[0] % 9 == 0 else random.randint(1, 10)   # every 9th device has no readings
    rtype, lo, hi = read_type[d[2]]
    for rid in range(1, n + 1):
        ts = start + timedelta(seconds=random.randint(0, int(span)))
        readings.append((rid, d[0], rtype, round(random.uniform(lo, hi), 2), ts))
insert("READING", ["ReadID", "DID", "ReadingType", "Value", "TimeStamp"], readings)

# ---------------------------------------------------------------- EVENT (weak entity)
event_desc = {"Camera": ["Motion detected", "Person detected", "Recording started"],
              "Lock": ["Door locked", "Door unlocked", "Low battery warning"],
              "Thermostat": ["Heating started", "Cooling started", "Target temp reached"],
              "Light": ["Turned on", "Turned off", "Brightness changed"],
              "Sensor": ["Sensor tripped", "Sensor cleared", "Battery low"],
              "Plug": ["Power on", "Power off", "Overload warning"]}
events = []
busy = random.sample([d[0] for d in devices], 12)           # 12 busy devices -> clear top 10
for d in devices:
    if d[0] % 11 == 0:                                       # a few devices never generate events
        continue
    n = random.randint(18, 30) if d[0] in busy else random.randint(0, 5)
    for eid in range(1, n + 1):
        ts = start + timedelta(seconds=random.randint(0, int(span)))
        events.append((eid, d[0], ts, random.choice(event_desc[d[2]])))
insert("EVENT", ["EID", "DID", "TimeStamp", "Description"], events)

header = ("-- SmartHomeHub sample data (generated by sql/gen_data.py, seed 631)\n"
          "-- Run AFTER schema.sql. Parents are inserted before children.\nUSE smarthomehub;")
Path(__file__).with_name("data.sql").write_text(header + "\n" + "\n".join(out) + "\n")
print("data.sql written:",
      {t: n for t, n in [("CUSTOMER", len(customers)), ("HUB", len(hubs)), ("DEVICE", len(devices)),
                         ("RULE", len(rules)), ("ACTION", len(actions)), ("TRIGGERS", len(triggers)),
                         ("EXECUTES", len(executes)), ("IS_ACTIVATED_BY", len(activated)),
                         ("READING", len(readings)), ("EVENT", len(events))]})
