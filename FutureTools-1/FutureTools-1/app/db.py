import sqlite3
import os
from typing import Optional, Dict

DB_PATH = os.environ.get("DB_PATH", "data.sqlite")
DATABASE_PATH = DB_PATH # This seems to be a typo in the provided changes, assuming it should use the same path.

def get_connection():
    return sqlite3.connect(DATABASE_PATH)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posted_tools (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def has_posted(source_url):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM posted_tools WHERE source_url = ?", (source_url,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def save_post(tool_data):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO posted_tools (source_url, title) VALUES (?, ?)",
        (tool_data['source_url'], tool_data['title'])
    )
    conn.commit()
    conn.close()

def get_all_posted_urls():
    """Get all posted URLs for debugging"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT source_url, title, posted_at FROM posted_tools ORDER BY posted_at DESC")
    results = cursor.fetchall()
    conn.close()
    return [{"url": r[0], "title": r[1], "posted_at": r[2]} for r in results]

def is_duplicate(title, description, external_url):
    c = get_connection().cursor() # Changed get_db_connection to get_connection

    # Check exact title match
    c.execute("SELECT COUNT(*) FROM posted_tools WHERE title = ?", (title,))
    if c.fetchone()[0] > 0:
        return True

    # Check similar title (fuzzy match for variations)
    if title:
        title_words = set(title.lower().split())
        c.execute("SELECT title FROM posted_tools")
        for row in c.fetchall():
            if row[0]:
                existing_words = set(row[0].lower().split())
                # If 80% of words match, consider it duplicate
                if title_words and len(title_words.intersection(existing_words)) / len(title_words) > 0.8:
                    return True

    # Check external URL match
    if external_url:
        c.execute("SELECT COUNT(*) FROM posted_tools WHERE external_url = ?", (external_url,))
        if c.fetchone()[0] > 0:
            return True

    # Enhanced description similarity check
    if description and len(description) > 50:
        # Check multiple parts of description for better duplicate detection
        desc_parts = [
            description[:100],  # Beginning
            description[len(description)//4:len(description)//4+100],  # Quarter
            description[len(description)//2:len(description)//2+100]   # Middle
        ]

        c.execute("SELECT description FROM posted_tools")
        for row in c.fetchall():
            if row[0] and len(row[0]) > 50:
                existing_desc = row[0]
                for part in desc_parts:
                    if part in existing_desc or existing_desc[:100] in description:
                        return True

    return False