import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "chat_sessions.db")

def reset_database():
    print("="*60)
    print(f"{'⚠️ PERINGATAN RESET DATABASE ⚠️':^60}")
    print("="*60)
    print("Kamu akan MENGHAPUS SELURUH ISI DATABASE secara permanen!")
    print("Ini termasuk:")
    print("- Seluruh riwayat percakapan (Sessions)")
    print("- Seluruh kuota dan log pemakaian token (Quotas)")
    print("- Seluruh data profil jangka panjang user (RAG Profiles)")
    print("- Seluruh riwayat AI log")
    print("="*60)
    
    konfirmasi = input("Ketik 'YAKIN' (huruf besar) untuk melanjutkan penghapusan: ")
    
    if konfirmasi.strip() == 'YAKIN':
        if os.path.exists(DB_PATH):
            try:
                os.remove(DB_PATH)
                print("\n✅ Proses Berhasil! Database telah dihapus total.")
                print("Database baru yang benar-benar bersih akan otomatis dibuat ketika bot dinyalakan kembali.")
            except PermissionError:
                print("\n❌ GAGAL: File database sedang dikunci atau digunakan oleh sistem.")
                print("TIPS: Pastikan kamu sudah MEMATIKAN script bot utama (tekan Ctrl+C di terminal bot) sebelum melakukan reset ini.")
            except Exception as e:
                print(f"\n❌ Error tidak terduga saat mencoba menghapus: {e}")
        else:
            print("\n✅ File database tidak ditemukan. Sepertinya database memang sudah dalam keadaan kosong/bersih.")
    else:
        print("\n❌ Proses DIBATALKAN. Database aman dan tidak disentuh.")

if __name__ == "__main__":
    reset_database()
