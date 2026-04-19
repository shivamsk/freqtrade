from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Awaitable


class AlertType(Enum):
    PRICE_ABOVE = "price_above"
    PRICE_BELOW = "price_below"
    TRAILING_STOP = "trailing_stop"


@dataclass
class Alert:
    id: int
    symbol: str
    alert_type: AlertType
    label: str
    target: float = 0.0          # used by PRICE_ABOVE / PRICE_BELOW
    trail_pct: float = 0.0       # used by TRAILING_STOP
    highest_price: float = 0.0   # internal ratchet for TRAILING_STOP
    active: bool = True


class AlertEngine:
    def __init__(self):
        self._alerts: list[Alert] = []
        self._fired_ids: set[int] = set()

    def load(self, alerts: list[Alert]):
        self._alerts = alerts

    def add(self, alert: Alert):
        self._alerts.append(alert)

    def check(self, symbol: str, price: float) -> list[str]:
        messages = []
        for alert in self._alerts:
            if not alert.active or alert.symbol != symbol or alert.id in self._fired_ids:
                continue

            if alert.alert_type == AlertType.TRAILING_STOP:
                if price > alert.highest_price:
                    alert.highest_price = price
                trail_stop = alert.highest_price * (1 - alert.trail_pct / 100)
                if price <= trail_stop:
                    messages.append(
                        f"*TRAILING STOP HIT* — {symbol}\n"
                        f"Price: ${price:,.2f} | Stop: ${trail_stop:,.2f}\n"
                        f"Label: {alert.label}"
                    )
                    self._fired_ids.add(alert.id)

            elif alert.alert_type == AlertType.PRICE_ABOVE and price >= alert.target:
                messages.append(
                    f"*TP HIT* — {symbol}\n"
                    f"Price: ${price:,.2f} ≥ Target: ${alert.target:,.2f}\n"
                    f"Label: {alert.label}"
                )
                self._fired_ids.add(alert.id)

            elif alert.alert_type == AlertType.PRICE_BELOW and price <= alert.target:
                messages.append(
                    f"*STOP HIT* — {symbol}\n"
                    f"Price: ${price:,.2f} ≤ Target: ${alert.target:,.2f}\n"
                    f"Label: {alert.label}"
                )
                self._fired_ids.add(alert.id)

        return messages
