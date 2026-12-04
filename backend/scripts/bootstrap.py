"""One-shot setup: .env (if missing) → migrate → seed → train → score.

Usage:  python -m scripts.bootstrap [--skip-training]
"""
import argparse
import subprocess
import sys


def run(*args: str) -> None:
    print(f"\n$ {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, *args], check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-training", action="store_true", help="Reuse an existing model artifact")
    args = parser.parse_args()
    run("-m", "scripts.init_env")
    run("-m", "alembic", "upgrade", "head")
    run("-m", "scripts.seed", "--reset")
    if not args.skip_training:
        run("-m", "scripts.train_model")
    run("-m", "scripts.score")
    print("\nBootstrap complete. Start the API with: uvicorn app.main:app --reload --port 8000")
    return 0


if __name__ == "__main__":
    sys.exit(main())
