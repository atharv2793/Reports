import sqlite3

c = sqlite3.connect("data/cems.db")
rows = c.execute(
    "SELECT period, category, quantity, unit, reference "
    "FROM ghg_activity WHERE scope = 2 ORDER BY period"
).fetchall()
for r in rows:
    print(r)
print(f"Total Scope 2 rows: {len(rows)}")