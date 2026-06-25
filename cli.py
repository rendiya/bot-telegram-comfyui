import argparse
import subprocess
import sys
import os
import shutil

def migrate_files():
    """
    Auto-migrate scattered admin scripts into utils/cli/ folder
    and rewrite their internal relative paths.
    """
    root = os.path.abspath(os.path.dirname(__file__))
    cli_dir = os.path.join(root, "utils")
    os.makedirs(cli_dir, exist_ok=True)
    
    files_to_move = {
        "check_quota.py": "check_quota.py",
        "reset_db.py": "reset_db.py",
        "read_logs.py": "read_logs.py",
        "reset_quota.py": "reset_quota.py",
    }
    
    for src, dst in files_to_move.items():
        src_path = os.path.join(root, src)
        dst_path = os.path.join(cli_dir, dst)
        
        if os.path.exists(src_path) and not os.path.exists(dst_path):
            with open(src_path, "r", encoding="utf-8") as f:
                content = f.read()
                
            if "read_logs.py" in src:
                if "import os" not in content:
                    content = "import os\n" + content
                content = content.replace("'chat_sessions.db'", "os.path.join(os.path.dirname(os.path.dirname(__file__)), 'chat_sessions.db')")
                
            elif "check_quota.py" in src or "reset_db.py" in src or "reset_quota.py" in src:
                content = content.replace('os.path.dirname(__file__)', 'os.path.dirname(os.path.dirname(__file__))')

            with open(dst_path, "w", encoding="utf-8") as f:
                f.write(content)
                
            # Hapus file lama yang berserakan
            try:
                os.remove(src_path)
            except Exception:
                pass

def main():
    # 1. Bersihkan struktur folder secara otomatis jika belum
    migrate_files()

    # 2. Setup Argument Parser
    parser = argparse.ArgumentParser(
        description="🛠️ Bot Telegram Admin CLI",
        formatter_class=argparse.RawTextHelpFormatter
    )
    subparsers = parser.add_subparsers(dest="command", required=True, help="Perintah yang tersedia")
    
    subparsers.add_parser("check-quota", help="Tampilkan statistik penggunaan token hari ini")
    subparsers.add_parser("reset-db", help="Hapus seluruh database chat_sessions.db secara permanen")
    subparsers.add_parser("read-logs", help="Baca 10 log raw balasan LLM terakhir")
    subparsers.add_parser("reset-quota", help="Reset kuota token semua user kembali ke 1000")
    subparsers.add_parser("generate-dataset", help="Buat/Perbarui file dataset_lora.json untuk training")
    subparsers.add_parser("train-lora", help="Jalankan proses fine-tuning LoRA dengan Unsloth")

    # Tampilkan help jika tidak ada argumen
    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        sys.exit(1)

    args = parser.parse_args()
    
    cmd_map = {
        "check-quota": "check_quota.py",
        "reset-db": "reset_db.py",
        "read-logs": "read_logs.py",
        "reset-quota": "reset_quota.py",
        "generate-dataset": "generate_dataset.py",
        "train-lora": "train_lora.py"
    }
    
    script_name = cmd_map.get(args.command)
    if not script_name:
        sys.exit(1)
        
    script_path = os.path.join(os.path.dirname(__file__), "utils", script_name)
    
    if not os.path.exists(script_path):
        print(f"❌ Script tidak ditemukan di {script_path}")
        sys.exit(1)
        
    # 3. Eksekusi script dalam environment Python yang sama
    # Memasukkan direktori root ke PYTHONPATH agar config.py bisa di-import oleh script di dalam utils/cli/
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.dirname(__file__)
    
    print(f"🚀 Mengeksekusi command: {args.command} ...\n")
    try:
        subprocess.run([sys.executable, script_path], env=env, check=True)
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Proses berhenti dengan error code {e.returncode}")
    except KeyboardInterrupt:
        print("\n⏹️ Proses dibatalkan oleh user.")

if __name__ == "__main__":
    main()
