"""A small storefront workflow: issue a sign-in link, then email an order update."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class Order:
    order_id: str
    email: str
    status: str
    tracking_number: str | None = None


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = None if payload is None else json.dumps(payload).encode()
        request = Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except HTTPError as exc:
                status = exc.code
                envelope = json.loads(exc.read().decode())
            except (URLError, TimeoutError) as exc:
                if attempt == 2:
                    raise RuntimeError("Infrai transport failed") from exc
                time.sleep(2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429 and attempt < 2:
                time.sleep(2**attempt)
                continue
            return envelope
        raise RuntimeError("Infrai request did not complete")

    def create_user(self, email: str) -> str:
        result = self._request("POST", "/v1/auth/user/create", {
            "email": email,
            "name": "Storefront customer",
            "metadata": {"source": "checkout"},
            "mode": "default_vendor",
            "idempotency_key": f"customer:{email}",
        })
        return result["data"]["user_id"]

    def create_session(self, user_id: str) -> dict:
        return self._request("POST", "/v1/auth/session/create", {
            "user_id": user_id,
            "method": "magic_link",
            "require_mfa": False,
        })

    def send_email(self, to: str, subject: str, body: str) -> str:
        result = self._request("POST", "/v1/email/send", {"to": to, "subject": subject, "body": body})
        return result["data"]["message_id"]


def build_order_update(order: Order) -> tuple[str, str]:
    if order.status == "shipped":
        detail = f"Your order {order.order_id} is on the way. Tracking: {order.tracking_number or 'pending'}."
    elif order.status == "delivered":
        detail = f"Your order {order.order_id} was delivered. Your receipt is ready in your account."
    else:
        detail = f"Your order {order.order_id} is being prepared for fulfillment."
    return f"Order {order.order_id} update", detail


def send_order_update(client: InfraiClient, order: Order) -> str:
    subject, body = build_order_update(order)
    return client.send_email(order.email, subject, body)


def main() -> None:
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        raise SystemExit("Set INFRAI_API_KEY before running the storefront example.")
    recipient = os.environ.get("STOREFRONT_EMAIL")
    if not recipient:
        raise SystemExit("Set STOREFRONT_EMAIL before running the storefront example.")
    client = InfraiClient(api_key)
    order = Order("ORDER-1042", recipient, "shipped", "TRACK-1042")
    user_id = client.create_user(order.email)
    session = client.create_session(user_id)
    message_id = client.send_email(order.email, "Your sign-in link", "Open your secure sign-in link to view checkout and orders.")
    update_id = send_order_update(client, order)
    print(json.dumps({"session": session["data"], "sign_in_message_id": message_id, "order_update_message_id": update_id}))


if __name__ == "__main__":
    main()
