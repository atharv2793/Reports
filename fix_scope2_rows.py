import shutil
import sqlite3

# Backup first
shutil.copy("data/cems.db", "data/cems_backup_before_row_fix.db")

c = sqlite3.connect("data/cems.db")
cur = c.execute(
    "UPDATE ghg_activity SET category = 'Purchased heating' "
    "WHERE scope = 2 AND category = 'Electricity purchased' AND unit = 'GJ'"
)
c.commit()
print("Rows moved to Purchased heating:", cur.rowcount)
c.close()