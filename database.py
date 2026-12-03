
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "chat_history.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT 'New Chat',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Products table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT DEFAULT '',
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                image_url TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


        # Preserve old conversations
        connection.execute("""
            INSERT OR IGNORE INTO conversations (id, owner_id, title)
            SELECT DISTINCT session_id, 'legacy', 'Previous conversation'
            FROM messages
        """)


def create_conversation(conversation_id, owner_id):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO conversations (id, owner_id, title)
            VALUES (?, ?, 'New Chat')
        """, (conversation_id, owner_id))


def conversation_exists(conversation_id, owner_id):
    with get_connection() as connection:
        row = connection.execute("""
            SELECT id
            FROM conversations
            WHERE id = ? AND owner_id = ?
        """, (conversation_id, owner_id)).fetchone()

    return row is not None


def list_conversations(owner_id, limit=30):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT c.id, c.title, c.created_at, c.updated_at
            FROM conversations c
            WHERE c.owner_id = ?
            AND EXISTS (
                SELECT 1
                FROM messages m
                WHERE m.session_id = c.id
            )
            ORDER BY c.updated_at DESC
            LIMIT ?
        """, (owner_id, limit)).fetchall()

    return [dict(row) for row in rows]


def get_history(conversation_id, limit=100):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT role, content
            FROM messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (conversation_id, limit)).fetchall()

    return [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(rows)
    ]


def save_message(conversation_id, role, content):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        """, (conversation_id, role, content))

        if role == "user":
            conversation = connection.execute("""
                SELECT title
                FROM conversations
                WHERE id = ?
            """, (conversation_id,)).fetchone()

            if conversation and conversation["title"] == "New Chat":
                title = content[:45].strip()

                if len(content) > 45:
                    title += "..."

                connection.execute("""
                    UPDATE conversations
                    SET title = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (title or "New Chat", conversation_id))

        connection.execute("""
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (conversation_id,))


def clear_history(conversation_id):
    with get_connection() as connection:
        connection.execute("""
            DELETE FROM messages
            WHERE session_id = ?
        """, (conversation_id,))

        connection.execute("""
            DELETE FROM conversations
            WHERE id = ?
        """, (conversation_id,))


def delete_conversation(conversation_id, owner_id):
    with get_connection() as connection:

        # First verify that this conversation belongs to the user.
        row = connection.execute("""
            SELECT id
            FROM conversations
            WHERE id = ? AND owner_id = ?
        """, (conversation_id, owner_id)).fetchone()

        if row is None:
            return False

        # Delete its messages.
        connection.execute("""
            DELETE FROM messages
            WHERE session_id = ?
        """, (conversation_id,))

        # Delete the conversation.
        connection.execute("""
            DELETE FROM conversations
            WHERE id = ? AND owner_id = ?
        """, (conversation_id, owner_id))

        return True

def get_products():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM products
            ORDER BY id DESC
        """).fetchall()

    return [dict(row) for row in rows]


def add_product(name, category, description, price, stock, image_url=""):
    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO products
            (name, category, description, price, stock, image_url)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, category, description, price, stock, image_url))

        return cursor.lastrowid


def update_product(product_id, name, category, description,
                   price, stock, image_url=""):
    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE products
            SET name = ?,
                category = ?,
                description = ?,
                price = ?,
                stock = ?,
                image_url = ?
            WHERE id = ?
        """, (
            name, category, description,
            price, stock, image_url, product_id
        ))

        return cursor.rowcount > 0


def delete_product(product_id):
    with get_connection() as connection:
        cursor = connection.execute("""
            DELETE FROM products
            WHERE id = ?
        """, (product_id,))

        return cursor.rowcount > 0

