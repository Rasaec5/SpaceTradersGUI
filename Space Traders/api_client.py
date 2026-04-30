import time
import logging
from datetime import datetime, timezone
from typing import Any

import requests

from config import BASE_URL, MAX_RETRIES, RETRY_BACKOFF_SECONDS

logger = logging.getLogger(__name__)


class SpaceTradersError(Exception):
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class CooldownError(SpaceTradersError):
    def __init__(self, expiration: str):
        self.expiration = expiration
        super().__init__(4000, f"Ship on cooldown until {expiration}")


class TransitError(SpaceTradersError):
    def __init__(self, arrival: str):
        self.arrival = arrival
        super().__init__(4214, f"Ship in transit until {arrival}")


# Error codes that should be retried automatically
_RETRYABLE_HTTP = {429, 500, 502, 503, 504}

# API error codes that indicate a state mismatch (not retryable without action)
_STATE_ERRORS = {4228, 4236}  # not in orbit, not docked


class SpaceTradersClient:
    def __init__(self, token: str, agent_symbol: str):
        self.token = token
        self.agent_symbol = agent_symbol
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        self._last_request_time: float = 0.0
        self._min_interval: float = 1.0 / 2  # 2 req/s

    # ------------------------------------------------------------------
    # Public request methods
    # ------------------------------------------------------------------

    def get(self, path: str, params: dict = None) -> dict:
        return self._request("GET", path, params=params)

    def post(self, path: str, body: dict = None) -> dict:
        return self._request("POST", path, json=body or {})

    def patch(self, path: str, body: dict = None) -> dict:
        return self._request("PATCH", path, json=body or {})

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _rate_limit(self):
        now = time.monotonic()
        elapsed = now - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.monotonic()

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = BASE_URL + path
        last_exc: Exception | None = None

        for attempt in range(1, MAX_RETRIES + 1):
            self._rate_limit()
            try:
                resp = self._session.request(method, url, timeout=15, **kwargs)
            except requests.RequestException as e:
                logger.warning("[%s] Request error (attempt %d): %s", self.agent_symbol, attempt, e)
                last_exc = e
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
                continue

            if resp.status_code == 429:
                retry_after = float(resp.headers.get("retry-after", RETRY_BACKOFF_SECONDS * attempt))
                logger.warning("[%s] Rate limited, waiting %.1fs", self.agent_symbol, retry_after)
                time.sleep(retry_after)
                continue

            if resp.status_code in {500, 502, 503, 504}:
                logger.warning("[%s] Server error %d (attempt %d)", self.agent_symbol, resp.status_code, attempt)
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
                continue

            # Parse JSON
            try:
                data = resp.json()
            except ValueError:
                raise SpaceTradersError(resp.status_code, resp.text)

            if not resp.ok:
                error = data.get("error", {})
                code = error.get("code", resp.status_code)
                message = error.get("message", "Unknown error")
                meta = error.get("data", {})

                if code == 4000:
                    expiration = meta.get("cooldown", {}).get("expiration", "")
                    raise CooldownError(expiration)
                if code == 4214:
                    arrival = meta.get("arrival", "")
                    raise TransitError(arrival)

                raise SpaceTradersError(code, message)

            return data

        if last_exc:
            raise last_exc
        raise SpaceTradersError(0, f"Failed after {MAX_RETRIES} attempts")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def wait_for_cooldown(self, ship_symbol: str):
        """Poll the cooldown endpoint and sleep until it expires."""
        try:
            data = self.get(f"/my/ships/{ship_symbol}/cooldown")
        except SpaceTradersError as e:
            if e.code == 204:  # no cooldown active
                return
            raise
        cooldown = data.get("data", {})
        expiration_str = cooldown.get("expiration")
        if not expiration_str:
            return
        expiration = datetime.fromisoformat(expiration_str.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        wait = (expiration - now).total_seconds()
        if wait > 0:
            logger.info("[%s] %s cooldown: waiting %.1fs", self.agent_symbol, ship_symbol, wait)
            time.sleep(wait + 0.5)

    def wait_for_arrival(self, arrival_str: str):
        """Sleep until a navigation arrival timestamp."""
        if not arrival_str:
            return
        arrival = datetime.fromisoformat(arrival_str.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        wait = (arrival - now).total_seconds()
        if wait > 0:
            logger.info("[%s] In transit: waiting %.1fs", self.agent_symbol, wait)
            time.sleep(wait + 0.5)
