import base64
import json
import os
from dataclasses import dataclass, field

BASE_URL = "https://api.spacetraders.io/v2"
RATE_LIMIT_PER_SECOND = 2
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2
TOKEN_FILE = os.path.join(os.path.dirname(__file__), "TokenList.csv")
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


@dataclass
class AgentConfig:
    symbol: str
    token: str
    strategy: str = "mining"        # mining | trading | contract | expansion
    reserve_credits: int = 50_000


def _decode_agent_symbol(token: str) -> str:
    """Extract the agent identifier from a JWT payload without verification."""
    try:
        payload_b64 = token.split(".")[1]
        # Pad to a multiple of 4
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        return payload.get("identifier", "UNKNOWN")
    except Exception:
        return "UNKNOWN"


def load_tokens(token_file: str = TOKEN_FILE) -> dict[str, str]:
    """
    Parse TokenList.csv and return {agent_symbol: token}.
    Expected format per line: <agent_symbol>,<JWT>
    """
    tokens: dict[str, str] = {}
    with open(token_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(",", 1)
            if len(parts) != 2:
                continue
            symbol, jwt = parts[0].strip(), parts[1].strip()
            if not jwt.startswith("eyJ"):
                continue  # doesn't look like a JWT, skip
            tokens[symbol] = jwt
    return tokens


def load_agent_configs(token_file: str = TOKEN_FILE) -> list[AgentConfig]:
    """Return a list of AgentConfig objects, one per token in the file."""
    return [AgentConfig(symbol=sym, token=tok) for sym, tok in load_tokens(token_file).items()]


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)
