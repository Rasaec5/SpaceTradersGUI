"""
Contracts module — full contract lifecycle helpers.
"""
import logging

from api_client import SpaceTradersClient
from models import Contract, DeliverItem

logger = logging.getLogger(__name__)


def list_contracts(client: SpaceTradersClient) -> list[Contract]:
    contracts = []
    page = 1
    while True:
        data = client.get("/my/contracts", params={"page": page, "limit": 20})
        batch = data["data"]
        contracts.extend(Contract.from_dict(c) for c in batch)
        meta = data.get("meta", {})
        if len(contracts) >= meta.get("total", len(contracts)):
            break
        page += 1
    return contracts


def get_contract(client: SpaceTradersClient, contract_id: str) -> Contract:
    data = client.get(f"/my/contracts/{contract_id}")
    return Contract.from_dict(data["data"])


def accept_contract(client: SpaceTradersClient, contract_id: str) -> Contract:
    data = client.post(f"/my/contracts/{contract_id}/accept")
    contract = Contract.from_dict(data["data"]["contract"])
    logger.info("[%s] Accepted contract %s (payout: +%d cr on accept, +%d cr on fulfill)",
                client.agent_symbol, contract_id,
                contract.terms.payment.on_accepted,
                contract.terms.payment.on_fulfilled)
    return contract


def deliver_cargo(client: SpaceTradersClient, contract_id: str, ship_symbol: str,
                  trade_symbol: str, units: int) -> dict:
    data = client.post(f"/my/contracts/{contract_id}/deliver", {
        "shipSymbol": ship_symbol,
        "tradeSymbol": trade_symbol,
        "units": units,
    })
    logger.info("[%s] Delivered %dx %s for contract %s",
                client.agent_symbol, units, trade_symbol, contract_id)
    return data["data"]


def fulfill_contract(client: SpaceTradersClient, contract_id: str) -> dict:
    data = client.post(f"/my/contracts/{contract_id}/fulfill")
    payment = data["data"].get("agent", {}).get("credits", "?")
    logger.info("[%s] Fulfilled contract %s! Credits now: %s",
                client.agent_symbol, contract_id, payment)
    return data["data"]


# ---------------------------------------------------------------------------
# Analysis helpers
# ---------------------------------------------------------------------------

def get_active_contract(contracts: list[Contract]) -> Contract | None:
    """Return the first accepted, unfulfilled contract."""
    return next((c for c in contracts if c.accepted and not c.fulfilled), None)


def get_best_unaccepted(contracts: list[Contract],
                         preferred_type: str = None) -> Contract | None:
    """
    Return the most valuable unaccepted contract.
    preferred_type: filter to PROCUREMENT | TRANSPORT | TRANSFER if set.
    Scores by total payout / estimated delivery difficulty.
    """
    unaccepted = [c for c in contracts if not c.accepted and not c.fulfilled]
    if preferred_type:
        filtered = [c for c in unaccepted if c.type == preferred_type.upper()]
        if filtered:
            unaccepted = filtered

    if not unaccepted:
        return None

    def score(c: Contract) -> float:
        total_units = sum(d.units_required for d in c.terms.deliver)
        if total_units == 0:
            return c.total_payout
        return c.total_payout / total_units

    return max(unaccepted, key=score)


def get_remaining_deliveries(contract: Contract) -> list[DeliverItem]:
    """Return deliver items that still need units."""
    return [d for d in contract.terms.deliver if d.units_remaining > 0]
