import sqlite3
from datetime import datetime, timedelta
import os
import json

DB_PATH = 'sample_data.db'
CONFIG_DIR = 'config'

def create_tables(conn):
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT,
            created_at TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            content TEXT,
            created_at TEXT
        )
    ''')

    conn.commit()

def seed_data(conn):
    cursor = conn.cursor()

    now = datetime.now()
    # Insert a couple of posts and comments mentioning a test company/ticker
    posts = [
        ("Big news for Test Company", "Test Company is about to announce major partnership. TST looks promising.", (now - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')),
        ("Another post", "Nothing to see here, just chatter.", (now - timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S'))
    ]

    cursor.executemany('INSERT INTO posts (title, content, created_at) VALUES (?, ?, ?)', posts)

    # Get inserted post id
    cursor.execute('SELECT id FROM posts ORDER BY id DESC LIMIT 1')
    last_post_id = cursor.fetchone()[0]

    comments = [
        (last_post_id, "I think TST will moon soon!", (now - timedelta(hours=12)).strftime('%Y-%m-%d %H:%M:%S')),
        (last_post_id, "I disagree, looks risky.", (now - timedelta(hours=6)).strftime('%Y-%m-%d %H:%M:%S'))
    ]

    cursor.executemany('INSERT INTO comments (post_id, content, created_at) VALUES (?, ?, ?)', comments)
    conn.commit()

def create_watchlist(config_dir: str):
    os.makedirs(config_dir, exist_ok=True)
    watchlist_path = os.path.join(config_dir, 'watchlist.json')

    # Minimal watchlist with one company/ticker
    watchlist = [
        {"company": "Test Company", "ticker": "TST"}
    ]

    with open(watchlist_path, 'w', encoding='utf-8') as f:
        json.dump(watchlist, f, indent=2)

    print(f"Created watchlist at {watchlist_path}")

def main():
    # Remove existing DB if present to ensure a clean seed
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"Removed existing {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    create_tables(conn)
    seed_data(conn)
    conn.close()

    create_watchlist(CONFIG_DIR)

    print(f"Seeded sample database at {DB_PATH}")

if __name__ == '__main__':
    main()
