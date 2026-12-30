"""Thread-safe SQLite storage for settings, gesture mappings, calibration, and history."""

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import (
    DB_PATH,
    DEFAULT_CALIBRATION,
    DEFAULT_MAPPINGS,
    DEFAULT_SETTINGS,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseManager:
    """Manages persistent application state in SQLite."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()
        self._seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gesture_mappings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gesture_id TEXT NOT NULL,
                    action_id TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS calibration (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gesture TEXT NOT NULL,
                    action TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.0,
                    executed INTEGER NOT NULL DEFAULT 0,
                    details TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS owner_face (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    embedding TEXT NOT NULL,
                    label TEXT NOT NULL DEFAULT 'Owner',
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def _seed_defaults(self) -> None:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, json.dumps(value), now),
                )

            existing_mappings = conn.execute(
                "SELECT COUNT(*) FROM gesture_mappings"
            ).fetchone()[0]
            if existing_mappings == 0:
                for m in DEFAULT_MAPPINGS:
                    conn.execute(
                        """
                        INSERT INTO gesture_mappings
                        (gesture_id, action_id, enabled, description, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            m["gesture_id"],
                            m["action_id"],
                            1 if m["enabled"] else 0,
                            m["description"],
                            now,
                            now,
                        ),
                    )

            conn.execute(
                "INSERT OR IGNORE INTO calibration (id, data, updated_at) VALUES (1, ?, ?)",
                (json.dumps(DEFAULT_CALIBRATION), now),
            )
            conn.commit()

    def get_settings(self) -> Dict[str, Any]:
        result = dict(DEFAULT_SETTINGS)
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            for row in rows:
                try:
                    result[row["key"]] = json.loads(row["value"])
                except json.JSONDecodeError:
                    result[row["key"]] = row["value"]
        return result

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            for key, value in updates.items():
                if value is None or key not in DEFAULT_SETTINGS:
                    continue
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (key, json.dumps(value), now),
                )
            conn.commit()
        return self.get_settings()

    def reset_settings(self) -> Dict[str, Any]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM settings")
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (key, json.dumps(value), now),
                )
            conn.commit()
        return self.get_settings()

    def get_mappings(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, gesture_id, action_id, enabled, description, created_at, updated_at "
                "FROM gesture_mappings ORDER BY id ASC"
            ).fetchall()
            return [
                {
                    "id": row["id"],
                    "gesture_id": row["gesture_id"],
                    "action_id": row["action_id"],
                    "enabled": bool(row["enabled"]),
                    "description": row["description"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in rows
            ]

    def create_mapping(
        self,
        gesture_id: str,
        action_id: str,
        enabled: bool = True,
        description: str = "",
    ) -> Dict[str, Any]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO gesture_mappings
                (gesture_id, action_id, enabled, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (gesture_id, action_id, 1 if enabled else 0, description, now, now),
            )
            conn.commit()
            mapping_id = cur.lastrowid
        return {
            "id": mapping_id,
            "gesture_id": gesture_id,
            "action_id": action_id,
            "enabled": enabled,
            "description": description,
            "created_at": now,
            "updated_at": now,
        }

    def update_mapping(
        self, mapping_id: int, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM gesture_mappings WHERE id = ?", (mapping_id,)
            ).fetchone()
            if not row:
                return None
            gesture_id = updates.get("gesture_id", row["gesture_id"])
            action_id = updates.get("action_id", row["action_id"])
            enabled = (
                updates["enabled"]
                if "enabled" in updates and updates["enabled"] is not None
                else bool(row["enabled"])
            )
            description = updates.get("description", row["description"])
            conn.execute(
                """
                UPDATE gesture_mappings
                SET gesture_id = ?, action_id = ?, enabled = ?, description = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    gesture_id,
                    action_id,
                    1 if enabled else 0,
                    description,
                    now,
                    mapping_id,
                ),
            )
            conn.commit()
        return {
            "id": mapping_id,
            "gesture_id": gesture_id,
            "action_id": action_id,
            "enabled": enabled,
            "description": description,
            "created_at": row["created_at"],
            "updated_at": now,
        }

    def delete_mapping(self, mapping_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM gesture_mappings WHERE id = ?", (mapping_id,)
            )
            conn.commit()
            return cur.rowcount > 0

    def reset_mappings(self) -> List[Dict[str, Any]]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM gesture_mappings")
            for m in DEFAULT_MAPPINGS:
                conn.execute(
                    """
                    INSERT INTO gesture_mappings
                    (gesture_id, action_id, enabled, description, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m["gesture_id"],
                        m["action_id"],
                        1 if m["enabled"] else 0,
                        m["description"],
                        now,
                        now,
                    ),
                )
            conn.commit()
        return self.get_mappings()

    def get_calibration(self) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT data, updated_at FROM calibration WHERE id = 1"
            ).fetchone()
            if not row:
                return dict(DEFAULT_CALIBRATION)
            data = json.loads(row["data"])
            data.setdefault("calibrated_at", row["updated_at"])
            return data

    def update_calibration(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        current = self.get_calibration()
        for k, v in updates.items():
            if v is not None:
                current[k] = v
        current["calibrated_at"] = now
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO calibration (id, data, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    data = excluded.data,
                    updated_at = excluded.updated_at
                """,
                (json.dumps(current), now),
            )
            conn.commit()
        return current

    def log_activity(
        self,
        gesture: str,
        action: str,
        mode: str,
        confidence: float = 0.0,
        executed: bool = False,
        details: str = "",
    ) -> Dict[str, Any]:
        ts = _now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO activity_logs
                (gesture, action, mode, confidence, executed, details, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (gesture, action, mode, float(confidence), 1 if executed else 0, details, ts),
            )
            # Keep last 500 entries so DB stays compact
            conn.execute(
                """
                DELETE FROM activity_logs
                WHERE id NOT IN (
                    SELECT id FROM activity_logs ORDER BY id DESC LIMIT 500
                )
                """
            )
            conn.commit()
            entry_id = cur.lastrowid
        return {
            "id": entry_id,
            "gesture": gesture,
            "action": action,
            "mode": mode,
            "confidence": round(float(confidence), 3),
            "executed": executed,
            "details": details,
            "timestamp": ts,
        }

    def get_activity_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(limit, 500))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, gesture, action, mode, confidence, executed, details, timestamp "
                "FROM activity_logs ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
            return [
                {
                    "id": row["id"],
                    "gesture": row["gesture"],
                    "action": row["action"],
                    "mode": row["mode"],
                    "confidence": round(float(row["confidence"]), 3),
                    "executed": bool(row["executed"]),
                    "details": row["details"],
                    "timestamp": row["timestamp"],
                }
                for row in rows
            ]

    def clear_activity_logs(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM activity_logs")
            conn.commit()

    def save_owner_face(self, embedding: List[float], label: str = "Owner") -> Dict[str, Any]:
        now = _now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO owner_face (id, embedding, label, updated_at)
                VALUES (1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    embedding = excluded.embedding,
                    label = excluded.label,
                    updated_at = excluded.updated_at
                """,
                (json.dumps([float(v) for v in embedding]), label, now),
            )
            conn.commit()
        return {"enrolled": True, "label": label, "updated_at": now}

    def get_owner_face(self) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT embedding, label, updated_at FROM owner_face WHERE id = 1"
            ).fetchone()
            if not row:
                return None
            try:
                emb = json.loads(row["embedding"])
                if not isinstance(emb, list) or len(emb) == 0:
                    return None
                return {
                    "embedding": [float(v) for v in emb],
                    "label": row["label"],
                    "updated_at": row["updated_at"],
                }
            except Exception:
                return None

    def clear_owner_face(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM owner_face")
            conn.commit()
