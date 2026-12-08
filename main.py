import sys
import os
import json
import re
import urllib.parse
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

# Automatic venv trampoline: If run with system Python, redirect to venv Python automatically
BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / "venv" / "Scripts" / "python.exe"
if __name__ == "__main__" and VENV_PYTHON.exists():
    try:
        current_exe = Path(sys.executable).resolve()
        target_exe = VENV_PYTHON.resolve()
        if current_exe != target_exe:
            import subprocess
            sys.exit(subprocess.call([str(target_exe)] + sys.argv))
    except Exception:
        pass

# Safe dotenv loader (won't crash if python-dotenv is not installed)
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ConfigDict

EVENTS_FILE = BASE_DIR / "events.json"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="WhatsUp Kudla: Local Events & Cultural Discovery Portal",
    description="Local Events & Cultural Discovery Platform for Mangaluru & Coastal Karnataka.",
    version="2.0.0"
)

# Enable CORS for full frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request / Response Schemas
class ChatRequest(BaseModel):
    message: str
    current_event_id: Optional[str] = None
    already_shown_events: Optional[List[str]] = None

class ChatResponse(BaseModel):
    reply: str
    events: List[Dict[str, Any]]
    action: Optional[str] = None
    target_event_id: Optional[str] = None

class EventModel(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str
    category: str
    date: str
    time: str
    venue: str
    area: str
    entry_fee: str
    landmark: str
    description: str
    map_url: Optional[str] = None
    how_to_reach: Optional[Dict[str, Any]] = None

# Backward compatibility alias
EventCreateModel = EventModel

# Load events from JSON
def load_events() -> List[Dict[str, Any]]:
    if not EVENTS_FILE.exists():
        return []
    try:
        with open(EVENTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

# Save events to JSON
def save_events(events: List[Dict[str, Any]]) -> bool:
    try:
        with open(EVENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Error saving events: {e}")
        return False

# Extract numeric price from entry_fee string (e.g. 'Free' -> 0, '₹150' -> 150)
def extract_price_number(fee_str: str) -> Optional[int]:
    if not fee_str:
        return None
    s = fee_str.lower().strip()
    if "free" in s or "zero" in s or "nil" in s:
        return 0
    matches = re.findall(r"\d+", s)
    if matches:
        try:
            return int(matches[0])
        except ValueError:
            return None
    return None

# Helper to match an event by common keywords or aliases
def find_target_event(query_lower: str, events: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    q = query_lower.strip()
    # 0. Exact title, exact ID, or exact venue match first
    for evt in events:
        eid = evt.get("id", "").lower()
        t = evt.get("title", "").lower()
        if eid == q or t == q:
            return evt

    # 1. Key explicit aliases (Evaluated first to avoid single-word collisions)
    if any(k in q for k in ["canrun", "can run", "canara marathon"]):
        return next((e for e in events if "canrun" in e.get("title","").lower()), None)
    if any(k in q for k in ["namma run", "aloysius marathon"]):
        return next((e for e in events if "namma run" in e.get("title","").lower()), None)
    if any(k in q for k in ["beach marathon", "karavali marathon", "sunset marathon"]):
        return next((e for e in events if "karavali" in e.get("title","").lower() or "beach sunset marathon" in e.get("title","").lower()), None)
    if any(k in q for k in ["lucky ali"]):
        return next((e for e in events if "lucky ali" in e.get("title","").lower()), None)
    if any(k in q for k in ["foss", "mangalorefoss"]):
        return next((e for e in events if "foss" in e.get("title","").lower()), None)
    if any(k in q for k in ["hanan", "soorya woods"]):
        return next((e for e in events if "hanan" in e.get("title","").lower()), None)
    if any(k in q for k in ["euphoria"]):
        return next((e for e in events if "euphoria" in e.get("title","").lower()), None)
    if any(k in q for k in ["cec", "canara", "hackwave", "hackathon"]) and not any(k in q for k in ["canrun", "can run"]):
        return next((e for e in events if "cec" in e.get("id","").lower() or "canara" in e.get("venue","").lower() or "canara" in e.get("title","").lower()), None)
    if any(k in q for k in ["kola", "bootha", "daiva", "nema", "panjurli", "guliga", "night show"]):
        return next((e for e in events if "kola" in e.get("title","").lower() or "nema" in e.get("title","").lower()), None)
    if any(k in q for k in ["kambala", "pilikula", "buffalo", "slush"]):
        return next((e for e in events if "kambala" in e.get("title","").lower() or "pilikula" in e.get("venue","").lower()), None)
    if any(k in q for k in ["yakshagana", "kateel mela", "bappanadu", "town hall"]):
        return next((e for e in events if "yakshagana" in e.get("title","").lower() or "town hall" in e.get("venue","").lower()), None)
    if any(k in q for k in ["kudroli", "gokarnanatheshwara", "deepotsava"]):
        return next((e for e in events if "kudroli" in e.get("venue","").lower() or "deepotsava" in e.get("title","").lower()), None)
    if any(k in q for k in ["pili", "pili parba", "tiger dance", "kadri ground"]):
        return next((e for e in events if "pili" in e.get("title","").lower() or "kadri ground" in e.get("venue","").lower()), None)
    if any(k in q for k in ["spindrift", "unplugged", "balmatta acoustic"]):
        return next((e for e in events if "spindrift" in e.get("venue","").lower()), None)
    if any(k in q for k in ["froth", "retro rock", "vinyl", "bejai"]):
        return next((e for e in events if "froth" in e.get("venue","").lower() or "retro rock" in e.get("title","").lower()), None)
    if any(k in q for k in ["nitk", "incident", "surathkal pro"]):
        return next((e for e in events if "nitk" in e.get("title","").lower() or "incident" in e.get("title","").lower()), None)
    if any(k in q for k in ["sahyadri", "synergia", "aerophilia", "drone"]):
        return next((e for e in events if "sahyadri" in e.get("venue","").lower() or "aerophilia" in e.get("title","").lower()), None)
    if any(k in q for k in ["composite", "st agnes", "coding sprint"]):
        return next((e for e in events if "composite" in e.get("title","").lower() or "agnes" in e.get("venue","").lower()), None)
    if any(k in q for k in ["comedy", "laugh riot", "standup", "stand-up"]):
        return next((e for e in events if "laugh riot" in e.get("title","").lower() or "comedy" in e.get("title","").lower()), None)
    if any(k in q for k in ["liquid lounge", "sufi", "folk fusion"]):
        return next((e for e in events if "liquid lounge" in e.get("venue","").lower() or "sufi" in e.get("title","").lower()), None)
    if any(k in q for k in ["sasihithlu", "surf", "surfing", "paddleboard"]):
        return next((e for e in events if "sasihithlu" in e.get("area","").lower() or "surf" in e.get("title","").lower()), None)
    if any(k in q for k in ["panambur", "kite", "kites"]):
        return next((e for e in events if "panambur" in e.get("area","").lower() or "kite" in e.get("title","").lower()), None)
    if any(k in q for k in ["tannirbhavi", "kayak", "mangrove"]):
        return next((e for e in events if "tannirbhavi" in e.get("area","").lower() or "kayak" in e.get("title","").lower()), None)
    if any(k in q for k in ["aloysius", "st. aloysius", "chapel", "fresco"]):
        return next((e for e in events if "aloysius" in e.get("venue","").lower() or "aloysius" in e.get("title","").lower()), None)
    if any(k in q for k in ["ghee roast", "car street", "ideal cafe", "gadbad"]):
        return next((e for e in events if "ghee roast" in e.get("title","").lower() or "car street" in e.get("venue","").lower()), None)
    if any(k in q for k in ["kori rotti", "food carnival"]):
        return next((e for e in events if "kori rotti" in e.get("title","").lower()), None)
    if any(k in q for k in ["heritage trail", "old kudla", "temple walk"]):
        return next((e for e in events if "heritage trail" in e.get("title","").lower() or "temple walk" in e.get("title","").lower()), None)

    # 2. Direct ID or full title/venue match
    for evt in events:
        eid = evt.get("id", "").lower()
        if eid and (eid == q or f" {eid} " in f" {q} "):
            return evt
        t = evt.get("title", "").lower()
        if t and len(t) > 6 and t in q:
            return evt
        v = evt.get("venue", "").lower()
        if v and len(v) > 6 and v in q:
            return evt
        
        # Check distinctive title words (excluding numbers, years, and generic terms)
        t_clean = re.sub(r"[^\w\s]", " ", t)
        for part in t_clean.split():
            if (len(part) >= 4 and not part.isdigit() and 
                part not in ["with", "fest", "live", "tour", "walk", "expo", "show", "free", "night", 
                             "beach", "college", "food", "marathon", "marathons", "run", "running", 
                             "mangalore", "mangaluru", "kudla", "annual", "state", "level", "conclave", 
                             "symposium", "national", "coastal", "tech", "technology", "cultural", 
                             "music", "dance", "event", "events", "festival", "challenge", "track", 
                             "traditional", "slush", "celebration", "international"]):
                if re.search(rf"\b{re.escape(part)}\b", q):
                    return evt

    return None

def should_include_event_card(evt_id: Optional[str], query_lower: str, already_shown: set) -> bool:
    if not evt_id:
        return False
    # If user explicitly asks to see/show the pamphlet, card, flyer, brochure, poster:
    if any(w in query_lower for w in ["pamphlet", "brochure", "card", "flyer", "poster", "show card", "show pamphlet", "show flyer", "show brochure", "show event"]):
        return True
    # If this event pamphlet was already shown in this conversation, DO NOT show it again:
    if evt_id in already_shown:
        return False
    # Show once when first introduced
    return True

# Smart Natural-Language Filters & Retrieval Logic
def retrieve_events_with_reply(
    query: str, 
    events: List[Dict[str, Any]],
    current_event_id: Optional[str] = None,
    already_shown_events: Optional[List[str]] = None
) -> Tuple[str, List[Dict[str, Any]], Optional[str], Optional[str]]:
    q = query.lower().strip()
    if not q:
        return ("Please enter a query or choose a category below to discover events in Kudla.", events, None, None)

    already_shown = set(already_shown_events or [])

    # Resolve context: either explicitly mentioned in query, or inherited from active conversation context
    explicit_target = find_target_event(q, events)
    context_target = next((e for e in events if e.get("id") == current_event_id), None) if current_event_id else None
    active_target = explicit_target or context_target

    # =========================================================================
    # 0. Strict Grounding Check: Unlisted Artists / Events / Entities
    # =========================================================================
    unlisted_keywords = [
        "coldplay", "justin bieber", "bieber", "taylor swift", "arijit", "arjit", 
        "diljit", "f1", "formula 1", "wonderla", "ipl", "sunburn", "tomorrowland", 
        "lollapalooza", "ed sheeran", "dua lipa", "shreya ghoshal", "bts"
    ]
    if any(k in q for k in unlisted_keywords):
        return ("I couldn't find any listed event in Mangaluru matching that.", [], None, None)

    # =========================================================================
    # 0B. Temporal Filter: Weekend Events (Clean One-by-One Numbered List)
    # =========================================================================
    if any(k in q for k in ["this weekend", "weekend", "week-end", "saturday and sunday"]):
        weekend_events = [e for e in events if e.get("date") in ["2026-12-05", "2026-12-06"]]
        if weekend_events:
            lines = [f"{i}. {e['title']} — {e['date']}, {e['time']} | {e['venue']} | {e['entry_fee']}" for i, e in enumerate(weekend_events, 1)]
            return ("\n".join(lines), weekend_events, None, None)
        else:
            return ("I couldn't find any listed event in Mangaluru matching that.", [], None, None)

    # =========================================================================
    # 0C. Temporal Filter: December Events / Concerts in December (Clean One-by-One)
    # =========================================================================
    if "december" in q and not explicit_target:
        if any(w in q for w in ["concert", "concerts", "music", "gig", "gigs", "live"]):
            dec_events = [
                e for e in events 
                if e.get("date", "").startswith("2026-12") and any(w in (e.get("category", "") + " " + e.get("title", "")).lower() for w in ["music", "concert", "live", "jam", "band", "acoustic"])
            ]
        else:
            dec_events = [e for e in events if e.get("date", "").startswith("2026-12")]
        if dec_events:
            lines = [f"{i}. {e['title']} — {e['date']}, {e['time']} | {e['venue']} | {e['entry_fee']}" for i, e in enumerate(dec_events, 1)]
            return ("\n".join(lines), dec_events, None, None)
        else:
            return ("I couldn't find any listed event in Mangaluru matching that.", [], None, None)

    # =========================================================================
    # 0D. Tech Events Filter (Clean One-by-One Numbered List)
    # =========================================================================
    if any(k in q for k in ["tech event", "tech events", "technology events", "hackathons", "hackathon", "foss", "open source", "coding battle"]) and not explicit_target:
        tech_events = [
            e for e in events 
            if any(k in (e.get("category","") + " " + e.get("title","") + " " + e.get("description","")).lower() 
                   for k in ["tech", "hackathon", "foss", "coding", "software", "linux", "aerospace"])
        ]
        if tech_events:
            lines = [f"{i}. {e['title']} — {e['date']}, {e['time']} | {e['venue']} | {e['entry_fee']}" for i, e in enumerate(tech_events, 1)]
            return ("\n".join(lines), tech_events, None, None)
        else:
            return ("I couldn't find any listed event in Mangaluru matching that.", [], None, None)
    # =========================================================================
    # A. Reminder / Notification Intent (e.g., "remind me that day if i forget by giving a notification saying you have this event today")
    # =========================================================================
    reminder_triggers = [
        "remind", "reminder", "reminders", "notify", "notification", "notifications",
        "alert me", "if i forget", "alert", "ping me", "warn me", "schedule reminder"
    ]
    is_reminder_query = any(w in q for w in reminder_triggers)

    if is_reminder_query:
        target_evt = explicit_target or context_target or find_target_event(q, events)
        if target_evt:
            title = target_evt.get("title", "")
            venue = target_evt.get("venue", "")
            area = target_evt.get("area", "")
            event_date = target_evt.get("date", "")
            time_str = target_evt.get("time", "")
            fee = target_evt.get("entry_fee", "Free")

            # Single-fact precision: if user strictly asked for the entry fee / price / ticket cost
            if any(w in q for w in ["entry fee", "what is the fee", "how much is", "what is the cost", "cost of", "ticket price"]):
                single_fee_reply = f"The entry fee for **{title}** is **{fee}**."
                card = [target_evt] if should_include_event_card(target_evt.get("id"), q, already_shown) else []
                return (single_fee_reply, card, None, target_evt.get("id"))
            landmark = target_evt.get("landmark", "")

            reply = (
                f"Namaskara! 🔔 **Event-Day Reminder Scheduled!**\n\n"
                f"I have set an active reminder for **{title}** so you won't miss it.\n\n"
                f"📢 **On {event_date}, you will receive this alert notification:**\n"
                f"👉 **'🔔 You have this event today: {title} at {venue} ({time_str})!'**\n\n"
                f"📅 **Event Date:** {event_date}\n"
                f"⏰ **Time:** {time_str}\n"
                f"📍 **Venue:** {venue}, {area} (Landmark: {landmark})\n"
                f"🎟️ **Entry:** {fee}\n\n"
                f"💡 **Note:** Even if you forget, WhatsUp Kudla will remind you right on that day via browser notification and top alert banner! You can manage your reminders anytime via the **🔔 Reminders** bell icon in the top header."
            )
            card = [target_evt] if should_include_event_card(target_evt.get("id"), q, already_shown) else []
            return (reply, card, "set_reminder", target_evt.get("id"))
        else:
            reply = (
                "Namaskara! 🔔 I can remind you on the day of **any event in Mangaluru**!\n\n"
                "When scheduled, I will notify you on the day of the event with:\n"
                "👉 **'🔔 You have this event today: [Event Title] at [Venue]!'**\n\n"
                "Tell me which event you want to be reminded of, for example:\n"
                "• *'Remind me about the CEC event'*\n"
                "• *'Remind me that day if I forget for Daiva Kola'*\n"
                "• *'Remind me about Kambala at Pilikula'*\n"
                "• *'Remind me about live music at Spindrift'*\n\n"
                "You can also click the **🔔 Remind Me** button on any of the events below:"
            )
            return (reply, events[:6], None, None)

    # =========================================================================
    # B. "Save to Plan" / Bookmark Intent (e.g., "can you save the cec event", "save the cec event", "add kola to my plan")
    # =========================================================================
    save_triggers = ["save", "bookmark", "add to plan", "add to my plan", "add to save plan", "save plan", "keep in plan", "put in plan", "save it", "save this"]
    is_save_intent = any(t in q for t in save_triggers) and not ("how to save" in q or "where is save" in q or "why save" in q)

    if is_save_intent:
        target_evt = explicit_target or context_target or find_target_event(q, events)
        if target_evt:
            reply = (
                f"Done! ⭐ I have automatically added **{target_evt.get('title')}** to your **My Weekend Plan**!\n\n"
                f"📅 **Date & Time:** {target_evt.get('date')} • {target_evt.get('time')}\n"
                f"📍 **Venue:** {target_evt.get('venue')}, {target_evt.get('area')}\n"
                f"🎟️ **Entry Fee / Tickets:** {target_evt.get('entry_fee')}\n\n"
                f"💡 **Tip:** You can save any other event anytime just by typing (e.g. *'Save Kola'*, *'Save Kambala'*, *'Save Spindrift'*), or by clicking the **'⭐ Save to Plan'** button on any event card. Open your full itinerary by clicking **'⭐ My Plan'** in the top header!"
            )
            card = [target_evt] if should_include_event_card(target_evt.get("id"), q, already_shown) else []
            return (reply, card, "save_to_plan", target_evt.get("id"))
        else:
            reply = (
                "Yes, absolutely! You can save **any event** directly to your personal Weekend Plan ⭐.\n\n"
                "Tell me which event you want to save, for example:\n"
                "• *'Can you save the CEC event?'*\n"
                "• *'Save the Daiva Kola event'*\n"
                "• *'Save Kambala to my plan'*\n"
                "• *'Save live music at Spindrift'*\n\n"
                "You can also click the **⭐ Save to Plan** button on any of the events below:"
            )
            return (reply, events[:6], None, None)

    # =========================================================================
    # C. Ticket / Pass / Pricing / Registration Intent (e.g., "know about the tickets for cec", "how much is ticket for kola")
    # =========================================================================
    ticket_triggers = [
        "ticket", "tickets", "entry fee", "pass", "passes", "price", "pricing", 
        "cost", "how much", "book", "booking", "how to buy", "registration fee", 
        "ticketed", "fare", "charges", "entry charge"
    ]
    is_ticket_query = any(w in q for w in ticket_triggers) and not any(r in q for r in ["route", "how to reach", "bus number", "direction"])

    if is_ticket_query:
        target_evt = explicit_target or context_target or find_target_event(q, events)
        if target_evt:
            eid = target_evt.get("id", "")
            title = target_evt.get("title", "")
            venue = target_evt.get("venue", "")
            area = target_evt.get("area", "")
            desc = target_evt.get("description", "")
            fee = target_evt.get("entry_fee", "Free")

            # Single-fact precision: if user strictly asked for the entry fee / price / ticket cost
            if any(w in q for w in ["entry fee", "what is the fee", "fee for", "how much is", "what is the cost", "cost of", "ticket price"]):
                single_fee_reply = f"The entry fee for **{title}** is **{fee}**."
                card = [target_evt] if should_include_event_card(target_evt.get("id"), q, already_shown) else []
                return (single_fee_reply, card, None, target_evt.get("id"))

            if "cec" in eid or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                ticket_details = (
                    f"Namaskara! 🎟️ Here are the **Ticket & Registration Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **{fee}** (Completely Free)\n"
                    f"• **Ticket Type:** Free Open Student Registration\n"
                    f"• **How to Register:** On-spot registration at Canara Engineering College (CEC) Main Auditorium entrance, or pre-register on the CEC fest website.\n"
                    f"• **Inclusions:** 24-hour hackathon floor access, high-speed Wi-Fi, snacks/meals for hackathon teams, industry mentoring, and certificates.\n"
                    f"• **ID Requirement:** Carry any valid college student ID card."
                )
            elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun"]):
                ticket_details = (
                    f"Namaskara! 🏃 Here are the **Registration & Category Details** for **{title}**:\n\n"
                    f"• **Entry Fee / Registration:** **{fee}**\n"
                    f"• **Categories:** 10K Endurance Challenge (₹500), 5K Timed Run (₹400), and 3K Fun Run (₹300).\n"
                    f"• **Kit Inclusions:** Official timing bib chip, dry-fit event running T-shirt, finisher medal, on-route hydration, and post-run coastal breakfast!\n"
                    f"• **Venue & Flag-off:** {venue}, {area} starting at {target_evt.get('time')}."
                )
            elif "kola" in title.lower() or "nema" in title.lower():
                ticket_details = (
                    f"Namaskara! 🙏 **No tickets are needed for Daiva Kola!**\n\n"
                    f"• **Entry Fee:** **100% Free** (Traditional Sacred Ritual)\n"
                    f"• **Tickets / Booking:** None required. Tulunadu's Bootha Kola / Daiva Nema is an ancient community spiritual ritual open to all respectful visitors.\n"
                    f"• **Seating & Atmosphere:** Open traditional seating around the Sri Kshetra Daivasthana premises all through the night.\n"
                    f"• **Prasada & Meals:** Sacred prasadam and night meals are distributed to all devotees."
                )
            elif "kambala" in title.lower() or "pilikula" in venue.lower():
                ticket_details = (
                    f"Namaskara! 🐃 Here are the **Ticket & Entry Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **{fee}** (Free Public Viewing)\n"
                    f"• **General Gallery:** Free open stands along the 145-meter dual slush tracks (Manjotti).\n"
                    f"• **VIP Passes:** Special passes are issued by Pilikula Development Authority for accredited media and official guests.\n"
                    f"• **Timing:** Runs from 8:30 AM to late night; local food stalls operate throughout."
                )
            elif "spindrift" in venue.lower():
                ticket_details = (
                    f"Namaskara! 🎸 Here are the **Ticket & Cover Charge Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **{fee}** per person\n"
                    f"• **Cover Benefit:** The ₹150 cover charge is fully redeemable for 1 complimentary craft brew or signature mocktail!\n"
                    f"• **Booking:** Direct walk-in at Spindrift Balmatta, or call ahead for stage-side table reservations.\n"
                    f"• **Policy:** 21+ valid government ID required for brewery seating."
                )
            elif "nitk" in title.lower() or "incident" in title.lower():
                ticket_details = (
                    f"Namaskara! 🎓 Here are the **Pass & Ticket Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **Free for NITK students** | **₹499 Pro-Show Concert Pass** for external college students and visitors.\n"
                    f"• **Day Events:** Free entry to literary competitions, tech exhibits, and street plays with student ID.\n"
                    f"• **Pass Counters:** Available at NITK Surathkal Main Gate booths and online via the Incident fest website."
                )
            elif "froth" in venue.lower():
                ticket_details = (
                    f"Namaskara! 🎵 Here are the **Ticket Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **{fee}**\n"
                    f"• **Cover Charge Adjustment:** The ₹200 cover charge is 100% adjusted against your food and beverage order at the garden cafe.\n"
                    f"• **Seating:** Walk-in first-come-first-served."
                )
            else:
                ticket_details = (
                    f"Namaskara! 🎟️ Here are the **Ticket & Entry Details** for **{title}**:\n\n"
                    f"• **Entry Fee:** **{fee}**\n"
                    f"• **Venue:** {target_evt.get('venue')}, {target_evt.get('area')}\n"
                    f"• **Access Method:** Direct entry at the venue gate / registration desk.\n"
                    f"• **Highlights:** {target_evt.get('description')}"
                )

            reply = (
                f"{ticket_details}\n\n"
                f"💡 Would you like me to save this to your weekend plan? Just say *'Save {target_evt.get('title').split(':')[0]}'* or click **⭐ Save to Plan** below!"
            )
            card = [target_evt] if should_include_event_card(target_evt.get("id"), q, already_shown) else []
            return (reply, card, None, target_evt.get("id"))
        else:
            reply = (
                "Namaskara! 🎟️ Here is the complete **Ticket & Entry Fee Guide** for events in Mangaluru (Kudla):\n\n"
                "🟢 **100% Free Entry Events (Zero Cost):**\n"
                "• **CEC HackWave 2026** at Canara Engineering College (Free Student Registration)\n"
                "• **Tulunadu Daiva Nema & Bootha Kola** (Sacred Public Ritual, Free Entry)\n"
                "• **Pilikula Traditional Kambala** (Free Public Slush-Track Viewing)\n"
                "• **Kateel Mela Yakshagana** at Town Hall (Free Cultural Drama)\n"
                "• **Sasihithlu Coastal Surfing Fest** (Free Beach Access)\n"
                "• **Kudroli Temple Deepotsava** (Free Temple Festival)\n\n"
                "🟡 **Cover Charge & Ticketed Events:**\n"
                "• **Spindrift Balmatta Live Music:** ₹150 (Includes 1 craft brew/mocktail coupon)\n"
                "• **Froth on Top Bejai Acoustic Night:** ₹200 (100% redeemable on food & drinks)\n"
                "• **NITK Incident 2026 Pro-Shows:** ₹499 Concert Pass (Free for NITK students)\n"
                "• **Pilikula Science Centre & 3D Planetarium:** ₹100 entry pass\n\n"
                "💡 Ask me about any specific event (e.g. *'Tickets for CEC'*, *'Tickets for Kola'*, *'Price for Spindrift'*) or say *'Can you save the CEC event'* to add it to your plan!"
            )
            return (reply, events, None, None)

    # =========================================================================
    # C. Route / Navigation / How to Reach Queries
    # =========================================================================
    route_triggers = ["reach", "route", "map", "direction", "directions", "bus", "auto", "travel", "navigate", "location", "way to", "get to", "get there", "where is", "how do i go", "how to go", "how can i reach"]
    is_route_query = any(w in q for w in route_triggers)

    if is_route_query:
        target_event = explicit_target or context_target or find_target_event(q, events)
        if target_event:
            how = target_event.get("how_to_reach", {})
            bus_info = how.get("bus", f"Frequent city buses to {target_event.get('area')} available from State Bank bus stand.")
            auto_info = how.get("auto_cab", "Autos and cabs available from Central Railway Station.")
            transit_info = how.get("nearest_transit", "Mangaluru Central (MAQ)")

            reply = (
                f"Namaskara! 🙏 Here is the **Route & Directions Guide** to reach **{target_event.get('title')}** at **{target_event.get('venue')}, {target_event.get('area')}**:\n\n"
                f"🚌 **By Local City Bus:** {bus_info}\n\n"
                f"🛺 **By Auto / Taxi:** {auto_info}\n\n"
                f"🚆 **Nearest Transit Hubs:** {transit_info}\n\n"
                f"📍 Click the **'🗺️ View Route on Google Maps'** button on the event card below for live turn-by-turn GPS navigation!"
            )
            card = [target_event] if should_include_event_card(target_event.get("id"), q, already_shown) else []
            return (reply, card, None, target_event.get("id"))

    # =========================================================================
    # D. Specific Event Question-Answering (Answers ANY question about a particular event)
    # =========================================================================
    q_tokens = set(re.findall(r"\b\w+\b", q))
    question_triggers = {
        "what", "when", "where", "which", "who", "why", "how", "timing", "timings",
        "time", "schedule", "hours", "venue", "location", "landmark", "place", "address",
        "food", "meals", "eat", "prasada", "prasadam", "dinner", "lunch", "snacks",
        "rules", "eligibility", "allowed", "participate", "students", "id", "dress", "wear",
        "shoes", "footwear", "photo", "photos", "photography", "camera", "video", "deity",
        "god", "goddess", "panjurli", "guliga", "parking", "safe", "safety", "family",
        "about", "details", "info", "explain", "highlights", "tell"
    }
    category_search_words = {"beach", "college", "fests", "music", "food", "free", "under", "cheap", "weekend", "today", "tomorrow", "kudla", "mangalore", "mangaluru", "all", "seafood", "marathon", "marathons", "runs"}
    is_category_search = bool(q_tokens.intersection(category_search_words)) and not bool(q_tokens.intersection(question_triggers)) and "?" not in q and "tell me" not in q

    is_event_question = not is_category_search and (
        bool(q_tokens.intersection(question_triggers)) or 
        "?" in q or 
        "tell me" in q or 
        (explicit_target is not None and len(q.split()) <= 5) or
        (current_event_id is not None and len(q.split()) <= 7)
    )

    if is_event_question:
        target_evt = explicit_target or context_target
        if target_evt:
            title = target_evt.get("title", "")
            venue = target_evt.get("venue", "")
            area = target_evt.get("area", "")
            event_date = target_evt.get("date", "")
            time_str = target_evt.get("time", "")
            fee = target_evt.get("entry_fee", "Free")
            landmark = target_evt.get("landmark", "")
            desc = target_evt.get("description", "")
            how = target_evt.get("how_to_reach", {})
            evt_id = target_evt.get("id", "")

            # Determine whether pamphlet should be included (ONLY ONCE per event in conversation)
            pamphlet_card = [target_evt] if should_include_event_card(evt_id, q, already_shown) else []

            # 1. Dress Code / Attire / Footwear Question
            if any(w in q for w in ["dress", "wear", "clothes", "clothing", "attire", "footwear", "shoes", "slippers", "chappal", "shorts"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    reply = (
                        f"👘 **Dress Code & Sacred Etiquette for {title}:**\n\n"
                        "• **Recommended Attire:** Modest traditional Indian attire is recommended out of respect for sacred Tulunadu customs. Men usually wear dhoti/mundu or kurta-pyjama/trousers; women wear sarees, salwar suits, or modest traditional wear.\n"
                        "• **Footwear Rule:** You must remove your footwear (shoes/slippers) before stepping into the sacred Daivasthana sanctum and inner courtyard.\n"
                        "• **Etiquette:** Maintain respectful silence during the divine oracle trance and deity invocation rituals."
                    )
                elif "kambala" in title.lower():
                    reply = (
                        f"👕 **Recommended Attire for {title}:**\n\n"
                        "• **Attire:** Comfortable casual outdoor clothing suitable for tropical coastal weather.\n"
                        "• **Footwear:** Sturdy, washable sandals or waterproof shoes are strongly recommended, as you will be walking near traditional muddy slush tracks (Manjotti).\n"
                        "• **Sun Protection:** A sun cap and sunglasses are helpful for daytime heats."
                    )
                elif "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower() or "hackathon" in title.lower():
                    reply = (
                        f"👕 **Dress Code for {title}:**\n\n"
                        "• **Attire:** Comfortable college casuals (t-shirts, jeans, hoodies) suitable for a continuous 24-hour coding hackathon.\n"
                        "• **Mandatory:** Don't forget your valid College Student ID card!"
                    )
                elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun", "fitness"]) and "hack" not in desc.lower():
                    reply = (
                        f"🎽 **Recommended Attire for {title}:**\n\n"
                        "• **Attire:** Comfortable moisture-wicking athletic running wear (running t-shirt or singlet, breathable shorts or tights).\n"
                        "• **Footwear:** Proper running shoes or athletic sneakers with good cushioning are strongly recommended.\n"
                        "• **Race Day Tip:** Pin your official chest bib number with safety pins to the front of your running t-shirt before lineup!"
                    )
                else:
                    reply = (
                        f"👕 **Dress Code for {title}:**\n\n"
                        f"• Smart casual and comfortable clothing is appropriate for {venue}, {area}."
                    )
                return (reply, pamphlet_card, None, evt_id)

            # 2. Photography & Videography / Mobile Camera Question
            if any(w in q for w in ["photo", "photos", "photography", "camera", "cameras", "video", "videos", "recording", "record", "shoot", "mobile"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    reply = (
                        f"📸 **Photography & Video Rules for {title}:**\n\n"
                        "• **Flash Photography:** **STRICTLY PROHIBITED.** Flash lights disorient the Daiva Patri (oracle performer) while channeling divine trance and disrupt sacred spiritual rituals.\n"
                        "• **Distance:** Do NOT stand directly in the sacred pathway of the Daiva during high-tempo Tashe drumming and fire torch (Soote) circumambulations.\n"
                        "• **Ambient Video:** Respectful, non-intrusive mobile video recording without flash is permitted from outer viewing stands."
                    )
                elif "kambala" in title.lower():
                    reply = (
                        f"📸 **Photography Guidelines for {title}:**\n\n"
                        "• **Cameras Welcome:** Enthusiastically encouraged! The slush sprint heats, galloping buffaloes, and splashing mud water offer phenomenal action photography.\n"
                        "• **Safety Note:** Stand strictly behind the safety barricades along the 145-meter dual mud track."
                    )
                elif "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                    reply = (
                        f"📸 **Photography & Media at {title}:**\n\n"
                        "• Photography, social media sharing, and video recording are allowed throughout the hackathon."
                    )
                elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun"]) and "hack" not in desc.lower():
                    reply = (
                        f"📸 **Photography Guidelines for {title}:**\n\n"
                        "• **Cameras & Phones:** Allowed throughout the venue and running route!\n"
                        "• **Official Photos:** Action photos of all runners will be captured along the scenic route and at the finish arch, available for download after the run via bib number lookup."
                    )
                else:
                    reply = (
                        f"📸 **Photography at {title}:**\n\n"
                        f"• Respectful photography and mobile recording are permitted at {venue}."
                    )
                return (reply, pamphlet_card, None, evt_id)

            # 3. Deities / Spiritual Significance / Rituals / Background Question
            if any(w in q for w in ["deity", "deities", "god", "goddess", "panjurli", "guliga", "babbu", "koragajja", "annappa", "spirit", "trance", "darshana", "nartana", "patri", "oracle", "tashe", "soote", "drums", "ritual", "history", "significance", "why", "background", "story", "agelu", "who performs"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    reply = (
                        f"🙏 **Sacred Deities & Ritual Traditions of {title}:**\n\n"
                        "• **The Guardian Spirits (Daivas):**\n"
                        "  - **Panjurli Daiva:** Divine celestial wild boar spirit representing truth, familial justice, and protective boundary guardianship across Tulunadu.\n"
                        "  - **Guliga Daiva:** Fierce Kshetra Rakshaka (threshold protector) known for swift justice, unwavering loyalty, and dynamic cosmic energy.\n"
                        "  - **Babbu Swamy:** The compassionate protector deity of Bolar and Mangaladevi shrines, revered for answering devotees' sincere prayers.\n"
                        "• **Sacred Elements:**\n"
                        "  - **Tashe & Dholu:** Resonant brass and copper drums that beat at hypnotic tempos to summon the divine presence.\n"
                        "  - **Soote:** Traditional blazing torches crafted from bundled dry coconut leaves.\n"
                        "  - **Darshana & Nudi:** The climax where the Daiva Patri, in sacred trance, speaks to devotees and delivers blessings and counsel until dawn."
                    )
                elif "kambala" in title.lower():
                    reply = (
                        f"🐃 **Cultural Heritage & Tradition of {title}:**\n\n"
                        "• **Agrarian Origins:** An ancient 800-year-old agrarian tradition of coastal Karnataka celebrating the annual harvest and honoring buffaloes as divine farming partners.\n"
                        "• **The Track (Manjotti):** Two parallel muddy slush tracks 145 meters in length. Jockeys guide sprinting buffalo pairs with whip-less timing techniques."
                    )
                elif "yakshagana" in title.lower():
                    reply = (
                        f"🎭 **Artistic Tradition of {title}:**\n\n"
                        "• **Yakshagana:** Tulunadu's signature traditional theatre form combining complex Chutte face makeup, regal headgear (Muguta), live Himmela percussion (Chande & Maddale), and philosophical dialogue based on epic puranas."
                    )
                else:
                    reply = (
                        f"ℹ️ **Highlights & Heritage of {title}:**\n\n"
                        f"{desc}\n\n"
                        f"• This event reflects authentic Mangaluru culture at {venue}, {area}."
                    )
                return (reply, pamphlet_card, None, evt_id)

            # 4. Timing / Schedule / Hours Question
            if any(w in q for w in ["what time", "what timing", "timing", "timings", "schedule", "start", "starts", "end", "ends", "hours", "what hour", "clock", "duration", "when does", "reach by"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    time_note = "This sacred all-night Tulunadu deity ritual commences around 9:30 PM with Tashe drumming and Soote torch lighting, running through the night till 5:30 AM dawn."
                elif "kambala" in title.lower():
                    time_note = "The traditional slush-track buffalo race begins with early morning sprint heats at 8:30 AM and continues non-stop under floodlights till 10:00 PM."
                elif "canrun" in title.lower():
                    time_note = "Reporting begins at 5:00 AM at Canara High School Urwa. 10K flags off at 5:30 AM, 5K at 6:00 AM, and 3K Fun Run at 6:30 AM."
                elif "namma run" in title.lower():
                    time_note = "Reporting starts at 5:30 AM at Aloysius Grounds. 10K flags off at 6:00 AM, followed by 5K and 3K walkathon."
                elif "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                    time_note = "This is a continuous 24-hour collegiate hackathon starting at 9:00 AM on 2026-11-20 and wrapping up at 9:00 AM on 2026-11-21."
                elif "lucky ali" in title.lower():
                    time_note = "Gates open at 5:30 PM. Opening act starts at 7:00 PM, and Lucky Ali performs live from 8:00 PM to 11:00 PM."
                elif "yakshagana" in title.lower():
                    time_note = "An authentic traditional Yakshagana prasanga commencing at 7:00 PM and continuing till 1:00 AM."
                elif "deepotsava" in title.lower():
                    time_note = "Temple oil lamp illuminations begin at dusk around 5:30 PM with Rathotsava rituals concluding around 10:30 PM."
                else:
                    time_note = f"Scheduled session hours are from {time_str} on {event_date}."

                reply = (
                    f"⏰ **Timings & Schedule for {title}:**\n\n"
                    f"• **Date:** **{event_date}**\n"
                    f"• **Hours / Schedule:** **{time_str}**\n\n"
                    f"ℹ️ {time_note}"
                )
                return (reply, pamphlet_card, None, evt_id)

            # 5. Location / Venue / Landmark / Where Question
            if any(w in q for w in ["where", "venue", "location", "place", "address", "landmark", "situated", "located", "held"]):
                # If asking specifically about Kola in Attavar or other localities
                if any(k in q for k in ["kola", "bootha", "daiva", "nema"]):
                    if "attavar" in q:
                        all_kolas = [e for e in events if any(k in e.get("title", "").lower() or k in e.get("description", "").lower() for k in ["kola", "nema", "daiva"])]
                        kola_cards = [k for k in all_kolas if should_include_event_card(k.get("id"), q, already_shown)]
                        reply = (
                            "Namaskara! 🙏 Currently, there is **no Daiva Kola happening directly inside Attavar**.\n\n"
                            "📍 However, here are the **nearest places right around Attavar where sacred Daiva Kola & Nemotsava are taking place:**\n\n"
                            "1. 🏛️ **Bolar / Mangaladevi (Nearest to Attavar — only ~1.2 km away!):**\n"
                            "• **Event:** **Mangaladevi & Bolar Sri Babbu Swamy Daiva Kola & Nemotsava**\n"
                            "• **Distance from Attavar:** ~4 mins drive (₹35 minimum auto fare or City Bus 27/28 from Attavar/KMC).\n"
                            "• **Date & Timings:** **2026-11-26** • **9:00 PM - 5:00 AM (All-Night)**\n"
                            "• **Highlights:** Traditional Agelu seva, torch-lit Soote darshana, and free midnight prasadam.\n\n"
                            "2. 🏛️ **Urwa / Kadri (~3.8 km from Attavar):**\n"
                            "• **Event:** **Tulunadu Daiva Nema & Bootha Kola (Panjurli-Guliga)**\n"
                            "• **Distance from Attavar:** ~10 mins via KMC Hospital road / Bunts Hostel.\n"
                            "• **Date & Timings:** **2026-11-25** • **9:30 PM - 5:30 AM (All-Night sacred ritual)**\n"
                            "• **Highlights:** Oracle trance channeling of Panjurli and Guliga daivas with Tashe drums.\n\n"
                            "Both are 100% free sacred spiritual rituals open to all visitors."
                        )
                        return (reply, kola_cards, None, all_kolas[0]["id"] if all_kolas else evt_id)
                    if any(w in q for w in ["other", "where else", "other place", "which place", "any place"]):
                        all_kolas = [e for e in events if any(k in e.get("title", "").lower() or k in e.get("description", "").lower() for k in ["kola", "nema", "daiva"])]
                        kola_cards = [k for k in all_kolas if should_include_event_card(k.get("id"), q, already_shown)]
                        reply = (
                            f"Namaskara! 🙏 Here are all **{len(all_kolas)} sacred Daiva Kola & Nemotsava night rituals** scheduled across Mangaluru:\n\n"
                            "1. 📍 **Bolar / Mangaladevi:** Mangaladevi & Bolar Sri Babbu Swamy Daiva Kola (2026-11-26 • 9:00 PM - 5:00 AM)\n"
                            "2. 📍 **Urwa / Kadri:** Tulunadu Daiva Nema & Bootha Kola (2026-11-25 • 9:30 PM - 5:30 AM)\n\n"
                            "Both are 100% free sacred spiritual rituals open to all respectful visitors with midnight Annadana meals."
                        )
                        return (reply, kola_cards, None, all_kolas[0]["id"] if all_kolas else evt_id)

                bus_info = how.get("bus", f"City buses to {area} available from State Bank terminal.")
                reply = (
                    f"📍 **Venue & Location Details for {title}:**\n\n"
                    f"• **Venue:** **{venue}**\n"
                    f"• **Area / Neighborhood:** **{area}**, Mangaluru\n"
                    f"• **Nearby Landmark:** **{landmark}**\n"
                    f"• **Scheduled Date & Time:** {event_date} • {time_str}\n\n"
                    f"🚌 **City Bus Navigation:** {bus_info}\n\n"
                    f"🗺️ View Google Maps GPS navigation directly from the route modal."
                )
                return (reply, pamphlet_card, None, evt_id)

            # 6. Food / Meals / Prasadam Question
            if any(w in q for w in ["food", "eat", "meals", "meal", "prasada", "prasadam", "dinner", "lunch", "snacks", "drinks", "beverage", "refreshment", "annadana"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    food_info = "Sacred prasadam and sanctified night community meals (Annadana) are served with warmth to all devotees and visitors at the Daivasthana premises."
                elif "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                    food_info = "Complimentary meals, midnight snacks, tea/coffee, and energy refreshments are provided to all registered hackathon teams throughout the full 24 hours."
                elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun"]) and "hack" not in desc.lower():
                    food_info = "Water hydration points, electrolyte sports drinks, glucose biscuits, fresh bananas, and a wholesome post-run recovery breakfast are served to all registered runners at the finish line."
                elif "kambala" in title.lower() or "pilikula" in venue.lower():
                    food_info = "Multiple authentic Tulunadu food stalls operate along the track selling hot Mangalore Buns, Golibaje, Neer Dosa, and coastal seafood."
                elif "spindrift" in venue.lower():
                    food_info = "The ₹150 cover charge includes 1 complimentary signature craft brew or mocktail coupon! A full coastal gastropub dining menu is available."
                elif "froth" in venue.lower():
                    food_info = "The ₹200 cover charge is 100% adjusted against your cafe order of pasta, sizzlers, and specialty beverages."
                else:
                    food_info = f"Local eateries and coastal food counters are readily accessible in {area} near {landmark}."

                reply = (
                    f"🍽️ **Food & Refreshment Information for {title}:**\n\n"
                    f"{food_info}\n\n"
                    f"• **Venue:** {venue}, {area}\n"
                    f"• **Date & Time:** {event_date} • {time_str}\n"
                    f"• **Entry Fee:** {fee}"
                )
                return (reply, pamphlet_card, None, evt_id)

            # 7. Parking & Vehicle Accessibility Question
            if any(w in q for w in ["parking", "park", "vehicle", "car", "bike", "two-wheeler", "four-wheeler"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    parking_info = "Designated two-wheeler and four-wheeler parking spaces are managed by temple volunteers in the adjacent grounds near the Daivasthana entrance."
                elif "kambala" in title.lower():
                    parking_info = "Extensive parking grounds are arranged by Pilikula Development Authority near the biological park entrance, with volunteer traffic coordination."
                elif "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                    parking_info = "Free on-campus parking is available for two-wheelers and cars at the CEC campus main parking lot."
                elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun"]) and "hack" not in desc.lower():
                    parking_info = f"Designated runner parking is arranged at {venue} and designated nearby grounds with volunteer marshals guiding early-morning vehicle entry."
                else:
                    parking_info = f"Street parking and dedicated vehicle bays are available in {area} near {landmark}."

                reply = (
                    f"🚗 **Parking & Vehicle Accessibility for {title}:**\n\n"
                    f"{parking_info}\n\n"
                    f"• **Venue:** {venue}, {area}\n"
                    f"• **Landmark:** {landmark}"
                )
                return (reply, pamphlet_card, None, evt_id)

            # 8. Family / Kids / Women / Night Safety Question
            if any(w in q for w in ["family", "kid", "kids", "children", "women", "safe", "safety", "crowd", "safe at night"]):
                if "kola" in title.lower() or "nema" in title.lower():
                    reply = (
                        f"👨‍👩‍👧‍👦 **Family & Safety Guidelines for {title}:**\n\n"
                        "• **Atmosphere:** Bootha Kola is deeply family-oriented in Tulunadu culture. Multi-generational families, women, elders, and children attend together all night.\n"
                        "• **Safety & Facilities:** The shrine courtyard is well-lit with floodlights, drinking water is provided, and local temple youth committees actively manage safety and crowd guidance.\n"
                        "• **Tip:** If bringing young children, arrive early (around 9:00 PM) for comfortable seating before the peak midnight crowds."
                    )
                else:
                    reply = (
                        f"👨‍👩‍👧‍👦 **Family & Visitor Information for {title}:**\n\n"
                        f"• {title} at {venue} is a public-friendly and safe event suitable for visitors."
                    )
                return (reply, pamphlet_card, None, evt_id)

            # 9. Eligibility / Rules / Student ID / Participation
            if any(w in q for w in ["who can", "eligibility", "allowed", "student", "students", "id", "rules", "participate", "entry requirement", "age", "open to", "prize", "prizes"]):
                if "cec" in evt_id.lower() or "canara engineering" in venue.lower() or "hackwave" in title.lower():
                    rules_info = (
                        "• **Who Can Attend:** Open to all undergraduate & postgraduate students (BE/BTech, BCA, MCA, BSc CS) from any recognized college.\n"
                        "• **Team Size:** 2 to 4 members per team.\n"
                        "• **Mandatory:** Valid College Student ID card and personal laptops/chargers.\n"
                        "• **Registration Fee:** Completely Free with cash prizes and certificates for winners."
                    )
                elif any(k in title.lower() or k in desc.lower() for k in ["marathon", "run", "running", "canrun"]) and "hack" not in desc.lower():
                    rules_info = (
                        f"• **Who Can Participate:** Open to runners, walkers, fitness enthusiasts, and athletes across Mangaluru.\n"
                        "• **Categories:** 10K Timed Run (15+ yrs), 5K Timed Run (12+ yrs), and 3K Fun Run / Walkathon (Open to all ages & families).\n"
                        "• **Inclusions:** Official timing chip (for timed runs), running bib, finisher medal, finisher certificate, and breakfast."
                    )
                elif "kola" in title.lower() or "nema" in title.lower():
                    rules_info = (
                        "• **Who Can Attend:** Open to everyone — devotees, local folk, tourists, and cultural enthusiasts regardless of background.\n"
                        "• **Entry Fee:** 100% Free spiritual community ritual."
                    )
                elif "kambala" in title.lower():
                    rules_info = (
                        "• **Who Can Attend:** Open to families, tourists, photographers, and general public.\n"
                        "• **Entry:** Free open viewing gallery."
                    )
                else:
                    rules_info = (
                        f"• **Who Can Attend:** Open to public visitors in Mangaluru.\n"
                        f"• **Entry Fee:** {fee}\n"
                        f"• **Venue:** {venue}, {area}."
                    )

                reply = (
                    f"📋 **Eligibility & Guidelines for {title}:**\n\n"
                    f"{rules_info}"
                )
                return (reply, pamphlet_card, None, evt_id)

            # 10. General / Highlights / About / Fallback for ANY other question (Concise Basic Content)
            desc_reply = (
                f"ℹ️ **About {title}:**\n\n"
                f"{desc}\n\n"
                f"• **Date:** **{event_date}**\n"
                f"• **Venue:** **{venue}**, {area}\n"
                f"• **Entry Fee:** **{fee}**\n\n"
                f"💡 *Ask me any follow-up question, such as:*\n"
                f"• *'What time does it start?'*\n"
                f"• *'How do I reach by bus or auto?'*\n"
                f"• *'What are the ticket details?'*\n"
                f"• *'What is the dress code or photography rules?'*"
            )
            return (desc_reply, pamphlet_card, None, evt_id)

    # =========================================================================
    # E. Mangaluru Neighborhood Aliases: "kudla", "mangalore", "mangaluru"
    # =========================================================================
    if q in ["kudla", "mangaluru", "mangalore", "all", "all events", "everything", "events", "what's happening", "whats happening"]:
        return (f"Namaskara! 🙏 Here are all {len(events)} events currently scheduled across Mangaluru (Kudla):", events, None, None)

    # =========================================================================
    # E. Destination Alias: "beach" matches Panambur, Tannirbhavi, Sasihithlu
    # =========================================================================
    if "beach" in q:
        beach_events = [
            e for e in events 
            if any(b in e.get("venue", "").lower() or b in e.get("area", "").lower() or b in e.get("title", "").lower() 
                   for b in ["beach", "panambur", "sasihithlu", "tannirbhavi", "someshwara", "surathkal"])
        ]
        if beach_events:
            return (
                f"Here are {len(beach_events)} beach & coastal events along the Mangaluru shoreline (Panambur & Sasihithlu):",
                beach_events, None, None
            )

    # =========================================================================
    # F. Alias: "college" or "cec" matches Canara Engineering College, NITK, Sahyadri, St. Aloysius
    # =========================================================================
    if any(k in q for k in ["college", "cec", "canara", "nitk", "sahyadri", "aloysius", "agnes", "engineering", "campus", "fest", "fests", "hackathon", "hackwave"]) and not any(k in q for k in ["canrun", "can run", "marathon", "run", "running"]):
        college_events = [
            e for e in events 
            if e.get("category", "").lower() == "college fest" or 
               any(inst in (e.get("title","") + " " + e.get("venue","")).lower() for inst in ["college", "canara engineering", "cec", "nitk", "sahyadri", "aloysius", "agnes", "engineering"])
        ]
        if college_events:
            college_breakdown = []
            for ce in college_events:
                inst_name = ce.get("venue", "").split(",")[0].strip()
                college_breakdown.append(
                    f"🏛️ **{inst_name}** ({ce.get('area')}):\n"
                    f"• **Event:** **{ce.get('title')}**\n"
                    f"• **When:** **{ce.get('date')}** • **{ce.get('time')}**\n"
                    f"• **Entry Fee:** **{ce.get('entry_fee')}**\n"
                    f"• **Highlights:** {ce.get('description')[:125]}..."
                )
            breakdown_text = "\n\n".join(college_breakdown)

            reply = (
                f"Namaskara! 🎓 Here is the complete breakdown of **Which College has What Event, Entry Fees & Dates** across Mangaluru colleges:\n\n"
                f"{breakdown_text}\n\n"
                f"💡 Say *'Save CEC'* or *'How to reach NITK'* for bus routes, or click **⭐ Save to Plan** on any card below!"
            )
            return (reply, college_events, None, None)

    # =========================================================================
    # G. Price Constraints: Free Entry
    # =========================================================================
    if any(k in q for k in ["free", "zero cost", "no entry fee", "no ticket", "free entry"]):
        free_events = [e for e in events if extract_price_number(e.get("entry_fee", "")) == 0 or "free" in e.get("entry_fee", "").lower()]
        return (
            f"Looking for free entry events in Kudla? Here are {len(free_events)} events with zero entry fee:",
            free_events, None, None
        )

    # =========================================================================
    # H. Price Constraints: Numeric limits (e.g. "under 200", "below 500", "< 250", "upto 300")
    # =========================================================================
    price_match = re.search(r"(?:under|below|less than|within|upto|up to|<)\s*(?:₹|rs\.?|inr)?\s*(\d+)", q)
    if price_match:
        max_price = int(price_match.group(1))
        budget_events = []
        for e in events:
            p = extract_price_number(e.get("entry_fee", ""))
            if p is not None and p <= max_price:
                budget_events.append(e)
        if budget_events:
            return (
                f"Here are {len(budget_events)} events with entry fee under ₹{max_price} in Mangaluru:",
                budget_events, None, None
            )
        else:
            return (
                f"No events found with entry fee under ₹{max_price}. You can check our Free events or filter by category!",
                [], None, None
            )

    # =========================================================================
    # I. Price Constraints: "cheap", "affordable", "budget"
    # =========================================================================
    if any(k in q for k in ["cheap", "affordable", "budget", "low cost", "economical"]):
        cheap_events = []
        for e in events:
            p = extract_price_number(e.get("entry_fee", ""))
            if p is not None and p <= 200:
                cheap_events.append(e)
            elif "free" in e.get("entry_fee", "").lower():
                cheap_events.append(e)
        return (
            f"Here are {len(cheap_events)} budget-friendly & affordable events (under ₹200 or free) in Kudla:",
            cheap_events, None, None
        )

    # =========================================================================
    # J. Date Intent: "today", "tomorrow"
    # =========================================================================
    if "today" in q:
        today_str = date.today().isoformat()
        today_events = [e for e in events if e.get("date") == today_str]
        if today_events:
            return (f"Here are the events happening today ({today_str}) in Kudla:", today_events, None, None)
        else:
            return (
                f"There are no specific events scheduled for today ({today_str}). Here are the top upcoming events this week across Kudla:",
                events[:6], None, None
            )

    # =========================================================================
    # K. Date Intent: "weekend" or "this weekend"
    # =========================================================================
    if "weekend" in q:
        weekend_events = []
        for e in events:
            d_str = e.get("date", "")
            try:
                dt = datetime.strptime(d_str, "%Y-%m-%d")
                if dt.weekday() in (5, 6): # Saturday = 5, Sunday = 6
                    weekend_events.append(e)
            except Exception:
                if any(w in e.get("title","").lower() for w in ["kambala", "music", "surf", "beach"]):
                    weekend_events.append(e)
        if not weekend_events:
            weekend_events = events[:8]
        return (
            f"Here are {len(weekend_events)} exciting weekend events in Kudla for you and your friends:",
            weekend_events, None, None
        )

    # =========================================================================
    # L. Sacred Tulunadu Daiva Kola / Bootha Kola / Night God-Goddess Ritual (Location & Proximity Search)
    # =========================================================================
    kola_keywords = ["kola", "bootha", "daiva", "nema", "panjurli", "guliga", "god", "goddess", "deity", "night show"]
    if any(k in q for k in kola_keywords):
        kola_events = [
            e for e in events 
            if any(k in e.get("title", "").lower() or k in e.get("description", "").lower() for k in ["kola", "nema", "daiva", "bootha", "panjurli", "guliga"])
        ]
        
        # 1. Check if user is asking about Kola in Attavar or around Attavar
        if "attavar" in q:
            reply = (
                "Namaskara! 🙏 Currently, there is **no Daiva Kola happening directly inside Attavar**.\n\n"
                "📍 However, here are the **nearest places right around Attavar where sacred Daiva Kola & Nemotsava are taking place:**\n\n"
                "1. 🏛️ **Bolar / Mangaladevi (Nearest to Attavar — only ~1.2 km away!):**\n"
                "• **Event:** **Mangaladevi & Bolar Sri Babbu Swamy Daiva Kola & Nemotsava**\n"
                "• **Distance from Attavar:** ~4 mins drive (₹35 minimum auto fare or City Bus 27/28 from Attavar/KMC).\n"
                "• **Date & Timings:** **2026-11-26** • **9:00 PM - 5:00 AM (All-Night)**\n"
                "• **Highlights:** Traditional Agelu seva, torch-lit Soote darshana, and free midnight prasadam.\n\n"
                "2. 🏛️ **Urwa / Kadri (~3.8 km from Attavar):**\n"
                "• **Event:** **Tulunadu Daiva Nema & Bootha Kola (Panjurli-Guliga)**\n"
                "• **Distance from Attavar:** ~10 mins via KMC Hospital road / Bunts Hostel (City Bus 1, 1A, or 7).\n"
                "• **Date & Timings:** **2026-11-25** • **9:30 PM - 5:30 AM (All-Night sacred ritual)**\n"
                "• **Highlights:** Oracle trance channeling of Panjurli & Guliga daivas with Tashe drums.\n\n"
                "💡 *(Other regional Daiva Nemas in Tulunadu take place across Someshwara, Padil, and Ullal shrines during the night)*\n\n"
                "Check out both nearby Kola events below with complete Google Maps route directions & reminders:"
            )
            cards = [k for k in kola_events if should_include_event_card(k.get("id"), q, already_shown)]
            return (reply, cards, None, "evt-21")

        # 2. Check other localities if user asked about Kola in another specific area
        specific_areas = ["surathkal", "balmatta", "bejai", "hampankatta", "vamanjoor", "kudroli", "panambur", "sasihithlu", "padil"]
        for ar in specific_areas:
            if ar in q:
                in_area = [e for e in kola_events if ar in e.get("area", "").lower() or ar in e.get("venue", "").lower()]
                if in_area:
                    cards = [k for k in in_area if should_include_event_card(k.get("id"), q, already_shown)]
                    return (
                        f"Namaskara! 🙏 Yes, here is the Daiva Kola taking place in {ar.title()}:",
                        cards, None, in_area[0].get("id")
                    )
                else:
                    cards = [k for k in kola_events if should_include_event_card(k.get("id"), q, already_shown)]
                    return (
                        f"Namaskara! 🙏 Currently, there is **no Daiva Kola scheduled directly in {ar.title()}**.\n\n"
                        f"📍 **Here are the nearest active places in Mangaluru where sacred Daiva Kola is happening:**\n"
                        f"• **Bolar / Mangaladevi:** Mangaladevi & Bolar Sri Babbu Swamy Daiva Kola (2026-11-26, 9:00 PM - 5:00 AM)\n"
                        f"• **Urwa / Kadri:** Tulunadu Daiva Nema & Bootha Kola (2026-11-25, 9:30 PM - 5:30 AM)\n\n"
                        f"Check out both nearby events below with route maps & timings:",
                        cards, None, "evt-03"
                    )

        # 3. Check if user asked: "is there any other kola happening", "any other kola", "where else", "other places"
        if any(w in q for w in ["other kola", "any other", "any place", "where else", "other place", "which place"]):
            reply = (
                f"Namaskara! 🙏 Yes, here are all **{len(kola_events)} sacred Daiva Kola & Nemotsava rituals** happening across Mangaluru:\n\n"
                "1. 📍 **Bolar / Mangaladevi:** Mangaladevi & Bolar Sri Babbu Swamy Daiva Kola (2026-11-26 • 9:00 PM - 5:00 AM)\n"
                "2. 📍 **Urwa / Kadri:** Tulunadu Daiva Nema & Bootha Kola (2026-11-25 • 9:30 PM - 5:30 AM)\n\n"
                "Both events are 100% free sacred spiritual rituals with midnight Annadana meals. You can find local bus routes, maps, and set event-day reminders on each card below:"
            )
            cards = [k for k in kola_events if should_include_event_card(k.get("id"), q, already_shown)]
            return (reply, cards, None, "evt-03")

        if kola_events:
            cards = [k for k in kola_events if should_include_event_card(k.get("id"), q, already_shown)]
            return (
                f"Namaskara! 🙏 Here are the {len(kola_events)} sacred Tulunadu Daiva Nema & Bootha Kola night rituals scheduled in Mangaluru (Urwa / Kadri & Bolar / Mangaladevi):",
                cards, None, "evt-03"
            )

    # =========================================================================
    # L2. STRICT Category Filter: Marathons, Runs & Fitness Challenges
    # =========================================================================
    marathon_keywords = ["marathon", "marathons", "running", "running event", "canrun", "can run", "5k", "10k", "half marathon", "walkathon"]
    if any(k in q for k in marathon_keywords) and not explicit_target:
        marathon_events = [e for e in events if any(k in e.get("category", "").lower() or k in e.get("title", "").lower() for k in ["marathon", "run", "sports"])]
        if marathon_events:
            lines = [f"{i}. {e['title']} — {e['date']}, {e['time']} | {e['venue']} | {e['entry_fee']}" for i, e in enumerate(marathon_events, 1)]
            return ("\n".join(lines), marathon_events, None, None)

    # =========================================================================
    # M. STRICT Category Filter: Live Music & Nightlife
    # =========================================================================
    music_keywords = ["music", "gig", "gigs", "concert", "acoustic", "band", "singer", "songs", "dj", "pub", "brewery", "spindrift", "froth"]
    if any(k in q for k in music_keywords):
        music_events = [e for e in events if e.get("category", "").lower() == "music"]
        return (
            f"Here are the {len(music_events)} live music gigs and acoustic nights in Mangaluru (Music only):",
            music_events, None, None
        )

    # =========================================================================
    # N. STRICT Category Filter: Cultural & Traditional
    # =========================================================================
    cultural_keywords = ["cultural", "traditional", "tradition", "kambala", "yakshagana", "pili", "tiger dance", "deepotsava", "temple", "pilikula"]
    if any(k in q for k in cultural_keywords):
        cultural_events = [e for e in events if e.get("category", "").lower() == "cultural"]
        return (
            f"Here are the {len(cultural_events)} authentic cultural and traditional events in Tulunadu (Cultural only):",
            cultural_events, None, None
        )

    # =========================================================================
    # O. STRICT Category Filter: Outdoors & Adventure
    # =========================================================================
    outdoor_keywords = ["outdoor", "outdoors", "surf", "surfing", "paddleboard", "kite", "volleyball", "trail", "kayak"]
    if any(k in q for k in outdoor_keywords):
        outdoor_events = [e for e in events if e.get("category", "").lower() == "outdoors"]
        return (
            f"Here are the {len(outdoor_events)} outdoor and adventure events along the Mangaluru coast (Outdoors only):",
            outdoor_events, None, None
        )

    # =========================================================================
    # P. STRICT Category Filter: Food & Culinary
    # =========================================================================
    food_keywords = ["food", "culinary", "seafood", "fish", "biryani", "cuisine", "ghee roast", "feast", "street food"]
    if any(k in q for k in food_keywords):
        food_events = [e for e in events if e.get("category", "").lower() == "food"]
        return (
            f"Here are the {len(food_events)} food festivals and culinary events in Mangaluru (Food only):",
            food_events, None, None
        )

    # =========================================================================
    # Q. Specific Area Match (e.g. Balmatta, Bejai, Kadri, Surathkal, Hampankatta)
    # =========================================================================
    areas = ["balmatta", "bejai", "kadri", "surathkal", "hampankatta", "vamanjoor", "pilikula", "benjanapadavu", "adyar", "kudroli", "sasihithlu", "panambur", "urwa"]
    for area in areas:
        if area in q:
            area_events = [e for e in events if area in e.get("area", "").lower() or area in e.get("venue", "").lower()]
            if area_events:
                return (f"Here are the events taking place in {area.title()}:", area_events, None, None)

    # =========================================================================
    # R. General keyword search across title, venue, area, description, landmark
    # =========================================================================
    tokens = re.findall(r"\b\w+\b", q)
    stop_words = {"in", "at", "for", "the", "a", "an", "on", "of", "and", "or", "is", "are", "show", "me", "any", "please", "can", "you", "tell"}
    keywords = [t for t in tokens if t not in stop_words and len(t) > 2]

    matched_events = []
    for evt in events:
        searchable_text = f"{evt.get('title','')} {evt.get('category','')} {evt.get('area','')} {evt.get('venue','')} {evt.get('landmark','')} {evt.get('description','')}".lower()
        if any(kw in searchable_text for kw in keywords):
            matched_events.append(evt)

    # Deduplicate
    seen_ids = set()
    unique_events = []
    for e in matched_events:
        if e["id"] not in seen_ids:
            seen_ids.add(e["id"])
            unique_events.append(e)

    if unique_events:
        return (f"Found {len(unique_events)} matching event(s) for '{query}' in Mangaluru:", unique_events, None, None)

    # =========================================================================
    # S. Strict Grounded Fallback (Zero Hallucination / Guessing)
    # =========================================================================
    return (
        "I couldn't find any listed event in Mangaluru matching that.",
        [], None, None
    )

# =============================================================================
# API Endpoints
# =============================================================================

# GET /health endpoint (checked by frontend status indicator and test suites)
@app.get("/health")
def health_check():
    events = load_events()
    return {
        "status": "online",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "events_count": len(events),
        "timestamp": datetime.now().isoformat()
    }

# GET /events endpoint (returns all events)
@app.get("/events")
def get_all_events():
    return load_events()

# GET /events/{event_id} endpoint (returns single event)
@app.get("/events/{event_id}")
def get_event_by_id(event_id: str):
    events = load_events()
    evt = next((e for e in events if e.get("id") == event_id), None)
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found.")
    return evt

# POST /events endpoint (accepts new event, assigns next ID, immediately searchable)
@app.post("/events")
def add_event(evt_input: EventModel):
    if not evt_input.title or not evt_input.title.strip():
        raise HTTPException(status_code=400, detail="Event title is required.")
    
    events = load_events()
    
    # Generate sequential next ID (evt-XX)
    max_id_num = 0
    for e in events:
        eid = e.get("id", "")
        if eid.startswith("evt-"):
            try:
                num = int(eid.replace("evt-", ""))
                if num > max_id_num:
                    max_id_num = num
            except ValueError:
                pass
    next_id = f"evt-{max_id_num + 1:02d}"
    
    destination_str = f"{evt_input.venue} {evt_input.area} Mangaluru"
    map_url = evt_input.map_url or f"https://www.google.com/maps/dir/?api=1&destination={urllib.parse.quote_plus(destination_str)}"
    
    how_to_reach = evt_input.how_to_reach or {
        "bus": f"Buses towards {evt_input.area} operate frequently from State Bank / Hampankatta terminal.",
        "auto_cab": f"Easily accessible by auto rickshaw or cab from Central Railway Station or nearest junction (~{evt_input.area}).",
        "nearest_transit": f"Mangaluru Central (MAQ) / Mangaluru Junction (MAJN) & State Bank Bus Terminal"
    }
    
    new_event = {
        "id": next_id,
        "title": evt_input.title.strip(),
        "category": evt_input.category.strip(),
        "date": evt_input.date.strip(),
        "time": evt_input.time.strip(),
        "venue": evt_input.venue.strip(),
        "area": evt_input.area.strip(),
        "entry_fee": evt_input.entry_fee.strip(),
        "landmark": evt_input.landmark.strip(),
        "description": evt_input.description.strip(),
        "map_url": map_url,
        "how_to_reach": how_to_reach
    }
    
    events.append(new_event)
    saved = save_events(events)
    if not saved:
        raise HTTPException(status_code=500, detail="Failed to write event to storage.")
    
    return {
        "success": True,
        "message": f"Event '{new_event['title']}' added successfully!",
        "event": new_event
    }

# Backward compatibility alias
add_new_event = add_event


def serialize_events_for_llm(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Serializes live events with all key fields for LLM context."""
    return [
        {
            "id": e.get("id", ""),
            "title": e.get("title", ""),
            "category": e.get("category", ""),
            "date": e.get("date", ""),
            "time": e.get("time", ""),
            "venue": e.get("venue", ""),
            "locality": e.get("area", ""),
            "entry_fee": e.get("entry_fee", "Free"),
            "landmark": e.get("landmark", ""),
            "description": e.get("description", "")
        }
        for e in events
    ]

def call_gemini_grounded_qa(query: str, events: List[Dict[str, Any]]) -> Optional[str]:
    """Invokes Gemini 2.5 Flash with strict grounding instructions when API key is available."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        serialized = serialize_events_for_llm(events)
        
        system_instruction = (
            "You are the strict, fact-grounded Event Q&A Assistant for WhatsUp Kudla (Mangaluru Local Events Portal).\n\n"
            "CONTEXT DATA:\n"
            "Current Local Date: 2026-11-30 (Monday)\n"
            "This Weekend Dates: 2026-12-05 (Saturday) and 2026-12-06 (Sunday)\n"
            "Current Month: December 2026\n\n"
            f"LIVE EVENTS CATALOG ({len(events)} events):\n"
            f"{json.dumps(serialized, indent=1)}\n\n"
            "STRICT RULES (MUST NEVER VIOLATE):\n"
            "1. Answer ONLY what the user explicitly asks using ONLY the provided Live Events Catalog above.\n"
            "2. NEVER use outside knowledge, guess, or invent details.\n"
            "3. NEVER volunteer extra unrelated events, unsolicited recommendations, or conversational filler.\n"
            "4. If the user asks about a specific event (e.g., 'When is Lucky Ali concert?', 'What is the entry fee for CANRUN?'):\n"
            "   - Return ONLY the exact requested detail(s) for that event.\n"
            "5. If the user's query matches multiple events (e.g., 'What tech events are happening?', 'List all events this weekend', 'What marathons are happening?'):\n"
            "   - List ONLY the matching events cleanly ONE BY ONE as a numbered list (1., 2., 3.).\n"
            "   - Each item MUST follow this exact format on its own single line:\n"
            "     [Number]. [Event Title] — [Date], [Time] | [Venue] | [Entry Fee]\n"
            "   - Do NOT add trailing commentary.\n"
            "6. If NO event in the dataset matches the question:\n"
            "   - Reply with EXACTLY this one brief sentence: \"I couldn't find any listed event in Mangaluru matching that.\"\n"
            "   - Do not guess or suggest alternatives.\n"
        )
        
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=query,
            config=dict(system_instruction=system_instruction, temperature=0.1)
        )
        if resp and resp.text:
            return resp.text.strip()
    except Exception as e:
        print(f"[CHAT ENGINE] Gemini API call error: {e}")
    return None

# POST /chat endpoint (smart filters, route directions, save-to-plan, tickets)
@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest):
    query = req.message.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    events = load_events()

    # Terminal Logging for verification
    print(f"\n{'='*75}")
    print(f"[CHAT ENDPOINT] Incoming Query: \"{query}\"")
    print(f"[CHAT ENDPOINT] Current Anchor Date: 2026-11-30 (Monday)")
    print(f"[CHAT ENDPOINT] Injected Context: {len(events)} Live Events from events.json")
    print(f"[CHAT ENDPOINT] Events Sample:")
    for i, e in enumerate(events[:3], 1):
        print(f"  {i}. [{e.get('id')}] {e.get('title')} ({e.get('date')}) | {e.get('venue')} | {e.get('entry_fee')}")
    print(f"  ... and {len(events) - 3} more events active in context.")
    print(f"{'='*75}\n", flush=True)

    # 1. Try Gemini strict grounded LLM if configured
    gemini_reply = call_gemini_grounded_qa(query, events)
    if gemini_reply:
        # Match events mentioned in reply or query
        matching_events = [e for e in events if e.get("title", "").lower() in gemini_reply.lower() or e.get("id", "").lower() in gemini_reply.lower()]
        return ChatResponse(
            reply=gemini_reply,
            events=matching_events[:4],
            action=None,
            target_event_id=matching_events[0]["id"] if matching_events else None
        )

    # 2. Local deterministic strict grounded engine
    reply_text, matching_events, action, target_id = retrieve_events_with_reply(
        query, 
        events,
        current_event_id=req.current_event_id,
        already_shown_events=req.already_shown_events
    )

    return ChatResponse(
        reply=reply_text,
        events=matching_events,
        action=action,
        target_event_id=target_id
    )

# POST /extract-poster endpoint (Flyer auto-fill using Gemini Vision with graceful fallback)
@app.post("/extract-poster")
async def extract_poster(file: UploadFile = File(...)):
    contents = await file.read()
    if not contents:
        return JSONResponse(
            status_code=400,
            content={"success": False, "message": "Uploaded flyer file is empty.", "data": None}
        )
    
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "success": False,
            "message": "GEMINI_API_KEY is not configured in .env. Please fill the event fields manually below.",
            "data": None
        }
    
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        
        mime_type = file.content_type or "image/jpeg"
        if "pdf" in mime_type or (file.filename and file.filename.lower().endswith(".pdf")):
            mime_type = "application/pdf"
        elif mime_type not in ["image/jpeg", "image/png", "image/webp", "image/gif"]:
            mime_type = "image/jpeg"

        prompt = (
            "Analyze this Mangaluru event brochure, college fest pamphlet, or poster/flyer and extract the event information into a valid JSON object.\n"
            "Respond ONLY with a raw JSON object (no markdown, no backticks, no explanations) containing these exact fields:\n"
            "{\n"
            '  "title": "Exact title of the event",\n'
            '  "category": "One of: Cultural, College Fest, Music, Outdoors, Food",\n'
            '  "date": "YYYY-MM-DD format (if year is omitted, assume 2026)",\n'
            '  "time": "e.g. 6:00 PM - 10:00 PM",\n'
            '  "venue": "Name of the venue, hall, college campus, or beach",\n'
            '  "area": "Mangaluru locality/neighborhood (e.g. Balmatta, Bejai, Surathkal, Hampankatta, Vamanjoor, Urwa)",\n'
            '  "entry_fee": "Entry cost e.g. Free or ₹150",\n'
            '  "landmark": "Nearby landmark in Mangaluru",\n'
            '  "description": "2-3 sentence overview describing the event highlights"\n'
            "}"
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=contents, mime_type=mime_type),
                prompt
            ]
        )
        
        raw_text = response.text.strip()
        clean_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
        clean_text = re.sub(r"\s*```$", "", clean_text).strip()
        
        extracted_data = json.loads(clean_text)
        return {
            "success": True,
            "message": "Event details extracted successfully from poster!",
            "data": extracted_data
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Poster scanning unavailable: {str(e)}. Please fill fields manually.",
            "data": None
        }

# Mount static files and serve index.html
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(
            index_file,
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0"
            }
        )
    return {"message": "Server running. Please place index.html in the static directory."}

if __name__ == "__main__":
    import uvicorn
    print("\n" + "=" * 60)
    print("☀️🌙 WhatsUp Kudla: Local Events & Cultural Discovery Portal is live!")
    print("👉 Open in your browser: http://localhost:8001")
    print("👉 API docs available at: http://localhost:8001/docs")
    print("=" * 60 + "\n")
    uvicorn.run("main:app", host="127.0.0.1", port=8001, reload=True)
