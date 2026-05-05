"""FreightFlow ERP 启动脚本。"""
import subprocess
import sys
import os


def main():
    print("=" * 50)
    print("  FreightFlow ERP - 国际物流货代管理系统")
    print("=" * 50)

    # Check if seed data exists
    db_path = "freightflow.db"
    if not os.path.exists(db_path):
        print("\n[1/3] Seeding database with demo data...")
        result = subprocess.run([sys.executable, "seed.py"], cwd=os.path.dirname(os.path.abspath(__file__)))
        if result.returncode != 0:
            print("Warning: Seed script failed, starting anyway.")

    print("\n[2/3] Starting FastAPI server...")
    print("[FreightFlow] API docs: http://localhost:8000/docs")
    print("[FreightFlow] Health check: http://localhost:8000/api/health")
    print("\n[3/3] Ready!\n")

    # Start uvicorn
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload",
    ])


if __name__ == "__main__":
    main()
