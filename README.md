# SmartHomeHub — CS631-001 Deliverable 3 (Group 4)

A menu-driven application for the SmartHomeHub database, built with MySQL and Streamlit.

## Requirements
- MySQL 8.0.16 or newer, and MySQL Workbench
- Python 3.10 or newer

## Setup (one time)
1. In MySQL Workbench, open and run `sql/schema.sql`, then `sql/data.sql`.
2. Copy `local_settings.example.py` to `local_settings.py` and put your MySQL root password in it:
   `cp local_settings.example.py local_settings.py`
   This file is in `.gitignore`, so the password never reaches GitHub.
3. In a terminal, from this folder:
   ```
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

## Run
```
source .venv/bin/activate
streamlit run app.py
```
The app opens at http://localhost:8501.

## Project layout
| File | Purpose |
| --- | --- |
| `sql/schema.sql` | Creates the database: 14 tables with primary, secondary (UNIQUE) and foreign keys, and CHECK constraints |
| `sql/data.sql` | Sample data (12 customers, 18 hubs, 45 devices, 20 rules, 216 readings, 327 events) |
| `sql/gen_data.py` | Regenerates `data.sql` (fixed seed, same output every run) |
| `sql/reports.sql` | The five report queries, for running directly in Workbench |
| `db.py` | Database connection and query helpers (reads the password from `local_settings.py`) |
| `local_settings.example.py` | Template for the local, uncommitted password file |
| `app.py` | Main menu |
| `devices.py` | Device & Event Management |
| `rules.py` | Rule & Automation Management |
| `customers.py` | Customer & Subscription Management |
| `reports.py` | Reporting |

## Design notes
- Implements the professor's solution relational schema; specialization mapped with Option A.
- `TRIGGER` and `Condition` are renamed `TRIGGERS` and `TCondition` because both are reserved words in MySQL.
- A subscription is the plan on each hub (SUBSCRIBES: PLAN 1:N HUB). A customer's monthly cost is the sum of plan costs over their hubs.
- Customer status is derived from the data: Inactive if the customer has no subscribed hubs, otherwise Active (flagged when devices are offline).
- Enforced in the app (not expressible as keys): a rule only uses devices on its own hub; every rule keeps at least one action and one trigger.
- To reset the data at any time, re-run `sql/schema.sql` then `sql/data.sql`.
