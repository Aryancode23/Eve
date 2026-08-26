#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Knowledge Memory — Long-Term Knowledge Store
==============================================

Persistent entity-relationship memory for Eve.

Stores structured knowledge like:
    Rahul → music_preference → Arijit Singh
    User  → birthday        → March 15
    Mummy → relation         → mother

ARCHITECTURE
------------
- SQLite-backed persistent storage
- Entity-relation-value triples with categories
- Context-based recall (fuzzy text matching)
- Access tracking for relevance ranking
- Does NOT import voice.py or eve_brain.py
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


# ====================================================================
# KnowledgeStore
# ====================================================================

class KnowledgeStore:
    """Persistent entity-relationship knowledge memory.

    Each piece of knowledge is an (entity, relation, value) triple
    stored in SQLite with category tagging and access tracking.

    Categories: user_preferences, contacts, facts, learned_info
    """

    VALID_CATEGORIES = ("user_preferences", "contacts", "facts", "learned_info", "general")

    def __init__(self, db_path: str = "knowledge.db"):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    # ---- Database setup ----

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    value TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    confidence REAL DEFAULT 1.0,
                    created_at REAL,
                    updated_at REAL,
                    last_accessed REAL,
                    access_count INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_knowledge_entity
                ON knowledge(entity COLLATE NOCASE)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_knowledge_category
                ON knowledge(category)
            """)
            conn.commit()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ---- Store ----

    def store(self, entity: str, relation: str, value: str,
              category: str = "general", confidence: float = 1.0) -> int:
        """Store a knowledge triple. Updates if (entity, relation) already exists.

        Returns the row ID.
        """
        entity = entity.strip()
        relation = relation.strip().lower()
        value = value.strip()
        if category not in self.VALID_CATEGORIES:
            category = "general"

        now = time.time()
        with self._lock:
            with self._connect() as conn:
                # Check existing
                row = conn.execute(
                    "SELECT id FROM knowledge WHERE entity=? COLLATE NOCASE AND relation=? COLLATE NOCASE",
                    (entity, relation),
                ).fetchone()

                if row:
                    conn.execute(
                        "UPDATE knowledge SET value=?, category=?, confidence=?, updated_at=? WHERE id=?",
                        (value, category, confidence, now, row["id"]),
                    )
                    conn.commit()
                    return row["id"]
                else:
                    cur = conn.execute(
                        "INSERT INTO knowledge (entity, relation, value, category, confidence, created_at, updated_at, last_accessed, access_count) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
                        (entity, relation, value, category, confidence, now, now, now),
                    )
                    conn.commit()
                    return cur.lastrowid

    def store_many(self, triples: List[Tuple[str, str, str, str]]) -> int:
        """Store multiple (entity, relation, value, category) triples. Returns count stored."""
        count = 0
        for t in triples:
            if len(t) >= 3:
                cat = t[3] if len(t) > 3 else "general"
                self.store(t[0], t[1], t[2], cat)
                count += 1
        return count

    # ---- Recall ----

    def recall(self, entity: str, relation: str = None) -> List[Dict]:
        """Recall knowledge for an entity. If relation given, returns specific match.

        Bumps access_count on every recall.
        """
        with self._connect() as conn:
            if relation:
                rows = conn.execute(
                    "SELECT * FROM knowledge WHERE entity=? COLLATE NOCASE AND relation=? COLLATE NOCASE",
                    (entity.strip(), relation.strip().lower()),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM knowledge WHERE entity=? COLLATE NOCASE ORDER BY access_count DESC",
                    (entity.strip(),),
                ).fetchall()

            results = [dict(r) for r in rows]

            # Bump access count
            now = time.time()
            for r in rows:
                conn.execute(
                    "UPDATE knowledge SET access_count = access_count + 1, last_accessed=? WHERE id=?",
                    (now, r["id"]),
                )
            conn.commit()

        return results

    def recall_value(self, entity: str, relation: str) -> Optional[str]:
        """Shortcut: recall a single value string, or None."""
        results = self.recall(entity, relation)
        return results[0]["value"] if results else None

    def recall_by_context(self, text: str, limit: int = 5) -> List[Dict]:
        """Find knowledge entries matching words in the given text.

        Uses keyword overlap matching against entity and value fields.
        """
        words = set(re.findall(r'\b[a-zA-Z\u0900-\u097F]{2,}\b', text.lower()))
        if not words:
            return []

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge ORDER BY access_count DESC"
            ).fetchall()

        scored = []
        for row in rows:
            r = dict(row)
            combined = f"{r['entity']} {r['relation']} {r['value']}".lower()
            combined_words = set(re.findall(r'\b[a-zA-Z\u0900-\u097F]{2,}\b', combined))
            overlap = len(words & combined_words)
            if overlap > 0:
                scored.append((overlap, r))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        """Search knowledge by substring match on entity, relation, or value."""
        q = f"%{query.strip()}%"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge WHERE entity LIKE ? OR relation LIKE ? OR value LIKE ? "
                "ORDER BY access_count DESC LIMIT ?",
                (q, q, q, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_related(self, entity: str) -> List[Dict]:
        """Get all entities related to this entity (via value references)."""
        with self._connect() as conn:
            # Find where entity appears as value too
            rows = conn.execute(
                "SELECT * FROM knowledge WHERE value=? COLLATE NOCASE OR entity=? COLLATE NOCASE "
                "ORDER BY access_count DESC",
                (entity.strip(), entity.strip()),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- Category queries ----

    def list_by_category(self, category: str, limit: int = 20) -> List[Dict]:
        """List all knowledge in a category."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge WHERE category=? ORDER BY updated_at DESC LIMIT ?",
                (category, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_entities(self) -> List[str]:
        """Get all unique entity names."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT entity FROM knowledge ORDER BY entity"
            ).fetchall()
        return [r["entity"] for r in rows]

    # ---- Forget ----

    def forget(self, entity: str, relation: str = None) -> int:
        """Delete knowledge. If relation given, delete specific triple; else all for entity.

        Returns number of rows deleted.
        """
        with self._lock:
            with self._connect() as conn:
                if relation:
                    cur = conn.execute(
                        "DELETE FROM knowledge WHERE entity=? COLLATE NOCASE AND relation=? COLLATE NOCASE",
                        (entity.strip(), relation.strip().lower()),
                    )
                else:
                    cur = conn.execute(
                        "DELETE FROM knowledge WHERE entity=? COLLATE NOCASE",
                        (entity.strip(),),
                    )
                conn.commit()
                return cur.rowcount

    def clear_all(self) -> int:
        """Delete all knowledge. Returns count deleted."""
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute("DELETE FROM knowledge")
                conn.commit()
                return cur.rowcount

    # ---- Stats ----

    @property
    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) as c FROM knowledge").fetchone()
        return row["c"]

    def get_stats(self) -> Dict:
        """Summary statistics."""
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) as c FROM knowledge").fetchone()["c"]
            categories = conn.execute(
                "SELECT category, COUNT(*) as c FROM knowledge GROUP BY category"
            ).fetchall()
            entities = conn.execute("SELECT COUNT(DISTINCT entity) as c FROM knowledge").fetchone()["c"]
            most_accessed = conn.execute(
                "SELECT entity, relation, value, access_count FROM knowledge ORDER BY access_count DESC LIMIT 5"
            ).fetchall()
        return {
            "total": total,
            "entities": entities,
            "categories": {r["category"]: r["c"] for r in categories},
            "most_accessed": [dict(r) for r in most_accessed],
        }

    # ---- Agent integration ----

    def format_for_agent(self, context_text: str = "", limit: int = 8) -> str:
        """Build a knowledge context string for the agent/planner prompt.

        If context_text is given, returns context-relevant knowledge.
        Otherwise returns most-accessed knowledge.
        """
        if context_text:
            items = self.recall_by_context(context_text, limit)
        else:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM knowledge ORDER BY access_count DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            items = [dict(r) for r in rows]

        if not items:
            return ""

        lines = []
        for item in items:
            lines.append(f"- {item['entity']} → {item['relation']}: {item['value']}")
        return "Known facts:\n" + "\n".join(lines)

    def format_for_prompt(self) -> str:
        """Short summary of all knowledge for the planner prompt."""
        stats = self.get_stats()
        if stats["total"] == 0:
            return ""
        lines = []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT entity, relation, value FROM knowledge ORDER BY access_count DESC LIMIT 10"
            ).fetchall()
        for r in rows:
            lines.append(f"- {r['entity']} → {r['relation']}: {r['value']}")
        return "Eve's knowledge:\n" + "\n".join(lines)
