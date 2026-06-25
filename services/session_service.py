import time
import json
import sqlite3
import os
import logging
from typing import List
from datetime import datetime, timezone, timedelta

# Definisikan zona waktu WIB (UTC+7) agar reset kuota sesuai waktu lokal, bukan UTC server
WIB_TZ = timezone(timedelta(hours=7))

from config import MAX_CONTEXT_MESSAGES, SESSION_TTL_SECONDS, DAILY_TOKEN_LIMIT

logger = logging.getLogger(__name__)

# File database akan disimpan di folder utama (bot-telegram/)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "chat_sessions.db")

def _get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _init_db():
    try:
        with _get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    user_id INTEGER PRIMARY KEY,
                    history TEXT NOT NULL,
                    last_updated REAL NOT NULL
                )
            """)
            cursor = conn.execute("PRAGMA table_info(user_quotas)")
            columns = [col["name"] for col in cursor.fetchall()]
            
            if columns and "keterangan" not in columns:
                # Migrasi dari tabel lama ke tabel baru (ledger format)
                conn.execute("ALTER TABLE user_quotas RENAME TO user_quotas_old")
                conn.execute("""
                    CREATE TABLE user_quotas (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        used_tokens INTEGER,
                        last_reset_date TEXT NOT NULL,
                        keterangan TEXT
                    )
                """)
                conn.execute("""
                    INSERT INTO user_quotas (user_id, used_tokens, last_reset_date, keterangan)
                    SELECT user_id, used_tokens, last_reset_date, 'Kumulatif Lama'
                    FROM user_quotas_old
                """)
                conn.execute("DROP TABLE user_quotas_old")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_quotas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    used_tokens INTEGER,
                    last_reset_date TEXT NOT NULL,
                    keterangan TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id INTEGER PRIMARY KEY,
                    profile_text TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ai_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    raw_reply TEXT
                )
            """)
            conn.commit()
    except Exception as e:
        logger.error(f"Gagal inisialisasi database: {e}")

# Inisialisasi database otomatis saat module dipanggil
_init_db()

async def get_history(user_id: int) -> List[dict]:
    """Retrieve chat history for a user from SQLite, handling TTL expiration."""
    try:
        with _get_connection() as conn:
            cursor = conn.execute("SELECT history, last_updated FROM sessions WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            
            if not row:
                return []
                
            # Cek apakah session expired
            if time.time() - row["last_updated"] > SESSION_TTL_SECONDS:
                await clear_history(user_id)
                return []
                
            return json.loads(row["history"])
    except Exception as e:
        logger.error(f"Error membaca history dari DB: {e}")
        return []

async def append_message(user_id: int, role: str, content: str) -> None:
    """Append a message to user's history and enforce max context length."""
    
    # GUARDRAIL ANTI-KOSONG: Jangan pernah menyimpan pesan kosong/blank ke history
    # Ini mencegah "hallucination loop" di mana AI membaca memori kosongnya sendiri dan ikut-ikutan jadi kosong.
    if not content or not str(content).strip():
        logger.warning(f"Guardrail aktif: Mencegah pesan kosong disimpan ke history untuk user_id: {user_id}, role: {role}")
        return
        
    try:
        with _get_connection() as conn:
            cursor = conn.execute("SELECT history, last_updated FROM sessions WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            
            # Inisialisasi awal atau reset jika expired
            if not row or (time.time() - row["last_updated"] > SESSION_TTL_SECONDS):
                history = []
            else:
                history = json.loads(row["history"])
                
            history.append({"role": role, "content": content})
            
            # Batasi jumlah pesan maksimal untuk menghemat memori
            if len(history) > MAX_CONTEXT_MESSAGES:
                history = history[-MAX_CONTEXT_MESSAGES:]
                
            history_json = json.dumps(history)
            current_time = time.time()
            
            # Gunakan REPLACE INTO (insert baru jika belum ada, atau update jika sudah ada)
            conn.execute("""
                REPLACE INTO sessions (user_id, history, last_updated)
                VALUES (?, ?, ?)
            """, (user_id, history_json, current_time))
            
            conn.commit()
    except Exception as e:
        logger.error(f"Error menulis history ke DB: {e}")

async def clear_history(user_id: int) -> None:
    """Clear chat history for a user from database."""
    try:
        with _get_connection() as conn:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.commit()
    except Exception as e:
        logger.error(f"Error menghapus dari DB: {e}")

async def get_remaining_quota(user_id: int) -> int:
    # Gunakan waktu WIB untuk pengecekan tanggal
    today = datetime.now(WIB_TZ).strftime('%Y-%m-%d')
    try:
        with _get_connection() as conn:
            row = conn.execute("SELECT SUM(used_tokens) as total FROM user_quotas WHERE user_id = ? AND last_reset_date = ?", (user_id, today)).fetchone()
            total_used = row["total"] if row and row["total"] else 0
            return max(0, DAILY_TOKEN_LIMIT - total_used)
    except Exception as e:
        logger.error(f"Error mengecek kuota: {e}")
        return DAILY_TOKEN_LIMIT

async def deduct_quota(user_id: int, amount: int, keterangan: str = "Unspecified"):
    # Gunakan waktu WIB untuk update tanggal
    today = datetime.now(WIB_TZ).strftime('%Y-%m-%d')
    try:
        with _get_connection() as conn:
            conn.execute("""
                INSERT INTO user_quotas (user_id, used_tokens, last_reset_date, keterangan)
                VALUES (?, ?, ?, ?)
            """, (user_id, amount, today, keterangan))
            conn.commit()
    except Exception as e:
        logger.error(f"Error memotong kuota: {e}")

async def reset_all_quotas():
    # Menghapus catatan hari ini untuk mereset kuota kembali penuh
    today = datetime.now(WIB_TZ).strftime('%Y-%m-%d')
    try:
        with _get_connection() as conn:
            conn.execute("DELETE FROM user_quotas WHERE last_reset_date = ?", (today,))
            conn.commit()
    except Exception as e:
        logger.error(f"Error reset all quotas: {e}")

async def get_user_profile(user_id: int) -> str:
    """Retrieve long term RAG profile facts for user."""
    try:
        with _get_connection() as conn:
            row = conn.execute("SELECT profile_text FROM user_profiles WHERE user_id = ?", (user_id,)).fetchone()
            if row:
                return row["profile_text"]
            return ""
    except Exception as e:
        logger.error(f"Error membaca profile dari DB: {e}")
        return ""

async def append_user_profile(user_id: int, new_fact: str):
    """Append a new fact to the user's long term RAG profile."""
    try:
        with _get_connection() as conn:
            row = conn.execute("SELECT profile_text FROM user_profiles WHERE user_id = ?", (user_id,)).fetchone()
            if row and row["profile_text"]:
                # Cegah duplikasi sederhana
                if new_fact.lower() in row["profile_text"].lower():
                    return
                updated_profile = row["profile_text"] + "\n- " + new_fact
            else:
                updated_profile = "- " + new_fact
                
            conn.execute("""
                REPLACE INTO user_profiles (user_id, profile_text)
                VALUES (?, ?)
            """, (user_id, updated_profile))
            conn.commit()
    except Exception as e:
        logger.error(f"Error menulis profile ke DB: {e}")

async def log_ai_response(user_id: int, raw_reply: str):
    """Log raw AI response to SQLite for debugging empty replies."""
    try:
        with _get_connection() as conn:
            conn.execute("""
                INSERT INTO ai_logs (user_id, raw_reply)
                VALUES (?, ?)
            """, (user_id, raw_reply))
            conn.commit()
    except Exception as e:
        logger.error(f"Error menulis log AI ke DB: {e}")
