"use strict";
(() => {
  const byId = (id) => document.getElementById(id);
  const elements = {
    searchForm: byId("search-form"), date: byId("search-date"), slot: byId("search-slot"),
    party: byId("search-party"), mode: byId("search-mode"), available: byId("search-available"),
    sort: byId("search-sort"), rooms: byId("rooms-list"), resultsStatus: byId("results-status"),
    error: byId("results-error"), empty: byId("results-empty"), message: byId("global-message"),
    authDialog: byId("auth-dialog"), bookingDialog: byId("booking-dialog"),
    confirmationDialog: byId("confirmation-dialog"), authForm: byId("auth-form"),
    bookingForm: byId("booking-form"), bookings: byId("bookings-list"),
    bookingsStatus: byId("bookings-status"),
  };
  const state = {user: null, csrf: null, metadata: null, query: null, searchVersion: 0,
    bookingsVersion: 0, authVersion: 0, searchController: null, bookingsController: null,
    authMode: "login", authBusy: false, bookingBusy: false, selected: null,
    afterLogin: null, attempts: new Map(), cancelBusy: new Set(), initialized: false};

  class ApiError extends Error {
    constructor(status, message) { super(message); this.status = status; }
  }
  function node(tag, className, text) {
    const result = document.createElement(tag);
    if (className) result.className = className;
    if (text !== undefined) result.textContent = String(text);
    return result;
  }
  function setMessage(text, isError = false) {
    elements.message.textContent = text;
    elements.message.classList.toggle("error", isError);
    elements.message.hidden = !text;
  }
  function formError(id, text) { byId(id).textContent = text; byId(id).hidden = !text; }
  async function api(path, options = {}) {
    let response;
    try {
      response = await fetch(path, {credentials: "same-origin", ...options,
        headers: {"Accept": "application/json", ...(options.body ? {"Content-Type": "application/json"} : {}), ...options.headers}});
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new ApiError(0, "The connection was interrupted. Check your connection and try again.");
    }
    let data = null;
    if (response.status !== 204) {
      try { data = await response.json(); } catch (_) { /* A proxy may return a non-JSON error. */ }
    }
    if (!response.ok) {
      const detail = data && data.detail;
      const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((item) => item.msg || "Invalid input").join(". ") : "The service could not complete this request. Please try again.";
      throw new ApiError(response.status, message);
    }
    if (response.status !== 204 && !data) throw new ApiError(0, "The service returned an unreadable response. Please retry.");
    return data;
  }
  function queryFromControls() {
    return {date: elements.date.value, slot: elements.slot.value, party_size: Number(elements.party.value),
      booking_mode: elements.mode.value, available_only: elements.available.checked, sort: elements.sort.value};
  }
  function queryParams(query) {
    const params = new URLSearchParams({date: query.date, slot: query.slot, party_size: String(query.party_size), sort: query.sort});
    if (query.booking_mode) params.set("booking_mode", query.booking_mode);
    if (query.available_only) params.set("available_only", "true");
    return params;
  }
  function prettyDate(day, short = false) {
    const [year, month, date] = day.split("-").map(Number);
    return new Intl.DateTimeFormat("en-GB", {timeZone: "UTC", weekday: short ? "short" : "long", day: "numeric", month: "short"}).format(new Date(Date.UTC(year, month - 1, date)));
  }
  function nextDate(day) {
    const value = new Date(day + "T12:00:00Z"); value.setUTCDate(value.getUTCDate() + 1);
    return value.toISOString().slice(0, 10);
  }
  function slotRange(slot) { return slot + "–" + String(Number(slot.slice(0, 2)) + 1).padStart(2, "0") + ":00"; }
  function people(count) { return count + (count === 1 ? " person" : " people"); }
  function clearSession() {
    state.authVersion += 1; state.user = null; state.csrf = null; state.attempts.clear();
    state.bookingsVersion += 1;
    if (state.bookingsController) state.bookingsController.abort();
    updateAccount(); elements.bookings.replaceChildren();
    elements.bookingsStatus.textContent = "Sign in to see and manage your reservations.";
  }
  function updateAccount() {
    byId("account-name").textContent = state.user ? state.user.name : "";
    byId("account-name").hidden = !state.user;
    byId("sign-in-button").hidden = Boolean(state.user);
    byId("sign-out-button").hidden = !state.user;
  }
  async function loadSession() {
    const version = state.authVersion;
    try {
      const data = await api("/api/auth/session");
      if (version !== state.authVersion) return;
      state.user = data.user; state.csrf = data.csrf_token; updateAccount();
      if (state.query) await loadBookings();
    } catch (error) {
      if (version !== state.authVersion) return;
      if (error.status === 401) clearSession();
      else setMessage("We couldn’t check your sign-in status. " + error.message, true);
    }
  }
  function renderRooms(rooms, query) {
    elements.rooms.replaceChildren();
    for (const room of rooms) {
      const shared = room.booking_mode === "shared_seats";
      const card = node("article", "room-card" + (room.available ? "" : " unavailable"));
      const main = node("div", "room-main");
      main.append(node("p", "room-type", shared ? "LIBRARY · SHARED SEATS" : "GROUP ROOM · EXCLUSIVE"), node("h3", "room-title", room.name), node("p", "room-campus", room.campus));
      const capacity = node("div", "room-capacity");
      capacity.append(node("span", "capacity-number", room.capacity), node("span", "capacity-label", "total seats"));
      const bottom = node("div", "room-bottom");
      let badge = room.available ? (shared ? room.remaining_seats + " seats remaining" : "Room available") : "Unavailable";
      if (!room.available && shared && room.remaining_seats > 0) badge = room.remaining_seats + " seats remaining";
      let description = shared ? "Share the space, reserve your seats." : "One group. The whole room.";
      if (!room.available) {
        description = room.configuration_review_required ? "This room is temporarily under review." : !room.suitable ? "Your group exceeds this room’s capacity." : shared && room.remaining_seats < query.party_size ? "Not enough seats for your group." : "Choose another room or time.";
      }
      bottom.append(node("span", "availability-badge" + (!room.available ? " unavailable-badge" : ""), badge), node("p", "availability-description", description));
      const reserve = node("button", "button room-action", room.available ? (shared ? "Reserve " + query.party_size + (query.party_size === 1 ? " seat" : " seats") : "Reserve room") : "Unavailable");
      reserve.type = "button"; reserve.disabled = !room.available;
      reserve.setAttribute("aria-label", reserve.textContent + " · " + room.name);
      reserve.addEventListener("click", () => selectRoom(room, query));
      card.append(main, capacity, bottom, reserve); elements.rooms.append(card);
    }
  }
  async function search({persist = true} = {}) {
    if (!state.initialized || !elements.searchForm.reportValidity()) return;
    const query = queryFromControls();
    if (!Number.isInteger(query.party_size) || query.party_size < 1 || query.party_size > 100) return;
    state.query = {...query};
    if (persist) history.replaceState(null, "", location.pathname + "?" + queryParams(query));
    const version = ++state.searchVersion;
    if (state.searchController) state.searchController.abort();
    state.searchController = new AbortController();
    elements.rooms.setAttribute("aria-busy", "true"); elements.rooms.replaceChildren();
    elements.empty.hidden = true; elements.error.hidden = true;
    elements.resultsStatus.textContent = "Checking availability…";
    byId("search-summary").textContent = prettyDate(query.date, true) + " · " + slotRange(query.slot);
    byId("bookings-date").textContent = prettyDate(query.date);
    loadBookings();
    try {
      const data = await api("/api/rooms/search?" + queryParams(query), {signal: state.searchController.signal});
      if (version !== state.searchVersion) return;
      renderRooms(data.rooms, query);
      const availableCount = data.rooms.filter((room) => room.available).length;
      elements.resultsStatus.textContent = data.rooms.length + (data.rooms.length === 1 ? " space" : " spaces") + " · " + availableCount + " available for " + people(query.party_size);
      elements.empty.hidden = data.rooms.length !== 0;
    } catch (error) {
      if (error.name === "AbortError" || version !== state.searchVersion) return;
      elements.resultsStatus.textContent = "Availability could not be checked.";
      byId("results-error-detail").textContent = error.message;
      elements.error.hidden = false;
    } finally { if (version === state.searchVersion) elements.rooms.setAttribute("aria-busy", "false"); }
  }
  function authMode(mode) {
    state.authMode = mode;
    const register = mode === "register";
    byId("auth-heading").textContent = register ? "Make yourself at home." : "Welcome back.";
    byId("auth-name-field").hidden = !register; byId("auth-name").required = register;
    byId("auth-password").minLength = register ? 12 : 1;
    byId("auth-password").autocomplete = register ? "new-password" : "current-password";
    byId("password-help").hidden = !register;
    byId("auth-submit").textContent = register ? "Create account & sign in" : "Sign in";
    for (const [id, active] of [["auth-sign-in-tab", !register], ["auth-register-tab", register]]) {
      byId(id).classList.toggle("active", active); byId(id).setAttribute("aria-pressed", String(active));
    }
    formError("auth-error", "");
  }
  function showAuth(afterLogin = null) {
    state.afterLogin = afterLogin; authMode("login");
    if (!elements.authDialog.open) elements.authDialog.showModal();
  }
  function selectRoom(room, query) {
    const selection = {room, query: {...query}};
    if (!state.user) { showAuth(selection); return; }
    openBooking(selection);
  }
  function openBooking(selection) {
    state.selected = selection;
    const {room, query} = selection;
    byId("booking-room-name").textContent = room.name;
    byId("booking-details").textContent = prettyDate(query.date) + " · " + slotRange(query.slot) + " · " + people(query.party_size);
    byId("booking-mode-note").textContent = room.booking_mode === "shared_seats" ? "You are reserving " + query.party_size + (query.party_size === 1 ? " seat" : " seats") + " in a shared library room." : "This reservation gives your group exclusive use of the whole room.";
    byId("booking-purpose").value = "Study"; formError("booking-error", "");
    byId("booking-submit").textContent = "Confirm reservation";
    elements.bookingDialog.showModal();
  }
  async function submitAuth(event) {
    event.preventDefault();
    if (state.authBusy || !elements.authForm.reportValidity()) return;
    state.authBusy = true;
    const submit = byId("auth-submit"); submit.disabled = true;
    byId("auth-sign-in-tab").disabled = true; byId("auth-register-tab").disabled = true;
    formError("auth-error", "");
    const body = {email: byId("auth-email").value, password: byId("auth-password").value};
    let registered = false;
    try {
      if (state.authMode === "register") {
        submit.textContent = "Creating account…";
        await api("/api/auth/register", {method: "POST", body: JSON.stringify({...body, name: byId("auth-name").value})});
        registered = true;
      }
      submit.textContent = "Signing in…";
      const data = await api("/api/auth/login", {method: "POST", body: JSON.stringify(body)});
      state.authVersion += 1; state.user = data.user; state.csrf = data.csrf_token; state.attempts.clear();
      updateAccount(); elements.authDialog.close(); byId("auth-password").value = "";
      setMessage(registered ? "Your project account is ready. You’re signed in." : "You’re signed in. Choose your space.");
      loadBookings();
      const selection = state.afterLogin; state.afterLogin = null;
      if (selection) openBooking(selection);
    } catch (error) {
      if (registered) authMode("login");
      formError("auth-error", (registered ? "Your account was created. Please sign in again. " : "") + error.message);
    } finally {
      state.authBusy = false; submit.disabled = false;
      byId("auth-sign-in-tab").disabled = false; byId("auth-register-tab").disabled = false;
      submit.textContent = state.authMode === "register" ? "Create account & sign in" : "Sign in";
    }
  }
  async function submitBooking(event) {
    event.preventDefault();
    if (state.bookingBusy || !state.selected || !elements.bookingForm.reportValidity()) return;
    if (!state.user || !state.csrf) { elements.bookingDialog.close(); showAuth(state.selected); return; }
    const {room, query} = state.selected;
    const body = {room_id: room.id, date: query.date, slot: query.slot, party_size: query.party_size, purpose: byId("booking-purpose").value.trim()};
    if (!body.purpose) { formError("booking-error", "Enter a booking purpose."); return; }
    const fingerprint = state.user.user_id + ":" + JSON.stringify(body);
    // A lost response may hide a committed booking. Reuse this key for the same intent.
    if (!state.attempts.has(fingerprint)) state.attempts.set(fingerprint, crypto.randomUUID());
    const key = state.attempts.get(fingerprint), authVersion = state.authVersion;
    state.bookingBusy = true; byId("booking-submit").disabled = true; byId("booking-submit").textContent = "Saving your reservation…";
    formError("booking-error", "");
    try {
      const booking = await api("/api/bookings", {method: "POST", headers: {"X-CSRF-Token": state.csrf, "Idempotency-Key": key}, body: JSON.stringify(body)});
      if (authVersion !== state.authVersion) return;
      // A readable success resolves this intent; a later explicit reservation is a new intent.
      state.attempts.delete(fingerprint);
      elements.bookingDialog.close();
      byId("confirmation-heading").textContent = booking.status === "CANCELLED" ? "This reservation was cancelled." : "Your space is ready.";
      byId("confirmation-details").textContent = booking.room_name + " · " + prettyDate(booking.date) + " · " + slotRange(booking.slot) + " · " + people(booking.party_size);
      elements.confirmationDialog.showModal(); setMessage(booking.status === "CANCELLED" ? "This earlier reservation was cancelled. You can reserve the space again." : "Reservation saved. You’ll find it in My bookings.");
      await search();
    } catch (error) {
      if (error.status === 401) { clearSession(); elements.bookingDialog.close(); showAuth(state.selected); setMessage("Your session expired. Sign in to continue.", true); }
      else if (error.status === 409) {
        formError("booking-error", error.message + " Availability has been refreshed. Choose another space or close this window and try a different time.");
        setMessage("That space changed while you were choosing. Availability is refreshed below.", true);
        await search();
      } else {
        formError("booking-error", [0, 503].includes(error.status) ? "We couldn’t verify whether the reservation was saved. Check My bookings or retry safely here. " + error.message : error.message);
      }
    } finally {
      state.bookingBusy = false; byId("booking-submit").disabled = false; byId("booking-submit").textContent = "Confirm reservation";
    }
  }
  function notificationLabel(status) {
    return ({PENDING: "Waiting for background processing", DISPATCHING: "Being added to the processing queue", QUEUED: "Queued for background processing", SIMULATED: "Simulated confirmation recorded (no email)", SUPPRESSED: "Skipped because the booking was cancelled or the slot started", FAILED: "Processing failed; operator recovery needed"})[status] || "Status unavailable";
  }
  async function loadBookings() {
    const version = ++state.bookingsVersion;
    if (state.bookingsController) state.bookingsController.abort();
    elements.bookings.replaceChildren();
    if (!state.user || !state.query) { elements.bookingsStatus.textContent = "Sign in to see and manage your reservations."; return; }
    state.bookingsController = new AbortController();
    elements.bookingsStatus.textContent = "Loading your bookings…";
    const day = state.query.date;
    try {
      const data = await api("/api/bookings?" + new URLSearchParams({date: day}), {signal: state.bookingsController.signal});
      if (version !== state.bookingsVersion || !state.user) return;
      const bookings = data.bookings.slice().sort((left, right) => left.slot.localeCompare(right.slot) || left.booking_id.localeCompare(right.booking_id));
      elements.bookingsStatus.textContent = bookings.length ? "" : "No reservations for this date. Find a room above to get started.";
      for (const booking of bookings) {
        const cancelled = booking.status === "CANCELLED";
        const row = node("article", "booking-row" + (cancelled ? " cancelled" : ""));
        const details = node("div");
        details.append(node("h3", "", booking.room_name), node("p", "", slotRange(booking.slot) + " · " + people(booking.party_size) + " · " + (booking.booking_mode === "shared_seats" ? "Shared library seats" : "Exclusive room")), node("p", "booking-purpose", booking.purpose), node("p", "notification-status", "Background confirmation: " + notificationLabel(booking.notification_status)));
        if (booking.cancellation_notification_status) details.append(node("p", "notification-status", "Cancellation processing: " + notificationLabel(booking.cancellation_notification_status)));
        row.append(details, node("span", "booking-status", cancelled ? "Cancelled" : "Confirmed"));
        if (!cancelled) {
          const cancel = node("button", "button button-outline", "Cancel booking"); cancel.type = "button";
          cancel.disabled = state.cancelBusy.has(booking.booking_id);
          cancel.setAttribute("aria-label", "Cancel booking · " + booking.room_name + " · " + booking.slot);
          cancel.addEventListener("click", () => cancelBooking(booking, cancel)); row.append(cancel);
        }
        elements.bookings.append(row);
      }
    } catch (error) {
      if (error.name === "AbortError" || version !== state.bookingsVersion) return;
      if (error.status === 401) clearSession();
      else { elements.bookingsStatus.textContent = "We couldn’t load your bookings. " + error.message; const retry = node("button", "button button-outline", "Retry bookings"); retry.type = "button"; retry.addEventListener("click", loadBookings); elements.bookings.append(retry); }
    }
  }
  async function cancelBooking(booking, button) {
    if (state.cancelBusy.has(booking.booking_id)) return;
    state.cancelBusy.add(booking.booking_id); button.disabled = true; button.textContent = "Cancelling…";
    try {
      await api("/api/bookings/" + encodeURIComponent(booking.booking_id) + "?" + new URLSearchParams({date: booking.date}), {method: "DELETE", headers: {"X-CSRF-Token": state.csrf}});
      setMessage("Reservation cancelled. The space is available to book again.");
      await search();
    } catch (error) {
      if (error.status === 401) clearSession();
      setMessage(error.status === 0 ? "We couldn’t verify the cancellation. Retry safely: cancellation releases capacity only once. " + error.message : error.message, true);
      await loadBookings();
    } finally { state.cancelBusy.delete(booking.booking_id); button.disabled = false; button.textContent = "Cancel booking"; }
  }
  async function logout() {
    const button = byId("sign-out-button"); button.disabled = true;
    try { await api("/api/auth/logout", {method: "POST", headers: {"X-CSRF-Token": state.csrf}}); clearSession(); setMessage("You’re signed out."); }
    catch (error) { if (error.status === 401) clearSession(); setMessage(error.message, true); }
    finally { button.disabled = false; }
  }
  function initializeFilters(metadata) {
    const params = new URLSearchParams(location.search);
    const today = metadata.local_today || new Intl.DateTimeFormat("en-CA", {timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit"}).format(new Date());
    const currentHour = Number(new Intl.DateTimeFormat("en-GB", {timeZone: "Europe/Madrid", hour: "2-digit", hourCycle: "h23"}).format(new Date()));
    let defaultDate = today, defaultSlot = metadata.time_slots.find((slot) => Number(slot.slice(0, 2)) > currentHour);
    if (!defaultSlot) { defaultDate = nextDate(today); defaultSlot = metadata.time_slots[0]; }
    elements.date.min = today; if (metadata.max_booking_date) elements.date.max = metadata.max_booking_date;
    elements.slot.replaceChildren(...metadata.time_slots.map((slot) => { const option = node("option", "", slotRange(slot)); option.value = slot; return option; }));
    elements.date.value = params.get("date") || defaultDate;
    elements.slot.value = metadata.time_slots.includes(params.get("slot")) ? params.get("slot") : defaultSlot;
    const party = Number(params.get("party_size") || "1"); elements.party.value = Number.isInteger(party) && party >= 1 && party <= 100 ? String(party) : "1";
    elements.mode.value = ["shared_seats", "exclusive_room"].includes(params.get("booking_mode")) ? params.get("booking_mode") : "";
    elements.sort.value = ["availability", "capacity_asc", "capacity_desc"].includes(params.get("sort")) ? params.get("sort") : "availability";
    elements.available.checked = params.get("available_only") === "true";
    if (!elements.date.value) elements.date.value = defaultDate;
  }
  async function initialize() {
    try {
      state.metadata = await api("/api/rooms"); initializeFilters(state.metadata); state.initialized = true;
      await search();
    } catch (error) {
      elements.resultsStatus.textContent = "The room catalog is unavailable."; elements.rooms.setAttribute("aria-busy", "false");
      byId("results-error-detail").textContent = error.message; elements.error.hidden = false;
    }
  }
  elements.searchForm.addEventListener("submit", (event) => { event.preventDefault(); setMessage(""); search(); });
  for (const control of [elements.date, elements.slot, elements.party, elements.mode, elements.available, elements.sort]) control.addEventListener("change", () => { if (elements.searchForm.checkValidity()) search(); });
  byId("retry-search").addEventListener("click", () => state.initialized ? search() : initialize());
  byId("clear-filters").addEventListener("click", () => { elements.mode.value = ""; elements.available.checked = false; search(); });
  byId("sign-in-button").addEventListener("click", () => showAuth());
  byId("sign-out-button").addEventListener("click", logout);
  byId("auth-sign-in-tab").addEventListener("click", () => authMode("login"));
  byId("auth-register-tab").addEventListener("click", () => authMode("register"));
  elements.authForm.addEventListener("submit", submitAuth); elements.bookingForm.addEventListener("submit", submitBooking);
  for (const button of document.querySelectorAll("[data-close]")) button.addEventListener("click", () => {
    if ((button.dataset.close === "booking-dialog" && state.bookingBusy) || (button.dataset.close === "auth-dialog" && state.authBusy)) return;
    byId(button.dataset.close).close();
  });
  elements.authDialog.addEventListener("close", () => { byId("auth-password").value = ""; if (!state.user) state.afterLogin = null; });
  // Keep a pending mutation visible; closing it could make a committed response appear lost.
  elements.bookingDialog.addEventListener("cancel", (event) => { if (state.bookingBusy) event.preventDefault(); });
  elements.authDialog.addEventListener("cancel", (event) => { if (state.authBusy) event.preventDefault(); });
  byId("view-bookings").addEventListener("click", () => { elements.confirmationDialog.close(); byId("my-bookings").scrollIntoView({behavior: "auto"}); byId("bookings-heading").setAttribute("tabindex", "-1"); byId("bookings-heading").focus(); });
  window.addEventListener("popstate", () => { if (state.metadata) { initializeFilters(state.metadata); search({persist: false}); } });
  updateAccount(); initialize(); loadSession();
})();
