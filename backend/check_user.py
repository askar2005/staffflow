import psycopg

conn = psycopg.connect("host=localhost port=5433 dbname=staffflow_db user=staffflow_user password=Askar@002")
cur = conn.cursor()

# Check for the user
cur.execute("SELECT id, email, role, is_active FROM users WHERE email ILIKE '%askarali%'")
rows = cur.fetchall()
if not rows:
    print("NO USER FOUND with 'askarali' in email")
else:
    for r in rows:
        print(f"id={r[0]} email={r[1]} role={r[2]} is_active={r[3]}")

# Also list all HOD users
print("\n--- All HOD/admin users ---")
cur.execute("SELECT id, email, role, is_active FROM users WHERE role IN ('hod','admin') ORDER BY created_at DESC LIMIT 10")
for r in cur.fetchall():
    print(f"id={r[0]} email={r[1]} role={r[2]} is_active={r[3]}")

conn.close()
