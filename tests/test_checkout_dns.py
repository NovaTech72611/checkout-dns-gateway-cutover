import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parents[1]))

from src.checkout_dns import InfraiDns, InfraiError, RecordChange, prepare_checkout_cutover


def test_checkout_record_uses_server_zone_id():
    client = Mock()
    client.zone_id.return_value = "zone-42"

    result = prepare_checkout_cutover(client, "shop.example.com", "checkout.edge.example.net")

    assert result["zone_id"] == "zone-42"
    client.upsert_record.assert_called_once_with(
        "zone-42",
        RecordChange("CNAME", "checkout", "checkout.edge.example.net"),
    )


def test_zone_id_rejects_empty_lookup_result():
    client = InfraiDns.__new__(InfraiDns)
    client._request = Mock(return_value={"ok": True, "data": {"zone_id": ""}})

    try:
        client.zone_id("shop.example.com")
    except InfraiError as error:
        assert error.code == "INVALID_RESPONSE"
    else:
        raise AssertionError("empty zone_id should be rejected")
