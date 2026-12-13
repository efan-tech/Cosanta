import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).parent / "data" / "jarvis_longterm.db"

MEMORY_CATEGORIES = (
    "personal",
    "project",
    "experience"
)


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def initialize_memory():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                memory_key TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT DEFAULT 'explicit',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(category, memory_key)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_category
            ON memories(category)
        """)

    print("Jarvis long-term memory initialized.")


def remember(category, key, content, source="explicit"):

    if category not in MEMORY_CATEGORIES:
        raise ValueError(
            f"Invalid category. Choose from {MEMORY_CATEGORIES}"
        )

    key = key.strip()
    content = content.strip()

    if not key or not content:
        raise ValueError("Memory key and content cannot be empty.")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO memories (
                category,
                memory_key,
                content,
                source,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT(category, memory_key)
            DO UPDATE SET
                content = excluded.content,
                source = excluded.source,
                updated_at = excluded.updated_at
        """, (
            category,
            key,
            content,
            source,
            now,
            now
        ))

    return True


def search_memories(query=None, category=None, limit=10):

    if category and category not in MEMORY_CATEGORIES:
        raise ValueError("Invalid memory category.")

    sql = "SELECT * FROM memories WHERE 1=1"
    params = []

    if category:
        sql += " AND category = ?"
        params.append(category)

    if query:
        import re

        stop_words = {
            "what", "who", "where", "when", "why", "how",
            "do", "does", "did", "you", "your", "i", "my",
            "me", "the", "is", "are", "about", "remember",
            "tell", "show", "please", "can", "could"
        }

        words = [
            word for word in re.findall(r"[a-zA-Z0-9_]+", query.lower())
            if len(word) > 2 and word not in stop_words
        ]

        if not words:
            return []

        conditions = []

        for word in words:
            conditions.append(
                "(memory_key LIKE ? OR content LIKE ?)"
            )
            params.extend([f"%{word}%", f"%{word}%"])

        sql += " AND (" + " OR ".join(conditions) + ")"

    sql += " ORDER BY updated_at DESC LIMIT ?"
    params.append(limit)

    with get_connection() as connection:
        rows = connection.execute(sql, params).fetchall()

    return [dict(row) for row in rows]

def get_all_memories(category=None):

    return search_memories(category=category, limit=1000)


def forget_memory(memory_id):

    with get_connection() as connection:

        cursor = connection.execute(
            "DELETE FROM memories WHERE id = ?",
            (memory_id,)
        )

    return cursor.rowcount > 0


def clear_memories(category=None):

    with get_connection() as connection:

        if category:
            if category not in MEMORY_CATEGORIES:
                raise ValueError("Invalid memory category.")

            cursor = connection.execute(
                "DELETE FROM memories WHERE category = ?",
                (category,)
            )

        else:
            cursor = connection.execute(
                "DELETE FROM memories"
            )

    return cursor.rowcount


def build_memory_context(query=None, limit=10):

    memories = search_memories(query=query, limit=limit)

    if not memories:
        return ""

    lines = [
        "IMPORTANT INFORMATION FROM JARVIS LONG-TERM MEMORY:"
    ]

    for memory in memories:

        lines.append(
            f"[{memory['category'].upper()}] "
            f"{memory['memory_key']}: "
            f"{memory['content']}"
        )

    return "\n".join(lines)

import re


def process_memory_command(text):

    text = text.strip()

    patterns = [
        r"^(?:jarvis[,\s]+)?remember that\s+(.+)",
        r"^(?:jarvis[,\s]+)?remember\s+(.+)",
        r"^(?:please\s+)?don't forget that\s+(.+)",
        r"^(?:please\s+)?do not forget that\s+(.+)"
    ]

    content = None

    for pattern in patterns:
        match = re.match(pattern, text, re.IGNORECASE)

        if match:
            content = match.group(1).strip()
            break

    if not content:
        return None

    if len(content) < 5:
        return None

    words = re.findall(r"[a-zA-Z0-9]+", content.lower())

    if not words:
        return None

    project_terms = [
        "project", "filmforge", "jarvis", "application",
        "software", "website", "app", "development"
    ]

    experience_terms = [
        "decided", "decision", "meeting", "yesterday",
        "agreed", "completed", "learned"
    ]

    if any(word in words for word in project_terms):
        category = "project"

    elif any(word in words for word in experience_terms):
        category = "experience"

    else:
        category = "personal"

    key = "_".join(words[:6])

    remember(
        category=category,
        key=key,
        content=content,
        source="voice_command"
    )

    return content

PENDING_FORGET = None


def handle_memory_management_command(text):
    global PENDING_FORGET

    text = text.strip()

    # STEP 1: Handle confirmation when forgetting
    if PENDING_FORGET is not None:
        answer = text.lower().strip(" .!?")

        if answer in ("yes", "yes please", "confirm", "delete it"):
            memory_id = PENDING_FORGET
            PENDING_FORGET = None

            if forget_memory(memory_id):
                return "I've deleted that memory."
            return "I couldn't find that memory to delete."

        if answer in ("no", "no thanks", "cancel", "keep it"):
            PENDING_FORGET = None
            return "Okay. I've kept that memory."

        return "Please say yes to delete it, or no to keep it."

    # STEP 2: List memories
    if any(phrase in text.lower() for phrase in (
        "list my memories",
        "what have you remembered",
        "what do you remember about me",
        "what have you saved about me",
        "show my memories"
    )):
        memories = get_all_memories()

        if not memories:
            return "I don't have any saved long-term memories yet."

        lines = ["Here is what I currently remember:"]

        for memory in memories:
            lines.append(
                f"Memory {memory['id']} - "
                f"{memory['category']}: {memory['content']}"
            )

        return "\n".join(lines)

    # STEP 3: Forget a memory
    forget_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:forget|delete|remove)\s+(?:about\s+)?(.+)",
        text,
        re.IGNORECASE
    )

    if forget_match:
        query = forget_match.group(1).strip()
        matches = search_memories(query=query, limit=10)

        if not matches:
            return "I couldn't find a matching memory."

        if len(matches) > 1:
            options = "\n".join(
                f"{i + 1}. {m['content']}"
                for i, m in enumerate(matches[:5])
            )
            return (
                "I found several possible memories. "
                "Please be more specific:\n" + options
            )

        memory = matches[0]
        PENDING_FORGET = memory["id"]

        return (
            f"I found this memory: {memory['content']}. "
            "Should I delete it? Please say yes or no."
        )
    # Update a specific memory using its ID
    id_update = re.match(
        r"^(?:jarvis[,\s]+)?update memory\s+(\d+)\s+to\s+(.+)",
        text,
        re.IGNORECASE
    )

    if id_update:
        memory_id = int(id_update.group(1))
        new_content = id_update.group(2).strip()

        memories = get_all_memories()
        memory = next(
            (m for m in memories if m["id"] == memory_id),
            None
        )

        if not memory:
            return "I couldn't find that memory ID."

        remember(
            category=memory["category"],
            key=memory["memory_key"],
            content=new_content,
            source="voice_update"
        )

        return "I've successfully updated that memory."

    # STEP 4: Update a memory
    update_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:update|change)\s+"
        r"(?:my\s+)?(.+?)\s+(?:to|with)\s+(.+)",
        text,
        re.IGNORECASE
    )

    if update_match:
        query = update_match.group(1).strip()
        new_content = update_match.group(2).strip()

        matches = search_memories(query=query, limit=10)

        if not matches:
            return "I couldn't find the memory you want to update."

        if len(matches) > 1:
            return (
                "I found several matching memories. "
                "Please make your update more specific."
            )

        memory = matches[0]

        remember(
            category=memory["category"],
            key=memory["memory_key"],
            content=new_content,
            source="voice_update"
        )

        return "I've updated that information in my long-term memory."

    # STEP 5: Recall a specific memory
    recall_match = re.match(
        r"^(?:jarvis[,\s]+)?(?:what do you remember about|"
        r"tell me what you know about|recall)\s+(.+)",
        text,
        re.IGNORECASE
    )

    if recall_match:
        query = recall_match.group(1).strip()
        memories = search_memories(query=query, limit=10)

        if not memories:
            return "I couldn't find anything about that in my long-term memory."

        return "\n".join(
            memory["content"] for memory in memories
        )

    return None
