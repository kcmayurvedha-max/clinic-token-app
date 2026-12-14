(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  let selectedDate = "";
  let todayDate = "";
  let tomorrowDate = "";
  let currentTokens = [];
  let pollTimer = null;

  function showLogin() {
    $("loginCard").classList.remove("hidden");
    $("dashboard").classList.add("hidden");
    $("logoutBtn").classList.add("hidden");
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function showDashboard() {
    $("loginCard").classList.add("hidden");
    $("dashboard").classList.remove("hidden");
    $("logoutBtn").classList.remove("hidden");
  }

  async function initDates() {
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      if (res.ok) {
        const s = await res.json();
        todayDate = s.today;
        tomorrowDate = s.tomorrow;
        if (!selectedDate) selectedDate = todayDate;
        $("datePicker").value = selectedDate;
      }
    } catch {
      // ignore
    }
  }

  async function checkAuth() {
    const res = await fetch("/api/admin/me", { cache: "no-store" });
    if (res.ok) {
      showDashboard();
      await initDates();
      await Promise.all([loadTokens(), loadSettings()]);
      if (!pollTimer) pollTimer = setInterval(loadTokens, 10000);
    } else {
      showLogin();
    }
  }

  async function loadTokens() {
    if (!selectedDate) return;
    const res = await fetch(`/api/admin/tokens?date=${encodeURIComponent(selectedDate)}`, { cache: "no-store" });
    if (res.status === 401) {
      showLogin();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    currentTokens = data.tokens || [];

    $("statIssued").textContent = `${data.issued} / ${data.limit}`;
    $("statRemaining").textContent = data.remaining === 0 ? "Completed (Full)" : `${data.remaining} left`;
    $("adminIssuedBox").classList.toggle("full", data.remaining === 0);
    $("statWaiting").textContent = String(data.counts.waiting || 0);
    $("statCompleted").textContent = String(data.counts.completed || 0);

    const servingTok = currentTokens.find((t) => t.status === "serving");
    $("statServing").textContent = servingTok ? `#${servingTok.token_number}` : "--";

    $("btnToday").className = selectedDate === todayDate ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";
    $("btnTomorrow").className = selectedDate === tomorrowDate ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";

    renderTokens();
  }

  function renderTokens() {
    const q = $("searchInput").value.trim().toLowerCase();
    const filter = $("statusFilter").value;
    const list = $("tokenList");
    list.innerHTML = "";

    const filtered = currentTokens.filter((t) => {
      if (filter !== "all" && t.status !== filter) return false;
      if (!q) return true;
      const hay = `${t.token_number} ${t.patient_name} ${t.phone} ${t.verify_code} ${t.notes || ""}`.toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      const empty = document.createElement("div");
      empty.className = "stat-sub";
      empty.style.padding = "20px";
      empty.style.textAlign = "center";
      empty.textContent = "No tokens match for this date/filter.";
      list.appendChild(empty);
      return;
    }

    filtered.forEach((tok) => {
      const row = document.createElement("div");
      row.className = `token-row is-${tok.status}`;

      const left = document.createElement("div");
      left.className = "token-row-left";

      const pill = document.createElement("div");
      pill.className = "token-pill";
      pill.textContent = `#${tok.token_number}`;

      const info = document.createElement("div");
      info.className = "token-info";

      const title = document.createElement("strong");
      title.textContent = `${tok.patient_name} `;
      const badge = document.createElement("span");
      badge.className = `ticket-badge badge-${tok.status}`;
      badge.textContent = tok.status.replace("_", " ");
      title.appendChild(badge);

      const sub = document.createElement("small");
      const cleanPhone = String(tok.phone).split("#")[0];
      const phoneLink = document.createElement("a");
      phoneLink.href = `tel:${cleanPhone}`;
      phoneLink.textContent = cleanPhone;
      phoneLink.style.color = "var(--primary)";
      phoneLink.style.fontWeight = "700";

      const timeStr = tok.created_at ? tok.created_at.slice(11, 16) : "";
      sub.appendChild(phoneLink);
      sub.appendChild(document.createTextNode(` • Code: ${tok.verify_code} • ${tok.source === "walkin" ? "Walk-in" : "Web"} • ${timeStr}`));
      if (tok.notes) {
        sub.appendChild(document.createTextNode(` • Note: ${tok.notes}`));
      }

      info.appendChild(title);
      info.appendChild(sub);
      left.appendChild(pill);
      left.appendChild(info);

      const actions = document.createElement("div");
      actions.className = "token-row-actions";

      if (tok.status !== "serving" && tok.status !== "completed") {
        const serveBtn = document.createElement("button");
        serveBtn.type = "button";
        serveBtn.className = "btn btn-info btn-sm";
        serveBtn.textContent = "Call / Serve";
        serveBtn.addEventListener("click", () => setTokenStatus(tok.id, "serving"));
        actions.appendChild(serveBtn);
      }

      if (tok.status !== "completed") {
        const doneBtn = document.createElement("button");
        doneBtn.type = "button";
        doneBtn.className = "btn btn-success btn-sm";
        doneBtn.textContent = "✓ Mark Done";
        doneBtn.addEventListener("click", () => setTokenStatus(tok.id, "completed"));
        actions.appendChild(doneBtn);
      }

      if (tok.status === "waiting") {
        const nsBtn = document.createElement("button");
        nsBtn.type = "button";
        nsBtn.className = "btn btn-danger btn-sm";
        nsBtn.textContent = "No-Show";
        nsBtn.addEventListener("click", () => setTokenStatus(tok.id, "no_show"));
        actions.appendChild(nsBtn);
      }

      if (tok.status === "completed" || tok.status === "no_show") {
        const undoBtn = document.createElement("button");
        undoBtn.type = "button";
        undoBtn.className = "btn btn-secondary btn-sm";
        undoBtn.textContent = "Reopen";
        undoBtn.addEventListener("click", () => setTokenStatus(tok.id, "waiting"));
        actions.appendChild(undoBtn);
      }

      row.appendChild(left);
      row.appendChild(actions);
      list.appendChild(row);
    });
  }

  async function setTokenStatus(id, status) {
    const res = await fetch(`/api/admin/tokens/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (res.status === 401) {
      showLogin();
      return;
    }
    if (res.ok) {
      await loadTokens();
    }
  }

  async function loadSettings() {
    const res = await fetch("/api/admin/settings", { cache: "no-store" });
    if (!res.ok) return;
    const s = await res.json();
    $("setClinicName").value = s.clinic_name || "";
    $("setClinicNameMl").value = s.clinic_name_ml || "";
    $("setClinicHours").value = s.clinic_hours || "";
    $("setClinicPhone").value = s.clinic_phone || "";
    $("setDailyLimit").value = s.daily_limit || "25";
    $("setAllowTomorrow").value = s.allow_tomorrow || "1";
    $("setBookingPaused").value = s.booking_paused || "0";
    $("setPauseReason").value = s.pause_reason || "";
  }

  $("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("loginError").classList.add("hidden");
    const res = await fetch("/api/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: $("loginUser").value,
        password: $("loginPass").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      $("loginError").textContent = data.error || "Login failed.";
      $("loginError").classList.remove("hidden");
      return;
    }
    $("loginPass").value = "";
    await checkAuth();
  });

  $("logoutBtn").addEventListener("click", async () => {
    await fetch("/api/admin/logout", { method: "POST" });
    showLogin();
  });

  $("btnToday").addEventListener("click", () => {
    selectedDate = todayDate;
    $("datePicker").value = selectedDate;
    loadTokens();
  });

  $("btnTomorrow").addEventListener("click", () => {
    selectedDate = tomorrowDate;
    $("datePicker").value = selectedDate;
    loadTokens();
  });

  $("datePicker").addEventListener("change", () => {
    if ($("datePicker").value) {
      selectedDate = $("datePicker").value;
      loadTokens();
    }
  });

  $("refreshBtn").addEventListener("click", loadTokens);
  $("searchInput").addEventListener("input", renderTokens);
  $("statusFilter").addEventListener("change", renderTokens);

  $("exportCsvBtn").addEventListener("click", () => {
    if (selectedDate) {
      window.location.href = `/api/admin/export?date=${encodeURIComponent(selectedDate)}`;
    }
  });

  $("toggleWalkinBtn").addEventListener("click", () => {
    $("walkinPanel").classList.toggle("hidden");
  });

  $("toggleSettingsBtn").addEventListener("click", () => {
    $("settingsPanel").classList.toggle("hidden");
  });

  $("walkinForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $("walkinMsg");
    msg.textContent = "Issuing...";
    const res = await fetch("/api/admin/tokens", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        booking_date: selectedDate || todayDate,
        patient_name: $("walkinName").value,
        phone: $("walkinPhone").value,
        notes: $("walkinNotes").value,
        allow_duplicate_phone: true,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      msg.textContent = data.error || "Failed to issue walk-in token.";
      return;
    }
    msg.textContent = `Issued Token #${data.token.token_number} (Verify Code: ${data.token.verify_code})`;
    $("walkinForm").reset();
    await loadTokens();
  });

  $("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $("settingsMsg");
    msg.textContent = "Saving...";
    const res = await fetch("/api/admin/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        clinic_name: $("setClinicName").value,
        clinic_name_ml: $("setClinicNameMl").value,
        clinic_hours: $("setClinicHours").value,
        clinic_phone: $("setClinicPhone").value,
        daily_limit: $("setDailyLimit").value,
        allow_tomorrow: $("setAllowTomorrow").value,
        booking_paused: $("setBookingPaused").value,
        pause_reason: $("setPauseReason").value,
      }),
    });
    if (res.ok) {
      msg.textContent = "Settings saved!";
      await loadTokens();
    } else {
      const data = await res.json();
      msg.textContent = data.error || "Failed to save settings.";
    }
  });

  $("passwordForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = $("pwMsg");
    msg.textContent = "Updating...";
    const res = await fetch("/api/admin/password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current_password: $("currPw").value,
        new_password: $("newPw").value,
      }),
    });
    const data = await res.json();
    if (res.ok) {
      msg.textContent = "Password updated successfully!";
      $("passwordForm").reset();
    } else {
      msg.textContent = data.error || "Password update failed.";
    }
  });

  checkAuth();
})();
