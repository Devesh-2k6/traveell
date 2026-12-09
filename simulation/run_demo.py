"""Live end-to-end demo script against the running FastAPI server."""

import json
import httpx

BASE = "http://127.0.0.1:8000"


def main() -> None:
    client = httpx.Client(base_url=BASE, trust_env=False, timeout=15.0)
    print("=== 1. HEALTH CHECK ===")
    print(json.dumps(client.get("/health").json(), indent=2))

    print("\n=== 2. ADMIN LOGIN & INJECT 3-HOUR FLIGHT DELAY (TRIP 1, BOOKING 1) ===")
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@voyageguard.com", "password": "admin123"},
    ).json()
    admin_hdr = {"Authorization": f"Bearer {admin_login['access_token']}"}
    inj = client.post(
        "/api/admin/disruptions/inject",
        headers=admin_hdr,
        json={
            "trip_id": 1,
            "booking_id": 1,
            "disruption_type": "FLIGHT_DELAY",
            "delay_minutes": 180,
            "description": "3-hour weather delay on AF102 JFK -> CDG",
        },
    )
    print("Status:", inj.status_code)
    dis_data = inj.json()
    print(json.dumps(dis_data, indent=2))
    dis_id = dis_data["disruption_id"]

    print("\n=== 3. TRAVELLER (ALICE) RECEIVES MULTI-CHANNEL ALERTS (IN_APP, EMAIL, SMS) ===")
    alice_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    ).json()
    alice_hdr = {"Authorization": f"Bearer {alice_login['access_token']}"}
    notifs = client.get("/api/notifications", headers=alice_hdr).json()
    for n in [x for x in notifs if x["disruption_id"] == dis_id]:
        print(f"  [{n['channel']}] status={n['delivery_status']} | {n['subject']}")

    print("\n=== 4. REQUEST REBOOKING OPTIONS (STRATEGY: CHEAPEST) ===")
    rb = client.post(
        "/api/rebooking/options",
        headers=alice_hdr,
        json={"disruption_id": dis_id, "strategy": "CHEAPEST"},
    ).json()
    print(f"Rebooking #{rb['rebooking_id']} status={rb['rebooking_status']} strategy={rb['strategy_used']}")
    for idx, opt in enumerate(rb["options"], 1):
        print(f"  Option {idx}: {opt['title']} | ${opt['price']} | {opt['duration_minutes']}m")

    print("\n=== 5. ACCEPT TOP OPTION & VERIFY RECOVERY ===")
    top_opt = rb["options"][0]["option_id"]
    acc = client.post(
        f"/api/rebooking/{rb['rebooking_id']}/accept",
        headers=alice_hdr,
        json={"option_id": top_opt},
    ).json()
    print(json.dumps(acc, indent=2))

    print("\n=== 6. UPDATED SYSTEM METRICS ===")
    metrics = client.get("/api/metrics").json()
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
