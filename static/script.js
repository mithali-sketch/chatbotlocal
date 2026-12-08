// WhatsUp Kudla: Local Events & Cultural Discovery Portal

document.addEventListener("DOMContentLoaded", () => {
  const chatForm = document.getElementById("chat-form");
  const userInput = document.getElementById("user-input");
  const sendBtn = document.getElementById("send-btn");
  const messagesStream = document.getElementById("messages-stream");
  const heroWelcome = document.getElementById("hero-welcome");
  const chips = document.querySelectorAll(".chip");
  const starterCards = document.querySelectorAll(".starter-card");
  const newChatBtn = document.getElementById("new-chat-btn");

  // Status & Modal Elements
  const backendStatusText = document.getElementById("backend-status-text");
  const openModalBtn = document.getElementById("open-modal-btn");
  const closeModalBtn = document.getElementById("close-modal-btn");
  const cancelEventBtn = document.getElementById("cancel-event-btn");
  const addEventModal = document.getElementById("add-event-modal");
  const addEventForm = document.getElementById("add-event-form");
  const toast = document.getElementById("toast");

  // Route & Transit Modal Elements
  const routeModal = document.getElementById("route-modal");
  const closeRouteBtn = document.getElementById("close-route-btn");
  const dismissRouteBtn = document.getElementById("dismiss-route-btn");
  const routeModalTitle = document.getElementById("route-modal-title");
  const routeModalVenue = document.getElementById("route-modal-venue");
  const routeMapIframe = document.getElementById("route-map-iframe");
  const routeExternalLink = document.getElementById("route-external-link");
  const routeBusInfo = document.getElementById("route-bus-info");
  const routeAutoInfo = document.getElementById("route-auto-info");
  const routeTransitInfo = document.getElementById("route-transit-info");

  // Cache for instant route guidance
  const eventsCache = new Map();

  // Check Backend Directory Status
  async function checkBackendStatus() {
    try {
      const res = await fetch("/health");
      if (res.ok) {
        const data = await res.json();
        backendStatusText.textContent = `Online • Mangaluru Directory (${data.events_count} events)`;
      } else {
        backendStatusText.textContent = "Connecting to Kudla server...";
      }
    } catch (err) {
      backendStatusText.textContent = "Offline (check localhost:8001)";
    }
  }
  checkBackendStatus();

  // Pre-load events
  async function preloadEvents() {
    try {
      const res = await fetch("/events");
      if (res.ok) {
        const data = await res.json();
        data.forEach(evt => eventsCache.set(evt.id, evt));
      }
    } catch (e) {
      console.warn("Could not preload events:", e);
    }
  }
  preloadEvents();

  // Toast Notification
  function showToast(message) {
    toast.textContent = message;
    toast.classList.add("show");
    setTimeout(() => {
      toast.classList.remove("show");
    }, 3500);
  }

  // Scroll viewport smoothly to bottom
  function scrollToBottom() {
    const viewport = document.querySelector(".chat-viewport");
    viewport.scrollTop = viewport.scrollHeight;
  }

  // Current time formatted (e.g. 10:45 AM)
  function getTimeString() {
    const now = new Date();
    return now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  // Escape HTML
  function escapeHtml(str) {
    if (!str) return "";
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Format bot markdown text and strip all asterisks (*)
  function formatBotText(rawText) {
    if (!rawText) return "";
    let safe = escapeHtml(rawText);

    // 1. Replace **bold** with <strong>bold</strong>
    safe = safe.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");

    // 2. Replace *italics* with <em>italics</em>
    safe = safe.replace(/(^|[^\*])\*([^\*\r\n]+?)\*([^\*]|$)/g, "$1<em>$2</em>$3");

    // 3. Replace bullet points starting with * or - or •
    safe = safe.replace(/^[•\-\*]\s+(.*)$/gm, "<li>$1</li>");
    if (safe.includes("<li>")) {
      safe = safe.replace(/(<li>.*?<\/li>(\s*<li>.*?<\/li>)*)/gs, "<ul>$1</ul>");
    }

    // 4. Strip any lingering asterisks (*)
    safe = safe.replace(/\*/g, "");

    // Split paragraphs
    const paragraphs = safe.split(/\n\n+/);
    return paragraphs
      .map(p => {
        if (p.startsWith("<ul>") || p.startsWith("<li>")) return p;
        return `<p>${p.replace(/\n/g, "<br>")}</p>`;
      })
      .join("");
  }

  // Category class helper
  function getCategoryClass(category) {
    const cat = (category || "").toLowerCase();
    if (cat.includes("cultural") || cat.includes("traditional")) return "category-cultural";
    if (cat.includes("college") || cat.includes("tech")) return "category-tech";
    if (cat.includes("music") || cat.includes("nightlife")) return "category-music";
    if (cat.includes("beach") || cat.includes("food") || cat.includes("outdoor")) return "category-outdoor";
    return "category-cultural";
  }

  // Format Date (e.g. "2026-11-21" -> "Sat, 21 Nov 2026")
  function formatDateString(dateStr) {
    try {
      const parts = dateStr.split("-");
      if (parts.length === 3) {
        const d = new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2]));
        return d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
      }
    } catch (e) {
      // fallback
    }
    return dateStr;
  }

  // Route Guide Opener
  window.showRouteGuide = function (eventId) {
    const evt = eventsCache.get(eventId);
    if (!evt) return;

    routeModalTitle.textContent = evt.title;
    routeModalVenue.textContent = `📍 ${evt.venue}, ${evt.area} (Landmark: ${evt.landmark})`;

    const mapLocationQuery = encodeURIComponent(`${evt.venue}, ${evt.area}, Mangaluru`);
    routeMapIframe.src = `https://maps.google.com/maps?q=${mapLocationQuery}&t=&z=15&ie=UTF8&iwloc=&output=embed`;

    const navUrl = evt.map_url || `https://www.google.com/maps/dir/?api=1&destination=${mapLocationQuery}`;
    routeExternalLink.href = navUrl;

    const how = evt.how_to_reach || {};
    routeBusInfo.textContent = how.bus || `Board city buses heading towards ${evt.area} from State Bank or Hampankatta.`;
    routeAutoInfo.textContent = how.auto_cab || `Autos and taxis readily available from Mangaluru Central Railway Station (~${evt.area}).`;
    routeTransitInfo.textContent = how.nearest_transit || `Mangaluru Central (MAQ) | KSRTC Bejai Bus Stand | Mangaluru Airport (IXE)`;

    routeModal.classList.add("active");
    routeModal.setAttribute("aria-hidden", "false");
  };

  function closeRouteModal() {
    routeModal.classList.remove("active");
    routeModal.setAttribute("aria-hidden", "true");
    routeMapIframe.src = "about:blank";
  }

  closeRouteBtn.addEventListener("click", closeRouteModal);
  dismissRouteBtn.addEventListener("click", closeRouteModal);
  routeModal.addEventListener("click", (e) => {
    if (e.target === routeModal) {
      closeRouteModal();
    }
  });

  // Render Event Card
  function renderEventCard(evt) {
    if (evt.id) {
      eventsCache.set(evt.id, evt);
    }

    const catClass = getCategoryClass(evt.category);
    const feeLower = (evt.entry_fee || "").toLowerCase();
    const isFree = feeLower.includes("free") || feeLower === "0" || feeLower === "₹0";
    const feeClass = isFree ? "fee-free" : "fee-paid";
    const formattedDate = formatDateString(evt.date);
    const how = evt.how_to_reach || {};
    const busPreview = how.bus ? how.bus.substring(0, 95) + (how.bus.length > 95 ? "..." : "") : `Buses to ${evt.area} from State Bank`;

    return `
      <div class="event-card" id="card-${escapeHtml(evt.id)}">
        <div class="card-header">
          <div class="category-badge ${catClass}">
            <span>●</span> ${escapeHtml(evt.category)}
          </div>
          <h3 class="card-title">${escapeHtml(evt.title)}</h3>
        </div>

        <div class="card-details">
          <div class="detail-row">
            <svg class="detail-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>
              <line x1="16" y1="2" x2="16" y2="6"></line>
              <line x1="8" y1="2" x2="8" y2="6"></line>
              <line x1="3" y1="10" x2="18" y2="10"></line>
            </svg>
            <span><strong>${escapeHtml(formattedDate)}</strong> • ${escapeHtml(evt.time)}</span>
          </div>

          <div class="detail-row">
            <svg class="detail-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path>
              <circle cx="12" cy="10" r="3"></circle>
            </svg>
            <span><strong>${escapeHtml(evt.venue)}</strong>, ${escapeHtml(evt.area)}<br><small style="color: #64748b;">(Landmark: ${escapeHtml(evt.landmark)})</small></span>
          </div>

          <div>
            <span class="fee-badge ${feeClass}">
              ${isFree ? "🎟️ Free Entry" : `💳 Entry: ${escapeHtml(evt.entry_fee)}`}
            </span>
          </div>
        </div>

        <div class="card-desc">
          ${escapeHtml(evt.description)}
        </div>

        <div class="card-transit-box">
          <div class="transit-mini-row">
            <span>🚌</span>
            <span>${escapeHtml(busPreview)}</span>
          </div>
          <button class="btn btn-route" onclick="window.showRouteGuide('${escapeHtml(evt.id)}')">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polygon points="3 11 22 2 13 21 11 13 3 11"></polygon>
            </svg>
            <span>View Route Map & Tourist Transit</span>
          </button>
        </div>
      </div>
    `;
  }

  // Reveal messages stream and hide hero
  function switchToChatMode() {
    if (!heroWelcome.classList.contains("hidden")) {
      heroWelcome.classList.add("hidden");
      heroWelcome.style.display = "none";
      messagesStream.classList.remove("hidden");
    }
  }

  // Reset to clean hero view
  newChatBtn.addEventListener("click", () => {
    messagesStream.innerHTML = "";
    messagesStream.classList.add("hidden");
    heroWelcome.style.display = "flex";
    heroWelcome.classList.remove("hidden");
    userInput.value = "";
    userInput.focus();
    showToast("✨ Started a fresh conversation with WhatsUp Kudla!");
  });

  // Append User Message Row
  function appendUserMessage(text) {
    switchToChatMode();

    const row = document.createElement("div");
    row.className = "chat-row user-row";
    row.innerHTML = `
      <div class="avatar-circle user-avatar-circle">👤</div>
      <div class="chat-bubble-wrap">
        <div class="chat-sender-header">
          <span class="chat-sender-name">You</span>
          <span>•</span>
          <span>${getTimeString()}</span>
        </div>
        <div class="chat-bubble user-bubble">${escapeHtml(text)}</div>
      </div>
    `;
    messagesStream.appendChild(row);
    scrollToBottom();
  }

  // Typing Indicator Row
  function showTypingIndicator() {
    const row = document.createElement("div");
    row.className = "chat-row bot-row";
    row.id = "typing-row";
    row.innerHTML = `
      <div class="avatar-circle bot-avatar-circle">
        <svg width="24" height="24" viewBox="0 0 48 48"><use href="#whatsu-kudla-symbol" /></svg>
      </div>
      <div class="chat-bubble-wrap">
        <div class="chat-sender-header">
          <span class="chat-sender-name">WhatsUp Kudla</span>
          <span>•</span>
          <span>Thinking...</span>
        </div>
        <div class="typing-bubble">
          <div class="typing-dot"></div>
          <div class="typing-dot"></div>
          <div class="typing-dot"></div>
        </div>
      </div>
    `;
    messagesStream.appendChild(row);
    scrollToBottom();
  }

  function removeTypingIndicator() {
    const indicator = document.getElementById("typing-row");
    if (indicator) {
      indicator.remove();
    }
  }

  // Append Bot Message Row
  function appendBotMessage(reply, events = []) {
    switchToChatMode();

    const row = document.createElement("div");
    row.className = "chat-row bot-row";

    let eventsHtml = "";
    if (events && events.length > 0) {
      const cardsHtml = events.map(evt => renderEventCard(evt)).join("");
      eventsHtml = `<div class="event-cards-container">${cardsHtml}</div>`;
    }

    row.innerHTML = `
      <div class="avatar-circle bot-avatar-circle">
        <svg width="24" height="24" viewBox="0 0 48 48"><use href="#whatsu-kudla-symbol" /></svg>
      </div>
      <div class="chat-bubble-wrap">
        <div class="chat-sender-header">
          <span class="chat-sender-name">WhatsUp Kudla</span>
          <span>•</span>
          <span>${getTimeString()}</span>
        </div>
        <div class="chat-bubble bot-bubble">
          ${formatBotText(reply)}
          ${eventsHtml}
        </div>
      </div>
    `;
    messagesStream.appendChild(row);
    scrollToBottom();
  }

  // Send Message Logic
  async function sendMessage(messageText) {
    const msg = messageText.trim();
    if (!msg) return;

    appendUserMessage(msg);
    userInput.value = "";
    userInput.disabled = true;
    sendBtn.disabled = true;
    showTypingIndicator();

    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg })
      });

      removeTypingIndicator();

      if (!response.ok) {
        throw new Error(`Server returned status ${response.status}`);
      }

      const data = await response.json();
      appendBotMessage(data.reply, data.events);
    } catch (err) {
      console.error("Chat error:", err);
      removeTypingIndicator();
      appendBotMessage("Namaskara! I encountered a temporary connection issue. Please make sure WhatsUp Kudla is running on port 8001 and try again.", []);
    } finally {
      userInput.disabled = false;
      sendBtn.disabled = false;
      userInput.focus();
    }
  }

  // Form submit
  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(userInput.value);
  });

  // Starter Cards Click
  starterCards.forEach(card => {
    card.addEventListener("click", () => {
      const query = card.getAttribute("data-query");
      if (query) {
        sendMessage(query);
      }
    });
  });

  // Suggestion Chips Click
  chips.forEach(chip => {
    chip.addEventListener("click", () => {
      const query = chip.getAttribute("data-query");
      if (query) {
        sendMessage(query);
      }
    });
  });

  // Modal Handlers
  function openModal() {
    addEventModal.classList.add("active");
    addEventModal.setAttribute("aria-hidden", "false");
    document.getElementById("event-title").focus();
  }

  function closeModal() {
    addEventModal.classList.remove("active");
    addEventModal.setAttribute("aria-hidden", "true");
    addEventForm.reset();
  }

  openModalBtn.addEventListener("click", openModal);
  closeModalBtn.addEventListener("click", closeModal);
  cancelEventBtn.addEventListener("click", closeModal);

  addEventModal.addEventListener("click", (e) => {
    if (e.target === addEventModal) {
      closeModal();
    }
  });

  // Add Event Form Submit
  addEventForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const submitBtn = document.getElementById("submit-event-btn");
    submitBtn.disabled = true;
    submitBtn.textContent = "Saving...";

    const title = document.getElementById("event-title").value.trim();
    const category = document.getElementById("event-category").value;
    const date = document.getElementById("event-date").value;
    const time = document.getElementById("event-time").value.trim();
    const fee = document.getElementById("event-fee").value.trim();
    const venue = document.getElementById("event-venue").value.trim();
    const area = document.getElementById("event-area").value.trim();
    const landmark = document.getElementById("event-landmark").value.trim();
    const busTips = document.getElementById("event-bus").value.trim();
    const description = document.getElementById("event-desc").value.trim();

    const destinationQuery = encodeURIComponent(`${venue} ${area} Mangaluru`);
    const newEvent = {
      title,
      category,
      date,
      time,
      entry_fee: fee,
      venue,
      area,
      landmark,
      description,
      map_url: `https://www.google.com/maps/dir/?api=1&destination=${destinationQuery}`,
      how_to_reach: {
        bus: busTips || `Board city buses heading towards ${area} from State Bank / Hampankatta.`,
        auto_cab: `Direct auto-rickshaws and cabs available from Mangaluru Central Railway Station (~${area}).`,
        nearest_transit: "Mangaluru Central (MAQ) | KSRTC Bejai Bus Stand"
      }
    };

    try {
      const response = await fetch("/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newEvent)
      });

      if (!response.ok) {
        throw new Error("Failed to save event");
      }

      const result = await response.json();
      eventsCache.set(result.event.id, result.event);
      closeModal();
      showToast("✨ Event & Route added to WhatsUp Kudla catalog!");
      checkBackendStatus();

      appendBotMessage(
        `🎉 **New Event Added Live!**\n\nI've added **"${newEvent.title}"** to our Mangaluru catalog with turn-by-turn route maps and transit tips. You can now ask me how tourists can reach this venue!`,
        [result.event]
      );
    } catch (err) {
      console.error("Error adding event:", err);
      alert("Error adding event. Please check the backend connection.");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Save to Catalog";
    }
  });
});

