/* QuickBasket Customer Web Chat (Feature 7, W1 to W8)
 * Holds no keys or secrets. Calls only the same-origin QuickBasket backend:
 * /api/login, /api/chat, /api/tickets, /api/logout.
 */

(function () {
  "use strict";

  const SESSION_KEY = "qb_session";
  const HANDOVER_TEXT = "I want to talk to a person.";
  const REPLY_WITHIN_24H = "Our team replies within 24 hours.";

  const state = {
    token: null,
    customerId: null,
    name: "",
    chatId: makeChatId(),
    conversation: [],
    busy: false,
    requestSeq: 0,
    activeEpoch: 0,
    lastFailedMessage: null,
    lockTimer: null,
  };

  // DOM references
  const loginView = document.getElementById("login-view");
  const appShell = document.getElementById("app-shell");
  const chatView = document.getElementById("chat-view");
  const ticketsView = document.getElementById("tickets-view");

  const loginForm = document.getElementById("login-form");
  const customerIdInput = document.getElementById("customer-id");
  const last4Input = document.getElementById("last4");
  const loginBtn = document.getElementById("login-btn");
  const loginMessage = document.getElementById("login-message");

  const customerNameEl = document.getElementById("customer-name");
  const myTicketsBtn = document.getElementById("my-tickets-btn");
  const newChatBtn = document.getElementById("new-chat-btn");
  const logoutBtn = document.getElementById("logout-btn");
  const backToChatBtn = document.getElementById("back-to-chat-btn");

  const conversationEl = document.getElementById("conversation");
  const typingNote = document.getElementById("typing-note");
  const chatError = document.getElementById("chat-error");
  const chatErrorText = document.getElementById("chat-error-text");
  const retryBtn = document.getElementById("retry-btn");

  const chatForm = document.getElementById("chat-form");
  const messageInput = document.getElementById("message-input");
  const sendBtn = document.getElementById("send-btn");
  const talkBtn = document.getElementById("talk-btn");

  const ticketsList = document.getElementById("tickets-list");
  const ticketsEmpty = document.getElementById("tickets-empty");
  const ticketsError = document.getElementById("tickets-error");

  function makeChatId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return "chat-" + window.crypto.randomUUID();
    }
    return "chat-" + Date.now() + "-" + Math.random().toString(16).slice(2, 10);
  }

  function saveSession(session) {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  }

  function readSession() {
    try {
      const raw = sessionStorage.getItem(SESSION_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || !parsed.token || !parsed.customer_id) return null;
      return parsed;
    } catch (_) {
      return null;
    }
  }

  function clearSession() {
    sessionStorage.removeItem(SESSION_KEY);
  }

  function showView(name) {
    if (name === "login") {
      loginView.hidden = false;
      appShell.hidden = true;
      chatView.hidden = true;
      ticketsView.hidden = true;
      return;
    }
    loginView.hidden = true;
    appShell.hidden = false;
    chatView.hidden = name !== "chat";
    ticketsView.hidden = name !== "tickets";
  }

  function setBusy(on) {
    state.busy = Boolean(on);
    sendBtn.disabled = on;
    talkBtn.disabled = on;
    typingNote.hidden = !on;
  }

  function isStale(requestId) {
    return requestId !== state.activeEpoch;
  }

  function hideChatError() {
    chatError.hidden = true;
    chatErrorText.textContent = "";
  }

  function showChatError(text, retryableMessage) {
    chatErrorText.textContent = text;
    state.lastFailedMessage = retryableMessage || null;
    retryBtn.hidden = !retryableMessage;
    chatError.hidden = false;
  }

  function showLoginMessage(text) {
    loginMessage.textContent = text;
    loginMessage.hidden = !text;
  }

  function authHeaders() {
    return {
      "Content-Type": "application/json",
      Authorization: "Bearer " + state.token,
    };
  }

  // W1: Login
  async function login(customerId, last4) {
    const cleanId = String(customerId || "").trim().toUpperCase();
    const cleanLast4 = String(last4 || "").trim();
    showLoginMessage("");

    if (!cleanId || !cleanLast4) {
      showLoginMessage("Wrong customer ID or digits.");
      return;
    }

    loginBtn.disabled = true;
    try {
      const response = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ customer_id: cleanId, last4: cleanLast4 }),
      });

      const data = await response.json().catch(function () {
        return {};
      });

      if (response.status === 429) {
        last4Input.value = "";
        showLoginMessage(
          data.detail || "Too many wrong tries. Please wait 10 minutes and try again."
        );
        loginBtn.disabled = true;
        if (state.lockTimer) clearTimeout(state.lockTimer);
        state.lockTimer = setTimeout(function () {
          loginBtn.disabled = false;
        }, 10 * 60 * 1000);
        return;
      }

      if (!response.ok) {
        last4Input.value = "";
        showLoginMessage(data.detail || "Wrong customer ID or digits.");
        loginBtn.disabled = false;
        return;
      }

      state.token = data.token;
      state.customerId = data.customer_id;
      state.name = data.name || data.customer_id;
      saveSession({
        token: state.token,
        customer_id: state.customerId,
        name: state.name,
      });

      last4Input.value = "";
      customerNameEl.textContent = state.name;
      newChat();
      showView("chat");
      history.replaceState({ view: "chat" }, "", "#chat");
      messageInput.focus();
      loginBtn.disabled = false;
    } catch (_) {
      last4Input.value = "";
      showLoginMessage("Cannot reach QuickBasket right now. Please try again.");
      loginBtn.disabled = false;
    }
  }

  // W3: Render deduplicated sources in order, nothing when empty
  function renderSources(sources) {
    if (!Array.isArray(sources) || sources.length === 0) {
      return null;
    }
    const seen = new Set();
    const list = document.createElement("div");
    list.className = "sources-list";

    for (const source of sources) {
      const label = String(source || "").trim();
      if (!label || seen.has(label)) continue;
      seen.add(label);
      const pill = document.createElement("span");
      pill.className = "source-pill";
      pill.textContent = label;
      list.appendChild(pill);
    }

    return list.childElementCount > 0 ? list : null;
  }

  // W4: Render ticket chip; never repeat the 24-hour sentence if reply already has it
  function renderTicket(ticket, replyText) {
    if (!ticket || !ticket.ticket_id) {
      return null;
    }
    const chip = document.createElement("div");
    chip.className = "ticket-chip";

    const dot = document.createElement("span");
    dot.className = "ticket-dot status-" + String(ticket.status || "open");
    dot.setAttribute("aria-hidden", "true");
    chip.appendChild(dot);

    const status = String(ticket.status || "open");
    const has24h = String(replyText || "").includes(REPLY_WITHIN_24H);
    const label = has24h
      ? ticket.ticket_id + " · " + status
      : ticket.ticket_id + " · " + status + ". " + REPLY_WITHIN_24H;
    const text = document.createElement("span");
    text.textContent = label;
    chip.appendChild(text);

    return chip;
  }

  function appendCustomerMessage(text) {
    clearEmptyChat();
    const row = document.createElement("div");
    row.className = "message message-customer";
    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = text;
    row.appendChild(bubble);
    conversationEl.appendChild(row);
    conversationEl.scrollTop = conversationEl.scrollHeight;
  }

  // W2, W3, W4: Render assistant reply + sources + ticket
  function renderAnswer(answer) {
    clearEmptyChat();
    const row = document.createElement("div");
    row.className = "message message-assistant";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = answer.reply || "";
    row.appendChild(bubble);

    const sourcesEl = renderSources(answer.sources);
    if (sourcesEl) {
      row.appendChild(sourcesEl);
    }

    const ticketEl = renderTicket(answer.ticket, answer.reply);
    if (ticketEl) {
      row.appendChild(ticketEl);
    }

    conversationEl.appendChild(row);
    conversationEl.scrollTop = conversationEl.scrollHeight;
  }

  function clearEmptyChat() {
    const empty = conversationEl.querySelector(".empty-chat");
    if (empty) empty.remove();
  }

  function renderEmptyChat() {
    conversationEl.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "empty-chat";

    const dots = document.createElement("div");
    dots.className = "sticker-row";
    dots.setAttribute("aria-hidden", "true");
    ["dot-sky", "dot-teal", "dot-green"].forEach(function (cls) {
      const dot = document.createElement("span");
      dot.className = "sticker-dot " + cls;
      dots.appendChild(dot);
    });

    const title = document.createElement("p");
    title.className = "empty-chat-title";
    title.textContent = "How can we help today?";

    const body = document.createElement("p");
    body.className = "empty-chat-body";
    body.textContent =
      'Ask about delivery fees, orders, refunds, or press "Talk to a person".';

    wrap.appendChild(dots);
    wrap.appendChild(title);
    wrap.appendChild(body);
    conversationEl.appendChild(wrap);
  }

  // W2: Send one message
  async function sendMessage(text) {
    if (state.busy) return;
    if (!state.token) {
      logout();
      return;
    }

    const trimmed = String(text || "").trim();
    if (!trimmed) return;

    hideChatError();
    const epoch = state.activeEpoch;
    state.conversation.push({ role: "customer", text: trimmed });
    appendCustomerMessage(trimmed);
    messageInput.value = "";
    setBusy(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          chat_id: state.chatId,
          message: trimmed,
        }),
      });

      if (isStale(epoch) || !state.token) return;

      if (response.status === 401) {
        logout();
        return;
      }

      const data = await response.json().catch(function () {
        return {};
      });

      if (isStale(epoch) || !state.token) return;

      if (!response.ok) {
        showChatError(
          data.detail || "Sorry, something went wrong. Please try again.",
          trimmed
        );
        return;
      }

      state.conversation.push({
        role: "assistant",
        text: data.reply || "",
        sources: data.sources || [],
        ticket: data.ticket || null,
      });
      renderAnswer({
        reply: data.reply || "",
        sources: data.sources || [],
        ticket: data.ticket || null,
      });
    } catch (_) {
      if (isStale(epoch) || !state.token) return;
      messageInput.value = trimmed;
      showChatError("Cannot reach QuickBasket right now.", trimmed);
    } finally {
      if (!isStale(epoch)) {
        setBusy(false);
      }
    }
  }

  // W5: Load customer's own tickets
  async function loadTickets() {
    if (!state.token) {
      logout();
      return;
    }
    ticketsError.hidden = true;
    ticketsEmpty.hidden = true;
    ticketsList.innerHTML = "";
    showView("tickets");

    const epoch = state.activeEpoch;
    try {
      const response = await fetch("/api/tickets", {
        method: "GET",
        headers: authHeaders(),
      });

      if (isStale(epoch) || !state.token) return;

      if (response.status === 401) {
        logout();
        return;
      }

      const data = await response.json().catch(function () {
        return {};
      });

      if (!response.ok) {
        ticketsError.textContent = data.detail || "Could not load your tickets right now.";
        ticketsError.hidden = false;
        return;
      }

      const tickets = Array.isArray(data.tickets) ? data.tickets : [];
      if (tickets.length === 0) {
        ticketsEmpty.hidden = false;
        return;
      }

      for (const ticket of tickets) {
        const card = document.createElement("article");
        card.className = "ticket-row";

        const top = document.createElement("div");
        top.className = "ticket-row-top";

        const idEl = document.createElement("span");
        idEl.className = "ticket-id";
        idEl.textContent = ticket.ticket_id;

        const statusPill = document.createElement("span");
        statusPill.className = "ticket-status-pill";
        const dot = document.createElement("span");
        dot.className = "ticket-dot status-" + String(ticket.status || "open");
        dot.setAttribute("aria-hidden", "true");
        const statusText = document.createElement("span");
        statusText.textContent = ticket.status || "open";
        statusPill.appendChild(dot);
        statusPill.appendChild(statusText);

        top.appendChild(idEl);
        top.appendChild(statusPill);
        card.appendChild(top);

        const summary = document.createElement("p");
        summary.className = "ticket-summary";
        summary.textContent = ticket.summary || "";
        card.appendChild(summary);

        if (ticket.staff_reply) {
          const replyBox = document.createElement("p");
          replyBox.className = "ticket-reply";
          const label = document.createElement("span");
          label.className = "ticket-reply-label";
          label.textContent = "Team reply";
          replyBox.appendChild(label);
          replyBox.appendChild(document.createTextNode(ticket.staff_reply));
          card.appendChild(replyBox);
        }

        ticketsList.appendChild(card);
      }
    } catch (_) {
      if (isStale(epoch) || !state.token) return;
      ticketsError.textContent = "Cannot reach QuickBasket right now.";
      ticketsError.hidden = false;
    }
  }

  // W6: Talk to a person button
  async function talkToPerson() {
    if (state.busy) return;
    await sendMessage(HANDOVER_TEXT);
  }

  // W7: New chat
  function newChat() {
    state.activeEpoch += 1;
    state.chatId = makeChatId();
    state.conversation = [];
    state.lastFailedMessage = null;
    hideChatError();
    setBusy(false);
    renderEmptyChat();
    if (state.token) {
      showView("chat");
    }
  }

  // W7: Log out
  function logout() {
    const token = state.token;
    state.activeEpoch += 1;
    state.token = null;
    state.customerId = null;
    state.name = "";
    state.conversation = [];
    state.lastFailedMessage = null;
    clearSession();
    setBusy(false);
    hideChatError();
    renderEmptyChat();
    customerIdInput.value = "";
    last4Input.value = "";
    showLoginMessage("");
    showView("login");
    history.replaceState({ view: "login" }, "", "#login");

    if (token) {
      fetch("/api/logout", {
        method: "POST",
        headers: { Authorization: "Bearer " + token },
      }).catch(function () {
        // Ignore network errors on logout; local session is already cleared.
      });
    }
  }

  function guardLoggedOut() {
    const saved = readSession();
    if (!saved) {
      state.token = null;
      showView("login");
      return false;
    }
    return true;
  }

  // Event listeners
  loginForm.addEventListener("submit", function (event) {
    event.preventDefault();
    login(customerIdInput.value, last4Input.value);
  });

  chatForm.addEventListener("submit", function (event) {
    event.preventDefault();
    sendMessage(messageInput.value);
  });

  messageInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(messageInput.value);
    }
  });

  talkBtn.addEventListener("click", function () {
    talkToPerson();
  });

  myTicketsBtn.addEventListener("click", function () {
    loadTickets();
  });

  backToChatBtn.addEventListener("click", function () {
    showView("chat");
  });

  newChatBtn.addEventListener("click", function () {
    newChat();
  });

  logoutBtn.addEventListener("click", function () {
    logout();
  });

  retryBtn.addEventListener("click", function () {
    if (state.lastFailedMessage) {
      const msg = state.lastFailedMessage;
      hideChatError();
      sendMessage(msg);
    }
  });

  // W7-c: Browser Back / BFCache stays logged out after logout
  window.addEventListener("pageshow", function () {
    if (!state.token) {
      guardLoggedOut();
    }
  });

  window.addEventListener("popstate", function () {
    if (!state.token) {
      showView("login");
      return;
    }
    guardLoggedOut();
  });

  // Boot: restore session on page refresh if still logged in
  const existing = readSession();
  if (existing) {
    state.token = existing.token;
    state.customerId = existing.customer_id;
    state.name = existing.name || existing.customer_id;
    customerNameEl.textContent = state.name;
    newChat();
    showView("chat");
  } else {
    showView("login");
  }
})();
