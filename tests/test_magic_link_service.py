import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.magic_link_service import Order, build_order_update


def test_shipped_order_includes_tracking_in_customer_update():
    subject, body = build_order_update(Order("ORDER-7", "buyer@example.com", "shipped", "TRACK-7"))
    assert subject == "Order ORDER-7 update"
    assert "TRACK-7" in body
