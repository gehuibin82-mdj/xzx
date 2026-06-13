"""Add file upload fields to knowledge_points table"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "xiaozixi.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    new_columns = [
        ("file_url", "VARCHAR(500) DEFAULT ''"),
        ("file_name", "VARCHAR(200) DEFAULT ''"),
        ("file_type", "VARCHAR(50) DEFAULT ''"),
        ("file_size", "INTEGER DEFAULT 0"),
        ("description", "TEXT DEFAULT ''")
    ]
    
    for column_name, column_type in new_columns:
        try:
            cursor.execute(f"ALTER TABLE knowledge_points ADD COLUMN {column_name} {column_type}")
            print(f"Added column: {column_name}")
        except Exception as e:
            if "duplicate column name" in str(e).lower():
                print(f"Column {column_name} already exists, skipping")
            else:
                print(f"Error adding column {column_name}: {e}")
    
    conn.commit()
    conn.close()
    print("Migration completed: file upload fields added to knowledge_points")

if __name__ == "__main__":
    migrate()
