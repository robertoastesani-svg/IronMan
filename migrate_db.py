"""
Migrazione DB: aggiunge le nuove colonne a users e daily_logs.
Esegui con: python migrate_db.py
SQLite supporta ALTER TABLE ADD COLUMN; le colonne esistenti non vengono toccate.
"""
import sqlite3

DB = "ironman.db"

MIGRATIONS = [
    # daily_logs — nuovi campi benessere
    "ALTER TABLE daily_logs ADD COLUMN energy_level INTEGER",
    "ALTER TABLE daily_logs ADD COLUMN stress_level INTEGER",
    "ALTER TABLE daily_logs ADD COLUMN hydration_glasses INTEGER",
    "ALTER TABLE daily_logs ADD COLUMN steps_count INTEGER",
    "ALTER TABLE daily_logs ADD COLUMN stretching_done INTEGER",
    # users — obiettivo ampliato
    "ALTER TABLE users ADD COLUMN goal_target_value REAL",
    "ALTER TABLE users ADD COLUMN goal_custom_description VARCHAR(500)",
    "ALTER TABLE users ADD COLUMN lifestyle VARCHAR(30)",
    "ALTER TABLE users ADD COLUMN health_notes VARCHAR(1000)",
    # users — nutrizione
    "ALTER TABLE users ADD COLUMN height_cm INTEGER",
    "ALTER TABLE users ADD COLUMN target_kcal INTEGER",
    "ALTER TABLE users ADD COLUMN target_protein_g INTEGER",
    "ALTER TABLE users ADD COLUMN target_carbs_g INTEGER",
    "ALTER TABLE users ADD COLUMN target_fat_g INTEGER",
    # meal_entries — macros completi + provenienza catalogo
    "ALTER TABLE meal_entries ADD COLUMN sugars_g REAL",
    "ALTER TABLE meal_entries ADD COLUMN sat_fat_g REAL",
    "ALTER TABLE meal_entries ADD COLUMN salt_g REAL",
    "ALTER TABLE meal_entries ADD COLUMN food_id INTEGER REFERENCES foods(id) ON DELETE SET NULL",
    "ALTER TABLE meal_entries ADD COLUMN recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL",
]

conn = sqlite3.connect(DB)
c = conn.cursor()

for sql in MIGRATIONS:
    col = sql.split("ADD COLUMN")[1].strip().split()[0]
    table = sql.split("TABLE")[1].strip().split()[0]
    c.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in c.fetchall()]
    if col in cols:
        print(f"[SKIP] {table}.{col} esiste già")
    else:
        c.execute(sql)
        print(f"[OK]   {table}.{col} aggiunto")

conn.commit()
conn.close()
print("\nMigrazione completata.")
