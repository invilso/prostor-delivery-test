from collections import defaultdict


class ScanConflictError(Exception):
    pass


def record_scan(delivery: dict, scan: dict) -> bool:
    scans = delivery["scans"]
    existing = scans.get(scan["scan_id"])
    if existing is not None:
        if existing != scan:
            raise ScanConflictError
        return False

    scans[scan["scan_id"]] = scan
    return True


def build_summary(delivery: dict) -> dict:
    expected = delivery["expected"]
    received: dict[str, int] = defaultdict(int)
    for scan in delivery["scans"].values():
        received[scan["sku"]] += scan["quantity"]

    items = []
    for sku in sorted(expected.keys() | received.keys()):
        expected_quantity = expected.get(sku, 0)
        received_quantity = received.get(sku, 0)
        items.append({
            "sku": sku,
            "expected": expected_quantity,
            "received": received_quantity,
            "delta": received_quantity - expected_quantity,
        })
    return {"complete": all(item["delta"] == 0 for item in items), "items": items}
