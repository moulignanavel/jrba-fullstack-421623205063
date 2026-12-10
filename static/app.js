// AI-assisted (Gemini), checked by me
(function () {
  "use strict";

  const landingSectionEl = document.getElementById("landing-section");
  const authSectionEl = document.getElementById("auth-section");
  const sportsSectionEl = document.getElementById("sports-section");
  const myBookingsSectionEl = document.getElementById("my-bookings-section");
  const guestNavLinksEl = document.getElementById("guest-nav-links");
  const memberNavLinksEl = document.getElementById("member-nav-links");
  const staffNavLinkEl = document.getElementById("staff-nav-link");
  const goLoginBtn = document.getElementById("go-login-btn");
  const goRegisterBtn = document.getElementById("go-register-btn");
  const dashboardHeadingEl = document.getElementById("dashboard-heading");
  const syncStatusEl = document.getElementById("sync-status");

  const messageEl = document.getElementById("message");
  const authFormsEl = document.getElementById("auth-forms");
  const accountBarEl = document.getElementById("account-bar");
  const userInfoEl = document.getElementById("user-info");
  const customerStatsEl = document.getElementById("customer-stats");
  const logoutBtn = document.getElementById("logout-btn");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  const sportFiltersEl = document.getElementById("sport-filters");
  const courtsGridEl = document.getElementById("courts-grid");
  const courtSelectEl = document.getElementById("court-select");
  const dateInputEl = document.getElementById("date-input");
  const hoursSelectEl = document.getElementById("hours-select");
  const slotsEl = document.getElementById("slots");
  const bookingSummaryEl = document.getElementById("booking-summary");
  const quoteEl = document.getElementById("quote");
  const bookBtn = document.getElementById("book-btn");

  const myBookingsEl = document.getElementById("my-bookings");
  const myBookingsEmptyEl = document.getElementById("my-bookings-empty");

  const staffDashboardEl = document.getElementById("staff-dashboard");
  const staffDateInputEl = document.getElementById("staff-date-input");
  const staffRefreshBtn = document.getElementById("staff-refresh-btn");
  const staffSummaryEl = document.getElementById("staff-summary");
  const staffBodyEl = document.getElementById("staff-bookings-body");
  const staffEmptyEl = document.getElementById("staff-empty");

  let currentUser = null;
  let selectedHour = null;
  let currentSport = "";
  let loadedCourts = [];

  function showMessage(text, kind) {
    messageEl.textContent = text;
    messageEl.className = "message " + (kind || "info");
  }

  function clearMessage() {
    messageEl.textContent = "";
    messageEl.className = "message hidden";
  }

  function formatApiError(data, status) {
    if (!data) {
      return "Request failed (HTTP " + status + ").";
    }
    const base = data.error || "Request failed";
    if (data.details && typeof data.details === "object") {
      const parts = Object.entries(data.details).map(function (entry) {
        return entry[0] + ": " + entry[1];
      });
      if (parts.length > 0) {
        return base + " – " + parts.join("; ");
      }
    }
    return base;
  }

  async function apiRequest(url, options) {
    let response;
    try {
      response = await fetch(url, Object.assign({ credentials: "same-origin" }, options));
    } catch (_networkErr) {
      const err = new Error("Unable to reach the server. Please check your connection.");
      err.status = 0;
      throw err;
    }

    let data = null;
    try {
      data = await response.json();
    } catch (_jsonErr) {
      data = null;
    }

    if (!response.ok) {
      const err = new Error(formatApiError(data, response.status));
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function createStatCard(label, valueText) {
    const box = document.createElement("div");
    box.className = "mini-stat";

    const span = document.createElement("span");
    span.textContent = label;

    const strong = document.createElement("strong");
    strong.textContent = valueText;

    box.appendChild(span);
    box.appendChild(strong);
    return box;
  }

  function renderCustomerStats(bookings) {
    customerStatsEl.replaceChildren();
    const activeCount = bookings.filter(function (b) { return b.status === "booked"; }).length;
    const totalSpent = bookings
      .filter(function (b) { return b.status === "booked"; })
      .reduce(function (sum, b) { return sum + b.amount; }, 0);

    customerStatsEl.appendChild(createStatCard("Active Bookings", String(activeCount)));
    customerStatsEl.appendChild(createStatCard("Total Reservations", String(bookings.length)));
    customerStatsEl.appendChild(createStatCard("Total Spent", formatRupees(totalSpent)));
  }

  function updateAuthUI(user) {
    currentUser = user;
    if (user) {
      userInfoEl.textContent = "Logged in as " + user.name + " (" + user.role + ")";
      landingSectionEl.classList.add("hidden");
      authSectionEl.classList.add("hidden");
      sportsSectionEl.classList.remove("hidden");
      myBookingsSectionEl.classList.remove("hidden");
      guestNavLinksEl.classList.add("hidden");
      memberNavLinksEl.classList.remove("hidden");
      accountBarEl.classList.remove("hidden");
      authFormsEl.classList.add("hidden");
      loginForm.classList.add("hidden");
      registerForm.classList.add("hidden");
      if (user.role === "staff") {
        dashboardHeadingEl.textContent = "Staff Dashboard";
        staffDashboardEl.classList.remove("hidden");
        staffNavLinkEl.classList.remove("hidden");
      } else {
        dashboardHeadingEl.textContent = "Customer Dashboard";
        staffDashboardEl.classList.add("hidden");
        staffNavLinkEl.classList.add("hidden");
        staffBodyEl.replaceChildren();
        staffSummaryEl.replaceChildren();
      }
    } else {
      userInfoEl.textContent = "";
      customerStatsEl.replaceChildren();
      landingSectionEl.classList.remove("hidden");
      authSectionEl.classList.remove("hidden");
      sportsSectionEl.classList.add("hidden");
      myBookingsSectionEl.classList.add("hidden");
      guestNavLinksEl.classList.remove("hidden");
      memberNavLinksEl.classList.add("hidden");
      staffNavLinkEl.classList.add("hidden");
      accountBarEl.classList.add("hidden");
      authFormsEl.classList.remove("hidden");
      loginForm.classList.remove("hidden");
      registerForm.classList.remove("hidden");
      staffDashboardEl.classList.add("hidden");
      myBookingsEl.replaceChildren();
      myBookingsEmptyEl.textContent = "Log in to view and manage your bookings.";
      myBookingsEmptyEl.classList.remove("hidden");
      staffBodyEl.replaceChildren();
      staffSummaryEl.replaceChildren();
    }
  }

  function getSelectedCourt() {
    const activeId = Number(courtSelectEl.value);
    return loadedCourts.find(function (c) { return c.id === activeId; }) || null;
  }

  function updateBookingSummary() {
    const court = getSelectedCourt();
    const playDate = dateInputEl.value;
    const hours = Number(hoursSelectEl.value);
    if (!court || !playDate || selectedHour === null) {
      bookingSummaryEl.textContent =
        "Select a court, date, duration, and an available start hour above.";
      return;
    }
    const endHour = selectedHour + hours;
    const endLabel = endHour === 22 ? "10 PM" : slotLabel(endHour);
    const unit = hours === 1 ? "1 hour" : hours + " hours";
    bookingSummaryEl.textContent =
      court.name + " · " + playDate + " · " + slotLabel(selectedHour) + " – " + endLabel + " (" + unit + ")";
  }

  function renderCourts(courts) {
    loadedCourts = courts;
    const previousCourtId = courtSelectEl.value;
    courtSelectEl.replaceChildren();
    courtsGridEl.replaceChildren();

    courts.forEach(function (court) {
      const option = document.createElement("option");
      option.value = String(court.id);
      option.textContent = court.name + " – " + formatRupees(court.price_per_hour) + "/hour";
      courtSelectEl.appendChild(option);

      const card = document.createElement("button");
      card.type = "button";
      card.className = "court-card";
      card.dataset.courtId = String(court.id);

      const tag = document.createElement("span");
      tag.className = "sport-tag";
      tag.textContent = court.sport;

      const title = document.createElement("strong");
      title.textContent = court.name;

      const price = document.createElement("span");
      price.className = "court-price";
      price.textContent = formatRupees(court.price_per_hour) + " / hour";

      card.appendChild(tag);
      card.appendChild(title);
      card.appendChild(price);

      card.addEventListener("click", function () {
        courtSelectEl.value = String(court.id);
        highlightSelectedCourtCard();
        loadSlots();
      });

      courtsGridEl.appendChild(card);
    });

    if (previousCourtId && courts.some(function (c) { return String(c.id) === previousCourtId; })) {
      courtSelectEl.value = previousCourtId;
    }
    highlightSelectedCourtCard();
    updateBookingSummary();
  }

  function highlightSelectedCourtCard() {
    const activeId = courtSelectEl.value;
    const cards = courtsGridEl.querySelectorAll(".court-card");
    cards.forEach(function (card) {
      card.classList.toggle("active-court", card.dataset.courtId === activeId);
    });
  }

  function syncSportSelectionUI(sport) {
    sportFiltersEl.querySelectorAll(".filter-btn").forEach(function (btn) {
      btn.classList.toggle("active", (btn.dataset.sport || "") === sport);
    });
  }

  async function applySportFilter(sport) {
    currentSport = sport;
    syncSportSelectionUI(sport);
    try {
      await loadCourts(currentSport);
      await loadSlots();
    } catch (err) {
      showMessage(err.message, "error");
    }
  }

  async function loadCourts(sport) {
    const url = sport
      ? "/api/courts?sport=" + encodeURIComponent(sport)
      : "/api/courts";
    const data = await apiRequest(url);
    renderCourts(data.courts || []);
  }

  function renderSlots(slots) {
    slotsEl.replaceChildren();
    selectedHour = null;
    quoteEl.textContent = "";
    updateBookingSummary();

    slots.forEach(function (slot) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.hour = String(slot.hour);
      btn.textContent = slotLabel(slot.hour);
      btn.className = slot.available ? "available" : "booked";
      btn.disabled = !slot.available;

      if (slot.available) {
        btn.addEventListener("click", function () {
          slotsEl.querySelectorAll("button.selected").forEach(function (el) {
            el.classList.remove("selected");
          });
          btn.classList.add("selected");
          selectedHour = slot.hour;
          updateBookingSummary();
          loadQuote();
        });
      }

      slotsEl.appendChild(btn);
    });
  }

  async function loadQuote() {
    updateBookingSummary();
    if (selectedHour === null || !courtSelectEl.value || !dateInputEl.value) {
      quoteEl.textContent = "";
      return;
    }
    quoteEl.textContent = "Calculating price…";
    try {
      const url = buildQuoteUrl(
        courtSelectEl.value,
        dateInputEl.value,
        selectedHour,
        hoursSelectEl.value
      );
      const quoteData = await apiRequest(url);
      quoteEl.textContent = quoteSummary(quoteData);
    } catch (err) {
      quoteEl.textContent = err.message;
    }
  }

  async function loadSlots() {
    const courtId = courtSelectEl.value;
    const playDate = dateInputEl.value;
    if (!courtId || !playDate) {
      slotsEl.replaceChildren();
      return;
    }

    selectedHour = null;
    quoteEl.textContent = "";
    updateBookingSummary();
    const loadingText = document.createElement("p");
    loadingText.className = "empty-state";
    loadingText.textContent = "Loading…";
    slotsEl.replaceChildren(loadingText);

    try {
      const data = await apiRequest(
        "/api/courts/" + encodeURIComponent(courtId) + "/slots?date=" + encodeURIComponent(playDate)
      );
      renderSlots(data.slots || []);
    } catch (err) {
      slotsEl.replaceChildren();
      showMessage(err.message, "error");
    }
  }

  async function loadMyBookings() {
    if (!currentUser) {
      return;
    }
    try {
      const data = await apiRequest("/api/bookings/mine");
      const bookings = data.bookings || [];
      renderCustomerStats(bookings);
      myBookingsEl.replaceChildren();

      if (bookings.length === 0) {
        myBookingsEmptyEl.textContent = "You have no bookings yet.";
        myBookingsEmptyEl.classList.remove("hidden");
        return;
      }

      myBookingsEmptyEl.classList.add("hidden");
      bookings.forEach(function (booking) {
        const li = document.createElement("li");
        li.dataset.id = String(booking.id);

        const textSpan = document.createElement("span");
        textSpan.className = "booking-item-text";
        const hourUnit = booking.hours === 1 ? "1 h" : booking.hours + " h";
        textSpan.textContent =
          "#" + booking.id + " " + booking.court_name + ", " + booking.play_date + ", " +
          slotLabel(booking.start_hour) + " (" + hourUnit + ") – " +
          formatRupees(booking.amount) + " – " + booking.status;

        li.appendChild(textSpan);

        if (booking.status === "booked") {
          const cancelBtn = document.createElement("button");
          cancelBtn.type = "button";
          cancelBtn.className = "cancel-btn";
          cancelBtn.textContent = "Cancel";
          cancelBtn.addEventListener("click", function () {
            handleCancelBooking(booking.id, cancelBtn);
          });
          li.appendChild(cancelBtn);
        }

        myBookingsEl.appendChild(li);
      });
    } catch (err) {
      if (err.status === 401) {
        updateAuthUI(null);
      } else {
        showMessage(err.message, "error");
      }
    }
  }

  async function loadStaffBookings() {
    if (!currentUser || currentUser.role !== "staff") {
      return;
    }
    const targetDate = staffDateInputEl.value;
    if (!targetDate) {
      return;
    }

    try {
      const data = await apiRequest("/api/admin/bookings?date=" + encodeURIComponent(targetDate));
      const bookings = data.bookings || [];
      staffBodyEl.replaceChildren();
      staffSummaryEl.replaceChildren();

      const activeBookings = bookings.filter(function (b) { return b.status === "booked"; });
      const totalRevenue = activeBookings.reduce(function (sum, b) { return sum + b.amount; }, 0);

      [
        "Total rows: " + bookings.length,
        "Active booked: " + activeBookings.length,
        "Day revenue: " + formatRupees(totalRevenue)
      ].forEach(function (label) {
        const chip = document.createElement("span");
        chip.className = "summary-chip";
        chip.textContent = label;
        staffSummaryEl.appendChild(chip);
      });

      if (bookings.length === 0) {
        staffEmptyEl.classList.remove("hidden");
        return;
      }
      staffEmptyEl.classList.add("hidden");

      bookings.forEach(function (booking) {
        const tr = document.createElement("tr");

        const tdCustomer = document.createElement("td");
        tdCustomer.textContent = booking.customer_name;

        const tdCourt = document.createElement("td");
        tdCourt.textContent = booking.court_name;

        const tdTime = document.createElement("td");
        const hourUnit = booking.hours === 1 ? "1 hr" : booking.hours + " hrs";
        tdTime.textContent = slotLabel(booking.start_hour) + " (" + hourUnit + ")";

        const tdAmount = document.createElement("td");
        tdAmount.textContent = formatRupees(booking.amount);

        const tdStatus = document.createElement("td");
        const pill = document.createElement("span");
        pill.className = "status-pill status-" + booking.status;
        pill.textContent = booking.status;
        tdStatus.appendChild(pill);

        const tdAction = document.createElement("td");
        if (booking.status === "booked") {
          const staffCancelBtn = document.createElement("button");
          staffCancelBtn.type = "button";
          staffCancelBtn.className = "cancel-btn";
          staffCancelBtn.textContent = "Cancel";
          staffCancelBtn.addEventListener("click", function () {
            handleCancelBooking(booking.id, staffCancelBtn);
          });
          tdAction.appendChild(staffCancelBtn);
        } else {
          tdAction.textContent = "–";
        }

        tr.appendChild(tdCustomer);
        tr.appendChild(tdCourt);
        tr.appendChild(tdTime);
        tr.appendChild(tdAmount);
        tr.appendChild(tdStatus);
        tr.appendChild(tdAction);
        staffBodyEl.appendChild(tr);
      });
    } catch (err) {
      showMessage(err.message, "error");
    }
  }

  async function refreshUserData() {
    await Promise.all([loadSlots(), loadMyBookings(), loadStaffBookings()]);
    if (currentUser && syncStatusEl) {
      syncStatusEl.textContent = "Real-time synced at " + new Date().toLocaleTimeString("en-IN");
    }
  }

  async function handleCancelBooking(bookingId, buttonEl) {
    clearMessage();
    buttonEl.disabled = true;
    try {
      await apiRequest("/api/bookings/" + encodeURIComponent(bookingId) + "/cancel", {
        method: "POST"
      });
      showMessage("Booking #" + bookingId + " cancelled.", "success");
      await refreshUserData();
    } catch (err) {
      buttonEl.disabled = false;
      showMessage(err.message, "error");
    }
  }

  loginForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    clearMessage();
    const submitBtn = loginForm.querySelector('button[type="submit"]');
    submitBtn.disabled = true;

    const email = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;

    try {
      const data = await apiRequest("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, password: password })
      });
      loginForm.reset();
      updateAuthUI(data.user);
      showMessage("Logged in as " + data.user.name + ".", "success");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshUserData();
    } catch (err) {
      showMessage(err.message, "error");
    } finally {
      submitBtn.disabled = false;
    }
  });

  registerForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    clearMessage();
    const submitBtn = registerForm.querySelector('button[type="submit"]');
    submitBtn.disabled = true;

    const name = document.getElementById("reg-name").value.trim();
    const email = document.getElementById("reg-email").value.trim();
    const password = document.getElementById("reg-password").value;

    try {
      const data = await apiRequest("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name, email: email, password: password })
      });
      registerForm.reset();
      updateAuthUI(data.user);
      showMessage("Account created! Logged in as " + data.user.name + ".", "success");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshUserData();
    } catch (err) {
      showMessage(err.message, "error");
    } finally {
      submitBtn.disabled = false;
    }
  });

  logoutBtn.addEventListener("click", async function () {
    clearMessage();
    logoutBtn.disabled = true;
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
      updateAuthUI(null);
      showMessage("Logged out successfully.", "info");
    } catch (err) {
      showMessage(err.message, "error");
    } finally {
      logoutBtn.disabled = false;
    }
  });

  goLoginBtn.addEventListener("click", function () {
    document.getElementById("account-section").scrollIntoView({ behavior: "smooth" });
    document.getElementById("login-email").focus();
  });

  goRegisterBtn.addEventListener("click", function () {
    document.getElementById("account-section").scrollIntoView({ behavior: "smooth" });
    document.getElementById("reg-name").focus();
  });

  sportFiltersEl.addEventListener("click", function (event) {
    const btn = event.target.closest(".filter-btn");
    if (!btn) {
      return;
    }
    applySportFilter(btn.dataset.sport || "");
  });

  courtSelectEl.addEventListener("change", function () {
    highlightSelectedCourtCard();
    loadSlots();
  });

  dateInputEl.addEventListener("change", function () {
    loadSlots();
  });

  hoursSelectEl.addEventListener("change", function () {
    loadQuote();
  });

  bookBtn.addEventListener("click", async function () {
    clearMessage();
    if (selectedHour === null) {
      showMessage("Please select an available time slot first.", "error");
      return;
    }

    bookBtn.disabled = true;
    try {
      const booking = await apiRequest("/api/bookings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          court_id: Number(courtSelectEl.value),
          date: dateInputEl.value,
          start_hour: Number(selectedHour),
          hours: Number(hoursSelectEl.value)
        })
      });
      showMessage(
        "Booked! Booking #" + booking.id + " – " + formatRupees(booking.amount),
        "success"
      );
      await refreshUserData();
    } catch (err) {
      showMessage(err.message, "error");
    } finally {
      bookBtn.disabled = false;
    }
  });

  staffRefreshBtn.addEventListener("click", loadStaffBookings);
  staffDateInputEl.addEventListener("change", loadStaffBookings);

  async function initPage() {
    const today = todayISO();
    dateInputEl.value = today;
    staffDateInputEl.value = today;

    try {
      await loadCourts("");
      await loadSlots();
    } catch (err) {
      showMessage(err.message, "error");
    }

    try {
      const me = await apiRequest("/api/auth/me");
      updateAuthUI(me.user);
      await Promise.all([loadMyBookings(), loadStaffBookings()]);
    } catch (_notLoggedIn) {
      updateAuthUI(null);
    }
  }

  document.addEventListener("DOMContentLoaded", initPage);
})();
