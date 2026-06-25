import sqlite3
import os
from datetime import datetime, timezone, timedelta
from config import DAILY_TOKEN_LIMIT

WIB_TZ = timezone(timedelta(hours=7))
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "chat_sessions.db")

def check_quotas():
    if not os.path.exists(DB_PATH):
        print(f"❌ Database tidak ditemukan: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        today = datetime.now(WIB_TZ).strftime('%Y-%m-%d')
        
        print("="*85)
        print(f"{f'STATISTIK PENGGUNAAN TOKEN HARI INI ({today})':^85}")
        print("="*85)
        
        # Ambil seluruh transaksi hari ini
        cursor.execute('''
            SELECT id, user_id, used_tokens, keterangan
            FROM user_quotas 
            WHERE last_reset_date = ? 
            ORDER BY id DESC
        ''', (today,))
        
        rows = cursor.fetchall()
        
        if not rows:
            print("Belum ada transaksi pemakaian token hari ini.")
        else:
            print(f"{'Log ID':<8} | {'User ID':<15} | {'Tokens':<8} | {'Keterangan'}")
            print("-" * 85)
            for row in rows:
                log_id = row[0]
                user_id = row[1]
                used_tokens = row[2]
                keterangan = row[3]
                
                print(f"#{log_id:<7} | {str(user_id):<15} | {str(used_tokens):<8} | {keterangan}")
                
        print("="*85)
                
    except sqlite3.OperationalError as e:
        print(f"❌ Error membaca database: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    check_quotas()
