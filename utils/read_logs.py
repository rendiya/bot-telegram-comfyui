import sqlite3
import os

def read_logs():
    try:
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'chat_sessions.db')
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT timestamp, raw_reply FROM ai_logs ORDER BY id DESC LIMIT 10")
        rows = cur.fetchall()
        
        if not rows:
            print("Belum ada log AI di dalam database.")
            return
            
        print("=== 5 LOG AI TERAKHIR ===")
        for i, row in enumerate(rows, 1):
            timestamp, reply = row
            print(f"\n[{i}] Waktu: {timestamp}")
            print(f"Isi Raw Reply: {repr(reply)}")
            print("-" * 50)
            
    except sqlite3.Error as e:
        print(f"Error membaca database: {e}")
    except Exception as e:
        print(f"Terjadi kesalahan: {e}")

if __name__ == '__main__':
    read_logs()
