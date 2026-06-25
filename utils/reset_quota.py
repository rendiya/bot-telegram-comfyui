import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "chat_sessions.db")

def reset_all_quotas():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Reset used_tokens ke 0 untuk semua user
        cursor.execute("UPDATE user_quotas SET used_tokens = 0")
        conn.commit()
        
        print("✅ Berhasil! Semua kuota user telah di-reset menjadi 1000.")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    reset_all_quotas()
