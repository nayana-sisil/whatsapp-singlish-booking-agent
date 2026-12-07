async function apiJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    if (typeof data.detail === "string") message = data.detail;
    else if (Array.isArray(data.detail)) {
      message = data.detail.map((d) => `${d.loc.slice(1).join(" > ")}: ${d.msg}`).join("\n");
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return data;
}

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Escapes first, so only the WhatsApp markers below can produce HTML.
function formatWhatsApp(text) {
  return escapeHtml(text)
    .replace(/\*([^*\n]+)\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])_([^_\n]+)_(?=$|[\s.,!?)])/gm, "$1<em>$2</em>")
    .replace(/~([^~\n]+)~/g, "<s>$1</s>")
    .replace(/\n/g, "<br>");
}

function clockTime(date = new Date()) {
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function newSessionId() {
  return crypto.randomUUID ? crypto.randomUUID() : `s${Date.now()}${Math.random().toString(36).slice(2)}`;
}

const TOOL_ICONS = {
  get_current_datetime: "🕒",
  search_business_faq: "📖",
  check_calendar_availability: "📅",
  book_appointment: "✅",
  cancel_or_reschedule_appointment: "🔁",
};

document.addEventListener("alpine:init", () => {
  Alpine.store("lead", { open: false });

  Alpine.data("simulator", () => ({
    businessName: "",
    sessionId: "",
    messages: [],
    input: "",
    sending: false,
    quickPrompts: [
      "heta udeta appointment ekak daganna puluwanda?",
      "dental cleaning ganan kohomada?",
      "clinic eka kiyatada open karanne?",
      "Can I book a whitening session this Saturday?",
      "parking thiyenawada?",
    ],

    init() {
      this.businessName = this.$el.dataset.business;
      this.sessionId = localStorage.getItem("sim.session") || newSessionId();
      localStorage.setItem("sim.session", this.sessionId);
      const saved = JSON.parse(localStorage.getItem("sim.messages") || "[]");
      this.messages = saved.length ? saved : [this.greeting()];
      this.scrollDown();
    },

    greeting() {
      return {
        from: "bot",
        text: `Ayubowan! 👋 Mama *${this.businessName}* eke AI receptionist.\nAppointment ekak book karanna, ganan danaganna, nathnam open welawal ahanna. English walin hari Singlish walin hari message karanna.`,
        time: clockTime(),
        tools: [],
      };
    },

    persist() {
      localStorage.setItem("sim.messages", JSON.stringify(this.messages.slice(-60)));
    },

    scrollDown() {
      this.$nextTick(() => {
        const el = this.$refs.chat;
        if (el) el.scrollTop = el.scrollHeight;
      });
    },

    format: formatWhatsApp,
    toolIcon: (name) => TOOL_ICONS[name] || "⚙️",

    async send(text) {
      const message = (text ?? this.input).trim();
      if (!message || this.sending) return;
      this.input = "";
      this.messages.push({ from: "user", text: message, time: clockTime(), tools: [], read: false });
      this.sending = true;
      this.scrollDown();
      try {
        const data = await apiJson("/api/chat", {
          method: "POST",
          body: JSON.stringify({ session_id: this.sessionId, message }),
        });
        this.messages[this.messages.length - 1].read = true;
        this.messages.push({ from: "bot", text: data.reply, time: clockTime(), tools: data.tools });
      } catch (error) {
        this.messages.push({ from: "system", text: error.message, time: clockTime(), tools: [] });
      } finally {
        this.sending = false;
        this.persist();
        this.scrollDown();
        this.$nextTick(() => this.$refs.input && this.$refs.input.focus());
      }
    },

    reset() {
      this.sessionId = newSessionId();
      localStorage.setItem("sim.session", this.sessionId);
      this.messages = [this.greeting()];
      this.persist();
    },
  }));

  Alpine.data("leadForm", () => ({
    form: { business_name: "", phone: "", industry: "Dental / Medical Clinic" },
    industries: ["Dental / Medical Clinic", "Salon / Spa", "Service Centre", "Other"],
    submitting: false,
    done: false,
    error: "",

    async submit() {
      this.submitting = true;
      this.error = "";
      try {
        await apiJson("/api/leads", { method: "POST", body: JSON.stringify(this.form) });
        this.done = true;
      } catch (error) {
        this.error = error.status === 422 ? "Please check the business name and phone number." : error.message;
      } finally {
        this.submitting = false;
      }
    },

    close() {
      this.$store.lead.open = false;
      if (this.done) {
        this.done = false;
        this.form = { business_name: "", phone: "", industry: "Dental / Medical Clinic" };
      }
    },
  }));

  Alpine.data("admin", () => ({
    password: sessionStorage.getItem("admin.password") || "",
    authed: false,
    loginError: "",
    tab: "bookings",
    kbTab: "business",
    kb: null,
    jsonText: "",
    jsonError: "",
    newClosedDate: "",
    saving: false,
    toast: "",
    toastError: false,
    bookings: [],
    bookingsSource: "",
    bookingsError: "",
    bookingsLoading: false,
    leads: [],
    leadsError: "",
    days: ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],

    async init() {
      if (this.password) await this.login();
    },

    headers() {
      return { "X-Admin-Password": this.password };
    },

    async login() {
      this.loginError = "";
      try {
        await this.loadKnowledge();
        this.authed = true;
        sessionStorage.setItem("admin.password", this.password);
        this.loadBookings();
        this.loadLeads();
      } catch (error) {
        this.loginError = error.message;
        sessionStorage.removeItem("admin.password");
      }
    },

    logout() {
      sessionStorage.removeItem("admin.password");
      this.password = "";
      this.authed = false;
      this.kb = null;
    },

    async loadKnowledge() {
      const kb = await apiJson("/api/knowledge", { headers: this.headers() });
      kb.opening_hours = kb.opening_hours || {};
      kb.faqs = kb.faqs || [];
      kb.booking.closed_dates = kb.booking.closed_dates || [];
      this.kb = kb;
    },

    async loadBookings() {
      this.bookingsLoading = true;
      this.bookingsError = "";
      try {
        const data = await apiJson("/api/bookings", { headers: this.headers() });
        this.bookings = data.bookings;
        this.bookingsSource = data.source;
      } catch (error) {
        this.bookingsError = error.message;
      } finally {
        this.bookingsLoading = false;
      }
    },

    async loadLeads() {
      this.leadsError = "";
      try {
        this.leads = await apiJson("/api/leads", { headers: this.headers() });
      } catch (error) {
        this.leadsError = error.message;
      }
    },

    isClosed(day) {
      return this.kb.booking.working_hours[day] === null;
    },

    setClosed(day, closed) {
      this.kb.booking.working_hours[day] = closed ? null : { open: "09:00", close: "17:00" };
    },

    addClosedDate() {
      if (this.newClosedDate && !this.kb.booking.closed_dates.includes(this.newClosedDate)) {
        this.kb.booking.closed_dates.push(this.newClosedDate);
        this.kb.booking.closed_dates.sort();
      }
      this.newClosedDate = "";
    },

    addService() {
      this.kb.services.push({ name: "", price_lkr: "", duration_minutes: 30, notes: "" });
    },

    addFaq() {
      this.kb.faqs.push({ question: "", answer: "" });
    },

    openJson() {
      this.kbTab = "json";
      this.jsonText = JSON.stringify(this.kb, null, 2);
      this.jsonError = "";
    },

    applyJson() {
      try {
        this.kb = JSON.parse(this.jsonText);
        this.jsonError = "";
        return true;
      } catch (error) {
        this.jsonError = error.message;
        return false;
      }
    },

    async save() {
      if (this.kbTab === "json" && !this.applyJson()) return;
      this.saving = true;
      try {
        const saved = await apiJson("/api/knowledge", {
          method: "POST",
          headers: this.headers(),
          body: JSON.stringify(this.kb),
        });
        saved.opening_hours = saved.opening_hours || {};
        this.kb = saved;
        if (this.kbTab === "json") this.jsonText = JSON.stringify(saved, null, 2);
        this.notify("Saved. The assistant uses the new details from the next message.");
      } catch (error) {
        this.notify(error.message, true);
      } finally {
        this.saving = false;
      }
    },

    notify(message, isError = false) {
      this.toast = message;
      this.toastError = isError;
      setTimeout(() => (this.toast = ""), isError ? 8000 : 3500);
    },

    formatDateTime(iso) {
      return new Date(iso).toLocaleString("en-LK", {
        weekday: "short",
        day: "numeric",
        month: "short",
        hour: "numeric",
        minute: "2-digit",
        timeZone: "Asia/Colombo",
      });
    },

    waLink(phone) {
      // Web-demo bookings carry a session label instead of a number.
      if (!/^\+?[\d\s()-]{9,}$/.test(phone || "")) return null;
      return `https://wa.me/${phone.replace(/\D/g, "").replace(/^0/, "94")}`;
    },
  }));
});
