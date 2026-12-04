"""Create backend/.env from .env.example with a freshly generated JWT secret.

Never overwrites an existing .env. Usage:  python -m scripts.init_env
"""
import secrets
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def main() -> int:
    env, example = BACKEND / ".env", BACKEND / ".env.example"
    if env.exists():
        print(f"{env} already exists — leaving it unchanged.")
        return 0
    lines = []
    for line in example.read_text(encoding="utf-8").splitlines():
        if line.startswith("JWT_SECRET_KEY="):
            line = f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}"
        lines.append(line)
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    env.chmod(0o600)
    print(f"Created {env} with a random JWT secret. Review DATABASE_URL before continuing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
