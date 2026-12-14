"""Compatibility entry point. Prefer python -m src.init_db."""
from src.init_db import init_db


if __name__ == "__main__":
    init_db()
