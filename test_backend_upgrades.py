import json
from main import (
    load_events,
    retrieve_events_with_reply,
    add_event,
    EventModel,
    extract_price_number,
    health_check
)

def test_backend_logic():
    print("1. Loading events.json...")
    events = load_events()
    print(f"   -> Loaded {len(events)} events.")
    assert len(events) >= 20

    print("2. Testing health_check...")
    h = health_check()
    assert h["status"] == "online"
    assert h["events_count"] >= 20
    print(f"   -> Success: Health check reports {h['events_count']} events.")

    print("3. Testing extract_price_number...")
    assert extract_price_number("Free") == 0
    assert extract_price_number("Free Entry (Registration Required)") == 0
    assert extract_price_number("₹150") == 150
    assert extract_price_number("₹200 per entry") == 200
    print("   -> Success: Price extraction works correctly.")

    print("4. Testing Smart Filter: 'under 200'...")
    reply, results, act, tid = retrieve_events_with_reply("events under 200", events)
    print(f"   -> Found {len(results)} events under ₹200. Reply: {reply[:60]}...")
    assert len(results) > 0
    for r in results:
        p = extract_price_number(r.get("entry_fee", ""))
        assert p is not None and p <= 200

    print("5. Testing Smart Filter: 'beach' alias...")
    reply, results, act, tid = retrieve_events_with_reply("beach", events)
    print(f"   -> Found {len(results)} beach events. Reply: {reply[:60]}...")
    assert len(results) > 0
    assert any("sasihithlu" in e["area"].lower() or "panambur" in e["area"].lower() for e in results)

    print("6. Testing Smart Filter: 'cec' and 'college' aliases...")
    reply, results, act, tid = retrieve_events_with_reply("how to reach cec", events)
    print(f"   -> Route to CEC found: {results[0]['title']}")
    assert len(results) == 1
    assert "CEC" in results[0]["title"] or "Canara" in results[0]["venue"]
    assert "how_to_reach" in results[0]
    assert "bus" in results[0]["how_to_reach"]

    print("7. Testing Save-to-Plan Intent: 'can you save the cec event'...")
    reply, results, act, tid = retrieve_events_with_reply("can you save the cec event", events)
    assert act == "save_to_plan"
    assert tid == "evt-06"
    assert "CEC HackWave" in results[0]["title"]
    print("   -> Success: Save-to-plan trigger detected and mapped to event evt-06!")

    print("8. Testing Ticket Info Intent: 'know about the tickets for cec event'...")
    reply, results, act, tid = retrieve_events_with_reply("know about the tickets for cec event", events)
    assert "Ticket & Registration Details" in reply
    print("   -> Success: Ticket guidance generated for CEC!")

    print("9. Testing POST /events logic (add_event)...")
    test_evt = EventModel(
        title="Mangaluru Coastal Seafood Fiesta",
        category="Food",
        date="2026-11-29",
        time="12:00 PM - 10:00 PM",
        venue="Panambur Beach Shoreline",
        area="Panambur",
        entry_fee="Free Entry",
        landmark="Near Panambur Lighthouse",
        description="A massive open-air seafood extravaganza featuring authentic Mangalorean Anjal fry, Kane masala, and Marwai sukka."
    )
    res = add_event(test_evt)
    assert res["success"] is True
    added_id = res["event"]["id"]
    print(f"   -> Added new event successfully with ID: {added_id}")

    # Reload events and verify searchability
    refreshed_events = load_events()
    assert any(e["id"] == added_id for e in refreshed_events)

    # Search for newly added event
    reply, results, act, tid = retrieve_events_with_reply("Seafood Fiesta", refreshed_events)
    assert len(results) >= 1
    assert any(e["id"] == added_id for e in results)
    print(f"   -> Success: Newly added event '{added_id}' found in results!")

    # Clean up test event
    with open("events.json", "r", encoding="utf-8") as f:
        clean_evts = json.load(f)
    clean_evts = [e for e in clean_evts if e["id"] != added_id]
    with open("events.json", "w", encoding="utf-8") as f:
        json.dump(clean_evts, f, indent=2, ensure_ascii=False)

    print("10. Testing Event-Day Reminder Intent: 'remind me that day if i forget by giving a notification saying you have this event today'...")
    r_reply, r_results, r_act, r_tid = retrieve_events_with_reply(
        "remind me that day if i forget by giving a notification saying you have this event today for kola", 
        events
    )
    assert r_act == "set_reminder"
    assert "evt-03" == r_tid
    assert "You have this event today" in r_reply
    print("   -> Success: Reminder intent parsed, action set_reminder assigned, exact notification text matched!")

    print("11. Testing Specific Event Q&A: 'what time does kambala start?' and 'what is daiva kola?'...")
    q_reply, q_results, q_act, q_tid = retrieve_events_with_reply("what time does kambala start?", events)
    assert len(q_results) == 1
    assert "Timings & Schedule for Pilikula" in q_reply
    assert "8:30 AM" in q_reply
    print("   -> Success: Specific timing question answered directly!")

    q_kola, q_kola_res, _, _ = retrieve_events_with_reply("what is daiva kola?", events)
    assert len(q_kola_res) == 1
    assert "About Tulunadu Daiva Nema & Bootha Kola" in q_kola
    assert "sacred" in q_kola.lower()
    print("   -> Success: Specific event 'about/what is' question answered directly!")

    # 12. Test Attavar & Proximity Kola Search
    print("12. Testing Attavar Kola Proximity Search...")
    reply_kola, results_kola, action_kola, extra_kola = retrieve_events_with_reply(
        "is there any other kola happening around attavar or any place", events
    )
    assert "Attavar" in reply_kola, "Expected reply to mention Attavar"
    assert "Bolar" in reply_kola or "Mangaladevi" in reply_kola, "Expected nearby Kola recommendation at Bolar/Mangaladevi"
    assert len(results_kola) >= 2, "Expected at least 2 nearby Kola events"
    print(f"   -> Success: Proximity search resolved! Found {len(results_kola)} nearby Kola events.")

    # 13. Test College Directory Breakdown & Fees
    print("13. Testing College Events & Fees Directory...")
    reply_col, results_col, action_col, extra_col = retrieve_events_with_reply(
        "which college has what events and what are the fees entry when is wat events", events
    )
    assert "Canara Engineering College" in reply_col or "NITK" in reply_col or "College" in reply_col
    assert "Fee" in reply_col or "Entry" in reply_col or "₹" in reply_col
    assert len(results_col) >= 4, "Expected college events directory results"
    print(f"   -> Success: College events directory formatted! Found {len(results_col)} college events.")

    # 14. Test Initial Event Inquiry (Pamphlet returned ONCE)
    print("14. Testing Initial Event Inquiry (Pamphlet shown once)...")
    reply_init, results_init, act_init, tid_init = retrieve_events_with_reply(
        "tell me about kola", events, current_event_id=None, already_shown_events=[]
    )
    assert tid_init == "evt-03" or "evt-03" in [e["id"] for e in results_init]
    assert len(results_init) >= 1, "Expected pamphlet card on initial inquiry"
    print("   -> Success: Initial event inquiry returned event card.")

    # 15. Test Follow-up Question Context & Pamphlet Suppression (Dress Code)
    print("15. Testing Follow-up Question (Dress code, no duplicate pamphlet)...")
    reply_f1, results_f1, act_f1, tid_f1 = retrieve_events_with_reply(
        "what is the dress code?", events, current_event_id="evt-03", already_shown_events=["evt-03"]
    )
    assert "dress" in reply_f1.lower() or "attire" in reply_f1.lower() or "footwear" in reply_f1.lower()
    assert len(results_f1) == 0, f"Expected 0 pamphlet cards on follow-up question, got {len(results_f1)}"
    print("   -> Success: Follow-up answered about Kola dress code with 0 duplicate pamphlets!")

    # 16. Test Follow-up Question (Photography & Deities, no duplicate pamphlet)
    print("16. Testing Follow-up Question (Photography rules, no duplicate pamphlet)...")
    reply_f2, results_f2, act_f2, tid_f2 = retrieve_events_with_reply(
        "can we take photos?", events, current_event_id="evt-03", already_shown_events=["evt-03"]
    )
    assert "photo" in reply_f2.lower() or "flash" in reply_f2.lower() or "camera" in reply_f2.lower()
    assert len(results_f2) == 0, f"Expected 0 pamphlet cards on follow-up question, got {len(results_f2)}"
    print("   -> Success: Follow-up answered about photography rules with 0 duplicate pamphlets!")

    print("\nALL BACKEND & UPGRADE TESTS PASSED 100%!")

if __name__ == "__main__":
    test_backend_logic()
