"""Create learning_materials table"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "xiaozixi.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS learning_materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200) NOT NULL,
            description TEXT DEFAULT '',
            tags VARCHAR(200) DEFAULT '',
            grade VARCHAR(20) DEFAULT '',
            semester VARCHAR(20) DEFAULT '',
            subject_id INTEGER REFERENCES subjects(id),
            file_url VARCHAR(500) DEFAULT '',
            file_name VARCHAR(200) DEFAULT '',
            file_type VARCHAR(50) DEFAULT '',
            file_size INTEGER DEFAULT 0,
            cover_url VARCHAR(500) DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    print("Migration completed: learning_materials table created")

if __name__ == "__main__":
    migrate()
