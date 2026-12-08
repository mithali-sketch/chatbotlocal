import json
from main import app, chat_endpoint, add_event, health_check, get_all_events, ChatRequest, EventModel

def run_tests():
    # 1. Health check
    h = health_check()
    print("Health check:", h)
    assert h["status"] == "online"
    assert h["events_count"] >= 20

    # 2. Get all events & verify route fields
    evts = get_all_events()
    assert len(evts) >= 20
    for e in evts:
        assert "how_to_reach" in e, f"Missing how_to_reach in {e['id']}"
        assert "map_url" in e, f"Missing map_url in {e['id']}"
        assert "bus" in e["how_to_reach"], f"Missing bus in {e['id']}"
    print("All 20 events verified with complete tourist route & map data!")

    # 3. Chat endpoint test (General Query)
    req = ChatRequest(message="Kambala races")
    res = chat_endpoint(req)
    print("Chat reply snippet:", res.reply[:60], "...")
    assert len(res.events) > 0

    # 4. Route Query test for Tourists
    req_route = ChatRequest(message="How to reach Sasihithlu beach")
    res_route = chat_endpoint(req_route)
    print("Route query reply snippet:", res_route.reply[:100], "...")
    assert len(res_route.events) > 0
    assert "Sasihithlu" in res_route.events[0]["venue"] or "Sasihithlu" in res_route.events[0]["title"]
    assert "how_to_reach" in res_route.events[0]
    print("Tourist route query successfully answered with transit details!")

    # 5. Add event test with route
    new_evt = EventModel(
        title="Test CEC Hackathon 2026",
        category="College Fests & Tech",
        date="2026-11-30",
        time="9:00 AM - 5:00 PM",
        venue="Canara Engineering College",
        area="Benjanapadavu",
        entry_fee="Free",
        landmark="Near Main Gate",
        description="A live demo test event"
    )
    added = add_event(new_evt)
    assert added["event"]["map_url"] is not None
    assert "how_to_reach" in added["event"]
    print("Added event auto-generated map URL and transit tips successfully!")

    # Cleanup
    with open("events.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    data = [e for e in data if e["title"] != "Test CEC Hackathon 2026"]
    with open("events.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print("\n✓ ALL ENDPOINT & TOURIST ROUTE TESTS PASSED 100%!")

if __name__ == "__main__":
    run_tests()
