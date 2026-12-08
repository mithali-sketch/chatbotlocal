# 🌴 WhatsUp Kudla — Local Events & Cultural Discovery Platform

A modern, high-performance web discovery platform designed to discover, plan, and explore local cultural heritage, temple utsavas, collegiate hackathons, and coastal events across **Mangaluru (Kudla)**.

Built with **FastAPI**, an asynchronous Python backend, and a high-contrast Coastal Heritage frontend with live transit navigation and automated itinerary planning.

---

## 🚀 Key Features

1. **Interactive Event Concierge & Smart Inquiry Engine**:
   - Provides verified local transit guidance, rules, timings, and schedules strictly grounded in local venue datasets (`events.json`).
   - High-precision natural language queries for proximity search (e.g., Kola near Attavar), dress code, photography rules, and ticket details.
   - Built with high-availability fallback to local keyword and proximity index.

2. **Curated Tulunadu Dataset (`events.json`)**:
   - 41 verified Mangaluru events across cultural, collegiate, sports, and coastal categories:
     - 🐃 **Cultural & Traditional**: Pilikula Kambala, Kateel Mela Yakshagana, Kadri Laksha Deepotsava, Pili Parba (Tiger Dance), Daiva Nema rituals.
     - 🎓 **Campus & Engineering Fests**: Canara Engineering College (CEC HackWave), NITK Surathkal (Incident), Sahyadri (Aerophilia), St. Aloysius (Composite).
     - 🎸 **Music, Food & Nightlife**: Spindrift acoustic sessions, Froth on Top vinyl nights, Car Street food trails, Lucky Ali concert.
     - 🏖️ **Beach, Surf & Marathons**: Sasihithlu surfing camp, Tannirbhavi mangrove kayaking, CANRUN Coastal Marathon, Surathkal lighthouse circle.

3. **Modern, High-Contrast Discovery Portal UI**:
   - High-contrast **Dark Mode** (Arabian Sea Navy & Temple Gold) and **Bright Mode** (Warm Ivory & Terracotta).
   - **Horizontal Scrolling Neighborhood Carousel**: Smooth browsing across Kudla localities (Kadri, Hampankatta, Surathkal, Adyar, Tannirbhavi, Bolar, etc.).
   - **My Weekend Plan & Reminders Drawer**: Local storage-backed itinerary planner with clipboard export and downloadable text schedule.
   - **Live "+ Add Event" Modal**: In-browser event publishing directly to `events.json` via the `/events` endpoint.

---

## 🛠️ Project Structure

```
d:\LocalEvents Bot\
├── main.py              # FastAPI server, endpoints (/chat, /events, /health), search & routing
├── events.json          # Pre-populated local database of 41 Mangaluru events
├── requirements.txt     # Minimal dependencies (fastapi, uvicorn, python-dotenv, pydantic)
├── .env.example         # Example environment configuration
├── .env                 # Local environment file
├── test_backend_upgrades.py # Comprehensive verification & integration test suite
├── test_functions.py    # Unit tests for API endpoints & tourist routing
└── static/
    ├── index.html       # Discovery portal, horizontal neighborhood carousel & concierge desk
    ├── style.css        # Responsive styling, color-coded badges, cards, animations
    └── script.js        # Directory status check, suggestion chips, and modal submission
```

---

## 💻 Setup & Run Instructions (Windows PowerShell)

Open **Windows PowerShell** in the project directory (`d:\LocalEvents Bot`):

### 1. Create and Activate Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
*(Note: If PowerShell displays a script execution policy restriction, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first).*

### 2. Install Minimal Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional)
Copy `.env.example` to `.env` and add your Gemini API key:
```powershell
Copy-Item .env.example .env
```
```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
```
*(If left empty or without an internet connection, the Event Concierge automatically uses its built-in grounded keyword & proximity search fallback.)*

### 4. Run the Server
```powershell
python main.py
```
Or with `uvicorn`:
```powershell
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### 5. Access the Web App
Open your browser and navigate to:
```
http://localhost:8001
```

---

## 🎯 Demo Walkthrough Ideas for Presentation

1. **Quick Filters**: Click on **"College fests"** to showcase events at Canara Engineering College (CEC), NITK, and Sahyadri.
2. **Local Culture Query**: Ask *"Where can I see Kambala or Yakshagana?"* to test cultural search accuracy.
3. **Filter by Cost**: Click **"Free entry"** or ask *"What free events are happening?"*.
4. **Live Event Addition**: Click the top right **"+ Add Event"** button, fill in a custom class fest or demo event, submit it, and immediately ask the chatbot about it in chat!

