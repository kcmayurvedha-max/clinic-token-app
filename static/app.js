(() => {
  "use strict";

  const I18N = {
    en: {
      liveStatusTitle: "Today & Tomorrow Availability",
      todayLabel: "Today",
      tomorrowLabel: "Tomorrow",
      nowServingLabel: "Now Serving (Today)",
      yourTokensTitle: "Your Token Pass",
      bookTokenTitle: "Take a Token",
      nameLabel: "Patient Full Name",
      phoneLabel: "Mobile Number",
      notesLabel: "Reason / Note (Optional)",
      bookBtn: "Get Token Now",
      bookingBtnBusy: "Booking...",
      checkTokenTitle: "Already Booked? Check Your Token",
      findBtn: "Find",
      installTip: "Tip: On iPhone Safari tap Share → \"Add to Home Screen\", or on Android Chrome tap Menu → \"Install App\" for one-tap access.",
      staffLoginLink: "Clinic Staff / Admin Login →",
      bookTomorrowInstead: "Book for Tomorrow Instead",
      tokensCompletedBadge: "Tokens Completed (25/25)",
      tokensLeft: (n) => `${n} tokens left`,
      tokensCompletedSub: "Tokens Completed — Limit Reached",
      tomorrowOffSub: "Advance booking closed",
      fullMessageToday: "All 25 tokens for Today are completed. No more tokens can be issued today.",
      fullMessageTomorrow: "All 25 tokens for Tomorrow are also completed.",
      statusWaiting: "Waiting in Queue",
      statusServing: "Now Serving — Please Come Inside",
      statusCompleted: "Completed / Visited",
      statusNoShow: "Marked No-Show",
      patientLabel: "Patient",
      dateLabel: "Date",
      phoneShort: "Mobile",
      verifyCodeLabel: "Verify Code",
      printPass: "Print / Save Pass",
      hidePass: "Clear from Device",
      noTokenFound: "No active token found for this mobile number for today or tomorrow.",
      namePlaceholder: "e.g. Rajesh Kumar",
      phonePlaceholder: "10-digit mobile number",
      notesPlaceholder: "e.g. Fever, Checkup",
      lookupPlaceholder: "Enter mobile number",
    },
    ml: {
      liveStatusTitle: "ഇന്നും നാളെയും ടോക്കൺ വിവരങ്ങൾ",
      todayLabel: "ഇന്ന്",
      tomorrowLabel: "നാളെ",
      nowServingLabel: "ഇപ്പോൾ വിളിക്കുന്ന ടോക്കൺ",
      yourTokensTitle: "നിങ്ങളുടെ ടോക്കൺ പാസ്",
      bookTokenTitle: "പുതിയ ടോക്കൺ എടുക്കുക",
      nameLabel: "രോഗിയുടെ പൂർണ്ണ പേര്",
      phoneLabel: "മൊബൈൽ നമ്പർ",
      notesLabel: "അസുഖം / കുറിപ്പ് (നിർബന്ധമില്ല)",
      bookBtn: "ടോക്കൺ എടുക്കുക",
      bookingBtnBusy: "ടോക്കൺ എടുക്കുന്നു...",
      checkTokenTitle: "നേരത്തെ ബുക്ക് ചെയ്തോ? ടോക്കൺ പരിശോധിക്കുക",
      findBtn: "തിരയുക",
      installTip: "സൂചന: iPhone Safari-ൽ Share → \"Add to Home Screen\" അല്ലെങ്കിൽ Android Chrome-ൽ Menu → \"Install App\" അമർത്തി ഫോണിൽ ആപ്പ് പോലെ സേവ് ചെയ്യാം.",
      staffLoginLink: "ക്ലിനിക്ക് സ്റ്റാഫ് / അഡ്മിൻ ലോഗിൻ →",
      bookTomorrowInstead: "നാളത്തേക്ക് ടോക്കൺ എടുക്കുക",
      tokensCompletedBadge: "ടോക്കൺ കഴിഞ്ഞു (25/25)",
      tokensLeft: (n) => `${n} ടോക്കൺ ബാക്കിയുണ്ട്`,
      tokensCompletedSub: "ഇന്നത്തെ ടോക്കൺ കഴിഞ്ഞു",
      tomorrowOffSub: "നാളത്തെ ബുക്കിംഗ് തൽക്കാലം ഇല്ല",
      fullMessageToday: "ഇന്നത്തെ 25 ടോക്കണുകളും കഴിഞ്ഞു. ഇന്ന് ഇനി ടോക്കൺ ലഭ്യമല്ല.",
      fullMessageTomorrow: "നാളത്തെ 25 ടോക്കണുകളും പൂർത്തിയായി.",
      statusWaiting: "ഊഴത്തിനായി കാത്തിരിക്കുന്നു",
      statusServing: "നിങ്ങളുടെ ഊഴമായി — അകത്തേക്ക് വരാം",
      statusCompleted: "പരിശോധന പൂർത്തിയായി",
      statusNoShow: "ഹാജരായില്ല (No-Show)",
      patientLabel: "പേര്",
      dateLabel: "തീയതി",
      phoneShort: "ഫോൺ",
      verifyCodeLabel: "വേരിഫൈ കോഡ്",
      printPass: "പ്രിന്റ് / സേവ്",
      hidePass: "നീക്കം ചെയ്യുക",
      noTokenFound: "ഈ നമ്പറിൽ ഇന്നും നാളെയും ടോക്കൺ ഒന്നും കണ്ടെത്തിയില്ല.",
      namePlaceholder: "ഉദാ: രാജേഷ് കുമാർ",
      phonePlaceholder: "10 അക്ക മൊബൈൽ നമ്പർ",
      notesPlaceholder: "ഉദാ: പനി, ചെക്കപ്പ്",
      lookupPlaceholder: "മൊബൈൽ നമ്പർ നൽകുക",
    },
  };

  let lang = localStorage.getItem("clinic_lang") || "en";
  let selectedDateType = "today";
  let statusData = null;

  const $ = (id) => document.getElementById(id);

  function t(key, ...args) {
    const entry = (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
    return typeof entry === "function" ? entry(...args) : entry;
  }

  function formatDisplayDate(iso) {
    if (!iso) return "--";
    const [y, m, d] = iso.split("-").map(Number);
    const dt = new Date(y, m - 1, d);
    return dt.toLocaleDateString(lang === "ml" ? "ml-IN" : "en-IN", {
      day: "numeric",
      month: "short",
      weekday: "short",
    });
  }

  function applyLanguage() {
    $("langToggleBtn").textContent = lang === "en" ? "മലയാളം" : "English";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      el.textContent = t(k);
    });
    $("patientName").placeholder = t("namePlaceholder");
    $("patientPhone").placeholder = t("phonePlaceholder");
    $("patientNotes").placeholder = t("notesPlaceholder");
    $("lookupPhone").placeholder = t("lookupPlaceholder");
    if (statusData) renderStatus();
    renderStoredTokens();
  }

  function getSavedTokens() {
    try {
      const raw = localStorage.getItem("clinic_my_tokens");
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function saveTokenLocally(token) {
    const list = getSavedTokens().filter((item) => item.id !== token.id);
    list.unshift(token);
    // Keep only recent 6 tokens
    localStorage.setItem("clinic_my_tokens", JSON.stringify(list.slice(0, 6)));
  }

  function removeLocalToken(id) {
    const list = getSavedTokens().filter((item) => item.id !== id);
    localStorage.setItem("clinic_my_tokens", JSON.stringify(list));
    renderStoredTokens();
  }

  function statusLabel(st) {
    if (st === "serving") return t("statusServing");
    if (st === "completed") return t("statusCompleted");
    if (st === "no_show") return t("statusNoShow");
    return t("statusWaiting");
  }

  function renderStoredTokens() {
    const validDates = statusData ? [statusData.today, statusData.tomorrow] : null;
    let tokens = getSavedTokens();
    if (validDates) {
      tokens = tokens.filter((tok) => validDates.includes(tok.booking_date));
    }

    const section = $("myTokensSection");
    const container = $("myTokensList");
    container.innerHTML = "";

    if (!tokens.length) {
      section.classList.add("hidden");
      return;
    }

    section.classList.remove("hidden");

    tokens.forEach((tok) => {
      const card = document.createElement("div");
      card.className = "ticket";
      card.style.marginBottom = "12px";

      const badge = document.createElement("span");
      badge.className = `ticket-badge badge-${tok.status || "waiting"}`;
      badge.textContent = statusLabel(tok.status);

      const num = document.createElement("div");
      num.className = "ticket-num";
      num.textContent = `#${String(tok.token_number).padStart(2, "0")}`;

      const dateText = document.createElement("div");
      dateText.style.fontWeight = "700";
      dateText.style.color = "var(--muted)";
      dateText.textContent = formatDisplayDate(tok.booking_date);

      const meta = document.createElement("div");
      meta.className = "ticket-meta";

      const fields = [
        [t("patientLabel"), tok.patient_name],
        [t("verifyCodeLabel"), tok.verify_code, true],
        [t("phoneShort"), String(tok.phone).split("#")[0]],
        [t("dateLabel"), tok.booking_date],
      ];
      fields.forEach(([lbl, val, isCode]) => {
        const box = document.createElement("div");
        const sp = document.createElement("span");
        sp.textContent = lbl;
        const v = document.createElement("strong");
        if (isCode) v.className = "ticket-code";
        v.textContent = val;
        box.appendChild(sp);
        box.appendChild(v);
        meta.appendChild(box);
      });

      const actions = document.createElement("div");
      actions.className = "ticket-actions no-print";

      const printBtn = document.createElement("button");
      printBtn.type = "button";
      printBtn.className = "btn btn-outline btn-sm";
      printBtn.style.flex = "1";
      printBtn.textContent = t("printPass");
      printBtn.addEventListener("click", () => window.print());

      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "btn btn-secondary btn-sm";
      clearBtn.textContent = t("hidePass");
      clearBtn.addEventListener("click", () => removeLocalToken(tok.id));

      actions.appendChild(printBtn);
      actions.appendChild(clearBtn);

      card.appendChild(badge);
      card.appendChild(num);
      card.appendChild(dateText);
      card.appendChild(meta);
      card.appendChild(actions);
      container.appendChild(card);
    });
  }

  function renderStatus() {
    if (!statusData) return;
    $("clinicName").textContent = lang === "ml" && statusData.clinic_name_ml ? statusData.clinic_name_ml : statusData.clinic_name;
    $("clinicHours").textContent = statusData.clinic_hours || "";

    if (statusData.clinic_phone) {
      const wrap = $("clinicPhoneWrap");
      wrap.classList.remove("hidden");
      wrap.innerHTML = "";
      const a = document.createElement("a");
      a.href = `tel:${statusData.clinic_phone}`;
      a.style.color = "#ffffff";
      a.textContent = `☎ ${statusData.clinic_phone}`;
      wrap.appendChild(a);
    } else {
      $("clinicPhoneWrap").classList.add("hidden");
    }

    const todayInfo = statusData.dates.today;
    const tomorrowInfo = statusData.dates.tomorrow;

    // Today stat box
    $("todayStatMain").textContent = `${todayInfo.issued} / ${todayInfo.limit}`;
    $("todayProgress").style.width = `${Math.min(100, (todayInfo.issued / todayInfo.limit) * 100)}%`;
    if (todayInfo.is_full) {
      $("todayStatBox").classList.add("full");
      $("todayStatSub").textContent = t("tokensCompletedSub");
    } else {
      $("todayStatBox").classList.remove("full");
      $("todayStatSub").textContent = t("tokensLeft", todayInfo.remaining);
    }

    // Tomorrow stat box
    if (statusData.allow_tomorrow && tomorrowInfo) {
      $("tabTomorrow").classList.remove("hidden");
      $("tomorrowStatMain").textContent = `${tomorrowInfo.issued} / ${tomorrowInfo.limit}`;
      $("tomorrowProgress").style.width = `${Math.min(100, (tomorrowInfo.issued / tomorrowInfo.limit) * 100)}%`;
      if (tomorrowInfo.is_full) {
        $("tomorrowStatBox").classList.add("full");
        $("tomorrowStatSub").textContent = t("tokensCompletedSub");
      } else {
        $("tomorrowStatBox").classList.remove("full");
        $("tomorrowStatSub").textContent = t("tokensLeft", tomorrowInfo.remaining);
      }
    } else {
      $("tomorrowStatBox").classList.remove("full");
      $("tomorrowStatMain").textContent = "--";
      $("tomorrowProgress").style.width = "0%";
      $("tomorrowStatSub").textContent = t("tomorrowOffSub");
      $("tabTomorrow").classList.add("hidden");
      selectedDateType = "today";
    }

    // Now serving
    if (todayInfo.now_serving) {
      $("nowServingBanner").classList.remove("hidden");
      $("nowServingNum").textContent = `#${todayInfo.now_serving}`;
    } else {
      $("nowServingBanner").classList.add("hidden");
    }

    // Date tab labels
    $("tabTodayDate").textContent = formatDisplayDate(statusData.today);
    $("tabTomorrowDate").textContent = formatDisplayDate(statusData.tomorrow);

    $("tabToday").classList.toggle("active", selectedDateType === "today");
    $("tabTomorrow").classList.toggle("active", selectedDateType === "tomorrow");

    // Paused banner
    if (statusData.booking_paused) {
      $("pausedAlert").classList.remove("hidden");
      $("pausedAlert").textContent = statusData.pause_reason || "Token booking is currently paused by the clinic.";
    } else {
      $("pausedAlert").classList.add("hidden");
    }

    // Selected date full state
    const activeInfo = selectedDateType === "tomorrow" ? tomorrowInfo : todayInfo;
    const isFull = !activeInfo || activeInfo.is_full;
    const isBlocked = statusData.booking_paused || isFull;

    if (isFull && !statusData.booking_paused) {
      $("dateFullBanner").classList.remove("hidden");
      $("dateFullText").textContent = selectedDateType === "today" ? t("fullMessageToday") : t("fullMessageTomorrow");
      const canSwitchTomorrow = selectedDateType === "today" && statusData.allow_tomorrow && tomorrowInfo && !tomorrowInfo.is_full;
      $("switchTomorrowBtn").classList.toggle("hidden", !canSwitchTomorrow);
    } else {
      $("dateFullBanner").classList.add("hidden");
      $("switchTomorrowBtn").classList.add("hidden");
    }

    $("bookingForm").classList.toggle("hidden", isBlocked);
  }

  async function refreshStatus() {
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      if (!res.ok) return;
      statusData = await res.json();
      renderStatus();
      await syncStoredTokensLive();
    } catch {
      // Ignore transient offline error
    }
  }

  async function syncStoredTokensLive() {
    const saved = getSavedTokens();
    if (!saved.length) return;
    const uniquePhones = [...new Set(saved.map((item) => String(item.phone).split("#")[0]))];
    let updated = [...saved];
    for (const ph of uniquePhones) {
      try {
        const res = await fetch(`/api/tokens/lookup?phone=${encodeURIComponent(ph)}`, { cache: "no-store" });
        if (!res.ok) continue;
        const data = await res.json();
        (data.tokens || []).forEach((fresh) => {
          updated = updated.filter((old) => old.id !== fresh.id);
          updated.unshift(fresh);
        });
      } catch {
        // ignore
      }
    }
    localStorage.setItem("clinic_my_tokens", JSON.stringify(updated.slice(0, 6)));
    renderStoredTokens();
  }

  $("langToggleBtn").addEventListener("click", () => {
    lang = lang === "en" ? "ml" : "en";
    localStorage.setItem("clinic_lang", lang);
    applyLanguage();
  });

  $("tabToday").addEventListener("click", () => {
    selectedDateType = "today";
    $("bookingError").classList.add("hidden");
    renderStatus();
  });

  $("tabTomorrow").addEventListener("click", () => {
    selectedDateType = "tomorrow";
    $("bookingError").classList.add("hidden");
    renderStatus();
  });

  $("switchTomorrowBtn").addEventListener("click", () => {
    selectedDateType = "tomorrow";
    $("bookingError").classList.add("hidden");
    renderStatus();
  });

  $("bookingForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!statusData) return;

    const errBox = $("bookingError");
    errBox.classList.add("hidden");
    const submitBtn = $("submitBtn");
    submitBtn.disabled = true;
    submitBtn.textContent = t("bookingBtnBusy");

    const bookingDate = selectedDateType === "tomorrow" ? statusData.tomorrow : statusData.today;
    try {
      const res = await fetch("/api/tokens", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          booking_date: bookingDate,
          patient_name: $("patientName").value,
          phone: $("patientPhone").value,
          notes: $("patientNotes").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        if (data.code === "ALREADY_BOOKED" && data.token) {
          saveTokenLocally(data.token);
          renderStoredTokens();
          $("myTokensSection").scrollIntoView({ behavior: "smooth" });
        }
        errBox.textContent = data.error || "Unable to book token.";
        errBox.classList.remove("hidden");
        await refreshStatus();
        return;
      }

      saveTokenLocally(data.token);
      if (data.status) statusData = data.status;
      $("bookingForm").reset();
      renderStatus();
      renderStoredTokens();
      $("myTokensSection").scrollIntoView({ behavior: "smooth" });
    } catch {
      errBox.textContent = "Network error. Please check your connection and try again.";
      errBox.classList.remove("hidden");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = t("bookBtn");
    }
  });

  $("lookupForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const phone = $("lookupPhone").value.trim();
    const msg = $("lookupMsg");
    msg.textContent = "";
    try {
      const res = await fetch(`/api/tokens/lookup?phone=${encodeURIComponent(phone)}`, { cache: "no-store" });
      const data = await res.json();
      const found = data.tokens || [];
      if (!found.length) {
        msg.textContent = t("noTokenFound");
        return;
      }
      found.forEach((tok) => saveTokenLocally(tok));
      renderStoredTokens();
      $("myTokensSection").scrollIntoView({ behavior: "smooth" });
    } catch {
      msg.textContent = "Network error.";
    }
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  applyLanguage();
  refreshStatus();
  setInterval(refreshStatus, 10000);
})();
