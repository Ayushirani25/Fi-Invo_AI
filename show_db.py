import sqlite3

con = sqlite3.connect("file:finpilot.db?mode=ro", uri=True)
for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
    print(f"\n--- {table} ---")
    cursor = con.execute(f"SELECT * FROM {table}")
    print([column[0] for column in cursor.description])
    for row in cursor:
        print(row)
con.close()