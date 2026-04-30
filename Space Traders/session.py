"""
Session persistence — saves and restores per-ship strategy assignments
so the application picks up where it left off on restart.

Saved format:
  {
    "SHIP-1": {"strategy": "mining",  "params": {...}},
    "SHIP-2": {"strategy": "trading", "params": {...}},
    ...
  }
"""
import json
import logging
import os

from config import DATA_DIR

logger = logging.getLogger(__name__)

SESSION_FILE = os.path.join(DATA_DIR, "session.json")


def save_session(assignments: dict):
    """
    Persist {ship_symbol: {strategy: str, params: dict}} to disk.
    Called on clean shutdown so the next startup can restore state.
    """
    try:
        os.makedirs(os.path.dirname(SESSION_FILE), exist_ok=True)
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump(assignments, f, indent=2)
        logger.info("Session saved — %d ship(s)", len(assignments))
    except OSError as e:
        logger.warning("Could not save session: %s", e)


def load_session() -> dict:
    """
    Load saved session.  Returns {} if file is missing or corrupt.
    """
    if not os.path.exists(SESSION_FILE):
        return {}
    try:
        with open(SESSION_FILE, encoding="utf-8") as f:
            data = json.load(f)
        logger.info("Session restored — %d ship(s)", len(data))
        return data
    except Exception as e:
        logger.warning("Could not load session: %s", e)
        return {}
