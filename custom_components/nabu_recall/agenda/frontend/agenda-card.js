/* Compact day-grouped Lovelace Agenda, adapted from the visual design at d79ca55. */
(() => {
  const TAG = "nabu-recall-agenda";
  const EDITOR = TAG + "-editor";
  const DEFAULT_HEIGHT = 360;
  const MAX_HEIGHT = 1200;
  const validHeight = height => Number.isInteger(height) && height >= 0 && height <= MAX_HEIGHT;
  const DAY = 86400000;
  const DATE = /^\d{4}-\d{2}-\d{2}$/;
  const departureMessages = {
    needs_time: "Az induláshoz kezdési időpont kell.",
    needs_origin: "A kijelölt személy használható HA-helyadata nem érhető el.",
    needs_person: "Válassz személyt az indulás kiszámításához.",
    needs_destination: "Az induláshoz beállított úti cél kell.",
    memory_unavailable: "A tartós helyadatok szolgáltatása jelenleg nem érhető el.",
    waze_unavailable: "A Home Assistant Waze menetidőszolgáltatása nem érhető el.",
    route_unavailable: "A Waze nem adott használható menetidőt ehhez az útvonalhoz.",
    no_route: "A Waze nem talált útvonalat a feloldott célhoz.",
    geocode_not_found: "A célhelyszín címe nem azonosítható.",
    geocode_ambiguous: "Több helyszín egyezik. Pontosítsd a címet.",
    geocode_unavailable: "A címfeloldó szolgáltatás jelenleg nem érhető el.",
    geocode_disabled: "A szöveges címek feloldása ki van kapcsolva.",
    travel_disabled: "A menetidőszámítás ki van kapcsolva.",
    pending_estimate: "Az Agenda a következő ellenőrzéskor számolja ki az indulást.",
    unverified_event: "Az eseménynek nincs ellenőrizhető naptárazonosítója.",
    event_started: "Az esemény már elkezdődött.",
    not_scheduled: "Nincs indulási becslés.",
  };
  const refreshErrors = {
    agenda_unavailable: "Az Agenda háttérszolgáltatása nem érhető el.",
    invalid_calendar_window: "Az Agenda lekérdezési időszaka érvénytelen.",
    invalid_entity_id: "A kártyához beállított egyik naptárazonosító érvénytelen.",
    invalid_id: "A kártyához beállított egyik naptárazonosító érvénytelen.",
    invalid_collection: "A kártyához beállított naptárak listája érvénytelen.",
    unknown_command: "Az Agenda kártya végpontja nem érhető el a Home Assistantban.",
    unauthorized: "Az Agenda megnyitásához adminisztrátori jogosultság kell.",
  };
  const refreshError = error => {
    const code = error?.code;
    const message = Object.hasOwn(refreshErrors, code) ? refreshErrors[code] : "Az Agenda frissítése sikertelen.";
    return typeof code === "string" && /^[a-z0-9_]{1,48}$/.test(code) ? `${message} (${code})` : message;
  };

  const calendarColor = (native, fallback, styles) => {
    const usable = value => Boolean(value && !/\bvar\(/i.test(value) && CSS.supports("color", value));
    if (typeof native === "string") {
      const color = native.trim();
      const themeName = color.toLowerCase();
      const themeColor = /^[a-z][a-z-]*$/.test(themeName)
        ? styles.getPropertyValue(`--${themeName}-color`).trim() : "";
      if (usable(themeColor)) return themeColor;
      const variable = /^var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)$/.exec(color);
      const resolved = variable ? styles.getPropertyValue(variable[1]).trim() || variable[2] : color;
      if (usable(resolved)) return resolved;
    }
    return typeof fallback === "string" && usable(fallback) ? fallback : "";
  };

  const el = (type, cls, value) => {
    const node = document.createElement(type);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const time = (value, zone) => new Intl.DateTimeFormat("hu-HU", {
    timeZone: zone, hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(new Date(value));
  const day = (value, zone) => {
    if (DATE.test(value)) return value;
    const instant = new Date(value);
    if (!Number.isFinite(instant.getTime()) || !value) return null;
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
    }).formatToParts(instant);
    return ["year", "month", "day"].map(type => parts.find(part => part.type === type).value).join("-");
  };
  const shift = (value, count) => new Date(Date.parse(value + "T00:00:00Z") + DAY * count).toISOString();
  const dayLabel = (value) => new Intl.DateTimeFormat("hu-HU", {
    timeZone: "UTC", weekday: "long", month: "long", day: "numeric",
  }).format(new Date(value + "T12:00:00Z"));

  const sheet = `
    :host { display:block; min-width:0; container-type:inline-size }
    ha-card { overflow:hidden; --rule:var(--divider-color); --quiet:var(--secondary-text-color); color:var(--primary-text-color) }
    header { display:flex; align-items:center; gap:8px; padding:3px 8px; min-height:37px;
      background:var(--secondary-background-color,var(--card-background-color)); border-bottom:1px solid var(--rule) }
    h2 { flex:1; text-align:center; font-size:16px; font-weight:650; margin:0 }
    button { background:transparent; color:inherit; border:0; min-height:44px; min-width:44px;
      cursor:pointer; font:inherit; border-radius:7px }
    button:focus-visible, summary:focus-visible { outline:2px solid var(--primary-color); outline-offset:-2px }
    button:hover, summary:hover { background:rgba(127,127,127,.10) }
    .content { padding:0 8px 6px; overflow:auto }
    .grid { display:grid; grid-template-columns:minmax(0,1fr); align-items:start; gap:0 8px }
    @container (min-width:620px) {
      .grid.two { grid-template-columns:repeat(2,minmax(0,1fr)) }
      .grid.two > section + section { border-left:1px solid var(--rule); padding-left:8px }
    }
    h3 { display:flex; justify-content:space-between; gap:6px; margin:7px 0 1px; padding:7px 3px 0;
      font-size:12px; text-transform:uppercase; color:var(--quiet); border-top:1px solid var(--rule) }
    h3:first-child { border-top:0 }
    .date { font-weight:400; text-align:right }
    details + details { border-top:1px solid var(--rule) }
    summary { display:flex; align-items:center; gap:7px; padding:5px 3px; min-height:44px;
      box-sizing:border-box; list-style:none; cursor:pointer; overflow-wrap:anywhere }
    summary::-webkit-details-marker { display:none }
    summary ha-icon { color:#e5a025; --mdc-icon-size:20px; flex:none }
    .calendar ha-icon { color:#64a5ed }
    .body { flex:1; min-width:0; font-size:14px; font-weight:600 }
    .meta { font-size:12px; color:var(--quiet); line-height:1.35; font-weight:400 }
    .time { font-weight:650; white-space:nowrap; font-variant-numeric:tabular-nums }
    summary .chevron { color:var(--quiet); --mdc-icon-size:16px }
    details[open] .chevron { transform:rotate(180deg) }
    .detail { padding:2px 6px 6px 30px }
    .create { padding:0 10px; white-space:nowrap; color:var(--primary-color); font-weight:650 }
    .event-form { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px;
      padding:10px 4px; border-bottom:1px solid var(--rule) }
    .event-form label { display:grid; gap:4px; font-size:12px; color:var(--quiet) }
    .event-form label[hidden] { display:none }
    .event-form input:not([type=checkbox]), .event-form select {
      box-sizing:border-box; width:100%; min-width:0; min-height:40px; padding:6px;
      border:1px solid var(--rule); border-radius:5px; background:var(--card-background-color);
      color:var(--primary-text-color); font:inherit }
    .event-form .full { grid-column:1 / -1 }
    .event-form .check { display:flex; align-items:center; gap:6px }
    .event-actions { display:flex; justify-content:flex-end; align-items:center; gap:6px }
    .event-actions .save { color:var(--primary-color); font-weight:650 }
    .delete-event { color:var(--error-color); padding:0 8px }
    .empty { color:var(--quiet); text-align:center; padding:9px 0 }
    .error { color:var(--error-color); padding:6px 3px }
  `;

  const calendarIds = value => Array.isArray(value) ? [...new Set(value.filter(id =>
    typeof id === "string" && /^calendar\.[a-z0-9_]+$/.test(id)))].slice(0, 12) : [];

  const eventTime = value => typeof value === "string" ? value : value?.dateTime || value?.date;

  function eventsForWindow(items, calendars, zone, now, days) {
    const today = day(now, zone);
    const end = shift(today, days).slice(0, 10);
    const seen = new Set();
    const calendarRows = calendars.filter(event => {
      if (!event.uid) return true;
      const start = eventTime(event.start);
      const key = JSON.stringify([event.uid, event.recurrence_id, day(start, zone),
        DATE.test(start) ? null : Date.parse(start)]);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    const rows = [
      ...items.map(item => ({...item, start: item.starts_at})),
      ...calendarRows.map(event => ({title: event.summary, start: eventTime(event.start),
                                  end: eventTime(event.end),
                                  source: event.source, calendar: true})),
    ].flatMap(row => {
      const starts = day(row.start, zone);
      if (!starts || starts >= end) return [];
      if (starts < today) {
        const finish = day(row.end, zone);
        if (!finish || finish < today || (finish === today &&
            (DATE.test(row.end) || time(row.end, zone) === "00:00"))) return [];
      }
      return [{...row, day: starts < today ? today : starts, allDay: DATE.test(row.start)}];
    });
    rows.sort((a, b) => a.day.localeCompare(b.day) || Number(b.allDay) - Number(a.allDay) ||
      (a.allDay ? 0 : Date.parse(a.start) - Date.parse(b.start)) ||
      a.title.localeCompare(b.title, "hu"));
    return {today, rows};
  }

  class Agenda extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({mode: "open"});
      this.setConfig({});
    }

    static getStubConfig() { return {title: "Nabu Recall Agenda", days: 7, max_height: DEFAULT_HEIGHT}; }

    static getConfigElement() { return document.createElement(EDITOR); }

    setConfig(config) {
      this.config = {...Agenda.getStubConfig(), ...config};
      if (!validHeight(this.config.max_height)) this.config.max_height = DEFAULT_HEIGHT;
      if (![1, 7, 14, 30].includes(this.config.days)) this.config.days = 7;
      if (Array.isArray(config.calendars)) this.config.calendars = calendarIds(config.calendars);
      else delete this.config.calendars;
      this.generation = (this.generation || 0) + 1;
      this.items = [];
      this.eventForm = null;
      this.writeNotice = null;
      this.calendarWrites = {};
      this.defaultCalendar = null;
      this.people = {};
      this.legacy = [];
      this.events = [];
      this.errors = [];
      this.loading = true;
      this.render();
      this.refresh();
    }

    set hass(value) {
      const changed = !this.home || value.user?.id !== this.home.user?.id ||
        value.user?.is_admin !== this.home.user?.is_admin ||
        value.config?.time_zone !== this.home.config?.time_zone;
      this.home = value;
      if (changed) this.setConfig(this.config);
    }

    connectedCallback() {
      this.refresh();
      if (!this.timer) this.timer = setInterval(() => this.refresh(), 60000);
    }

    disconnectedCallback() {
      clearInterval(this.timer);
      this.timer = null;
      this.generation++;
    }

    getCardSize() { return this.config.max_height ? Math.ceil((this.config.max_height + 43) / 50) : 5; }

    async refresh() {
      if (!this.isConnected || !this.home || this.eventForm || this.writePending || this.busy === this.generation) return;
      const generation = this.generation;
      this.busy = generation;
      const home = this.home;
      const zone = home.config?.time_zone || "UTC";
      try {
        if (!home.user?.is_admin) {
          this.errors = ["Az Agenda megnyitásához adminisztrátori jogosultság kell."];
          return;
        }
        const today = day(Date.now(), zone);
        const agenda = await home.callWS({
          type: "nabu_recall/agenda",
          start: shift(today, -1), end: shift(today, this.config.days + 1),
          ...(this.config.calendars ? {calendars: this.config.calendars} : {}),
        });
        if (generation !== this.generation || !this.isConnected) return;
        const name = id => home.states[id]?.attributes?.friendly_name || id;
        this.errors = agenda.failed.map(id => "Naptár nem elérhető: " + name(id));
        this.legacy = agenda.legacy;
        this.calendarWrites = agenda.calendar_writes || {};
        this.defaultCalendar = agenda.default_calendar;
        this.people = agenda.people || {};
        this.items = agenda.events.map(event => ({
          ...event, calendar: true, calendarId: event.calendar, source: name(event.calendar),
        }));
        this.events = [];
      } catch (error) {
        if (generation === this.generation) {
          this.items = [];
          this.events = [];
          this.legacy = [];
          this.calendarWrites = {};
          this.errors = [refreshError(error)];
        }
      } finally {
        if (this.busy === generation) this.busy = null;
        if (generation === this.generation && this.isConnected) {
          this.loading = false;
          this.render();
        }
      }
    }

    calendarName(id) {
      return this.home.states[id]?.attributes?.friendly_name || id;
    }

    async writeEvent(action, payload, status) {
      if (this.writePending) return;
      this.writePending = true;
      this.writeNotice = null;
      status.textContent = "";
      const generation = this.generation;
      try {
        await this.home.callWS({type: "nabu_recall/agenda", [action]: payload});
      } catch (error) {
        const codes = ["event_exists", "event_not_verified", "invalid_event_time", "calendar_read_only",
                       "calendar_unavailable", "calendar_write_unverified"];
        status.textContent = codes.includes(error?.code) && error?.message ||
          "A művelet nem igazolható. Ellenőrizd a naptárt.";
        return;
      } finally {
        this.writePending = false;
      }
      if (this.generation !== generation || !this.isConnected) return;
      this.eventForm = null;
      this.writeNotice = action === "create_event" ? "Esemény létrehozva." : "Esemény törölve.";
      this.generation++;
      await this.refresh();
    }

    createForm(calendars, zone) {
      const form = el("form", "event-form");
      const field = (label, type, cls = "") => {
        const wrapper = el("label", cls, label);
        const input = el(type === "select" ? "select" : "input");
        if (type !== "select") input.type = type;
        wrapper.append(input);
        form.append(wrapper);
        return input;
      };
      const title = field("Esemény neve", "text", "full");
      title.required = true;
      title.maxLength = 200;
      const calendar = field("Naptár", "select", "full");
      for (const id of calendars) calendar.append(new Option(this.calendarName(id), id));
      calendar.value = calendars.includes(this.defaultCalendar) ? this.defaultCalendar : calendars[0];
      const allDay = field("Egész napos", "checkbox", "check full");
      const start = field("Kezdőnap", "date");
      start.required = true;
      start.value = day(Date.now(), zone);
      const end = field("Befejező nap (opcionális)", "date");
      const startTime = field("Kezdés", "time");
      const endTime = field("Befejezés (opcionális)", "time");
      const updateTimeFields = () => {
        startTime.parentElement.hidden = endTime.parentElement.hidden = allDay.checked;
        startTime.required = !allDay.checked;
      };
      allDay.onchange = updateTimeFields;
      updateTimeFields();
      const location = field("Helyszín (opcionális)", "text", "full");
      location.maxLength = 1024;
      const status = el("div", "error full");
      status.setAttribute("role", "status");
      const buttons = el("div", "event-actions full");
      const cancel = el("button", "", "Mégse");
      cancel.type = "button";
      cancel.onclick = () => {
        if (this.writePending) return;
        this.eventForm = null;
        this.render();
      };
      const save = el("button", "save", "Létrehozás");
      buttons.append(cancel, save);
      form.append(status, buttons);
      form.addEventListener("submit", async event => {
        event.preventDefault();
        if (this.writePending) return;
        if (!title.value.trim()) {
          status.textContent = "Add meg az esemény nevét.";
          return;
        }
        if (!allDay.checked && end.value && !endTime.value) {
          status.textContent = "A befejező naphoz időpontot is adj meg.";
          return;
        }
        const payload = {
          calendar: calendar.value, title: title.value.trim(), date: start.value,
          all_day: allDay.checked, location: location.value.trim(),
          ...(end.value ? {end_date: end.value} : {}),
          ...(allDay.checked ? {} : {start_time: startTime.value,
            ...(endTime.value ? {end_time: endTime.value} : {})}),
        };
        save.disabled = cancel.disabled = true;
        await this.writeEvent("create_event", payload, status);
        save.disabled = cancel.disabled = false;
      });
      return form;
    }

    eventDeletion(row, zone) {
      const line = el("div", "detail");
      const remove = el("button", "delete-event", "Esemény törlése");
      remove.type = "button";
      const status = el("div", "error");
      status.setAttribute("role", "status");
      remove.onclick = async () => {
        if (this.writePending) return;
        const starts = day(row.start, zone) + (row.allDay ? " · Egész nap" : " · " + time(row.start, zone));
        if (!window.confirm(`Törlöd ezt az eseményt?\n${row.title}\n${starts}\n${row.source}`)) return;
        remove.disabled = true;
        await this.writeEvent("delete_event", {
          calendar: row.calendarId, agenda_event_id: row.id,
          observed_start: row.observed_start, revision: row.delete_revision,
        }, status);
        remove.disabled = false;
      };
      line.append(remove, status);
      return line;
    }

    eventOptions(row) {
      const form = el("form", "meta detail");
      const personLabel = el("label", "", "Személy ");
      const person = el("select");
      const autoPerson = !row.assigned_person_id && row.person_name;
      person.append(new Option(autoPerson ? `Automatikus felismerés – ${autoPerson}` : "Automatikus felismerés", ""));
      for (const [id, entry] of Object.entries(this.people)) {
        person.append(new Option(entry.name, id));
      }
      if (row.assigned_person_id && !this.people[row.assigned_person_id]) {
        person.append(new Option("A korábbi személy nem érhető el", row.assigned_person_id));
      }
      person.value = row.assigned_person_id || "";
      personLabel.append(person);
      form.append(personLabel);
      const save = el("button", "", "Mentés");
      const status = el("div", "error");
      status.setAttribute("role", "status");
      form.append(save, status);
      form.addEventListener("submit", async event => {
        event.preventDefault();
        save.disabled = true;
        status.textContent = "";
        try {
          await this.home.callWS({type: "nabu_recall/agenda", set_event: {
            calendar: row.calendarId, agenda_event_id: row.id, observed_start: row.observed_start,
            person_id: person.value || null,
          }});
          await this.refresh();
        } catch {
          status.textContent = "A hozzárendelés mentése sikertelen.";
        } finally {
          save.disabled = false;
        }
      });
      return form;
    }

    render() {
      const zone = this.home?.config?.time_zone || "UTC";
      const themeStyles = getComputedStyle(this);
      const expanded = new Set([...this.shadowRoot.querySelectorAll("details[open]")].map(node => node.dataset.key));
      const scroll = this.shadowRoot.querySelector(".content")?.scrollTop || 0;
      const style = el("style", "", sheet);
      const card = el("ha-card");
      const header = el("header");
      const icon = el("ha-icon");
      icon.setAttribute("icon", "mdi:calendar-clock");
      icon.setAttribute("aria-hidden", "true");
      const button = el("button", "", "↻");
      button.type = "button";
      button.setAttribute("aria-label", "Frissítés");
      button.onclick = () => this.refresh();
      header.append(icon, el("h2", "", this.config.title));
      const calendars = Object.keys(this.calendarWrites).filter(id => this.calendarWrites[id].create);
      if (calendars.length) {
        const create = el("button", "create", "+ Új esemény");
        create.type = "button";
        create.disabled = Boolean(this.eventForm);
        create.onclick = () => {
          if (this.writePending) return;
          this.eventForm = this.createForm(calendars, zone);
          this.render();
          this.eventForm.querySelector("input").focus();
        };
        header.append(create);
      }
      header.append(button);
      const content = el("div", "content");
      if (this.config.max_height) content.style.maxHeight = this.config.max_height + "px";
      if (this.eventForm) content.append(this.eventForm);
      if (this.writeNotice) {
        const notice = el("div", "meta detail", this.writeNotice);
        notice.setAttribute("role", "status");
        content.append(notice);
      }
      for (const error of this.errors) content.append(el("div", "error", error));
      if (this.legacy.length) {
        const archive = el("details");
        archive.append(el("summary", "", "Korábbi Agenda-bejegyzések (" + this.legacy.length + ")"));
        for (const record of this.legacy) {
          const line = el("div", "detail");
          line.append(el("div", "", record.starts_at + " · " + record.title));
          if (record.migrated_to) {
            line.append(el("span", "meta", "Hozzárendelve"));
          } else {
            const select = el("select");
            select.setAttribute("aria-label", "Meglévő naptári esemény kiválasztása");
            select.add(new Option("Meglévő naptári esemény kiválasztása", ""));
            const candidates = this.items.filter(event => event.id);
            candidates.forEach((event, index) => select.add(new Option(
              event.starts_at + " · " + event.title + " · " + event.source, String(index))));
            const link = el("button", "", "Hozzárendelés");
            link.disabled = true;
            select.onchange = () => { link.disabled = !select.value; };
            link.onclick = async () => {
              const event = candidates[Number(select.value)];
              if (!event || !window.confirm("Hozzárendeled a korábbi Agenda-adatokat a kiválasztott eseményhez?")) return;
              link.disabled = true;
              try {
                await this.home.callWS({type: "nabu_recall/agenda", link_legacy: {
                  legacy_id: record.id, calendar: event.calendarId, agenda_event_id: event.id,
                  observed_start: event.observed_start,
                }});
                await this.refresh();
              } catch {
                this.errors.push("A hozzárendelés nem igazolható. Frissítsd a kártyát.");
                this.render();
              }
            };
            line.append(select, link);
          }
          archive.append(line);
        }
        content.append(archive);
      }
      if (this.loading) content.append(el("div", "empty", "Betöltés…"));
      else {
        const {today, rows} = eventsForWindow(this.items, this.events, zone, Date.now(), this.config.days);
        const groups = [rows.filter(row => row.day === today), rows.filter(row => row.day !== today)]
          .filter(group => group.length);
        const grid = el("div", "grid" + (groups.length === 2 ? " two" : ""));
        for (const group of groups) {
          const section = el("section");
          let previous;
          for (const row of group) {
            if (previous !== row.day) {
              const heading = el("h3");
              heading.append(el("span", "", row.day === today ? "Ma" : dayLabel(row.day)));
              if (row.day === today) heading.append(el("span", "date", dayLabel(row.day)));
              section.append(heading);
              previous = row.day;
            }
            const details = el("details");
            details.dataset.key = row.id || JSON.stringify([row.source, row.start, row.end, row.title]);
            details.open = expanded.has(details.dataset.key);
            const summary = el("summary", row.calendar ? "calendar" : "");
            const icon = el("ha-icon");
            icon.setAttribute("icon", row.calendar ? "mdi:calendar-outline" : "mdi:calendar-account");
            icon.setAttribute("aria-hidden", "true");
            const color = calendarColor(row.color, row.fallback_color, themeStyles);
            if (color) icon.style.color = color;
            const body = el("div", "body", row.title);
            const plan = row.departure;
            const meta = [row.source, row.person_name, row.location || row.destination_name].filter(Boolean);
            let info = departureMessages[plan?.status];
            if (plan?.status === "simulated" || plan?.status === "waze") {
              const date = day(plan.departure_at, zone);
              const label = plan.status === "waze" ? "Javasolt indulás: " : "Szimulált indulás: ";
              meta.push(label + (date === row.day ? "" : dayLabel(date) + " ") +
                time(plan.departure_at, zone));
              info = "Menetidő: " + plan.travel_minutes + " perc";
              if (plan.buffer_minutes) info += " · tartalék " + plan.buffer_minutes + " perc";
            } else if (row.calendar && !info) {
              info = row.allDay ? "Egész napos naptáresemény" : "Vége: " + time(row.end, zone);
            }
            if (meta.length) body.append(el("div", "meta", meta.join(" · ")));
            const chevron = el("ha-icon", "chevron");
            chevron.setAttribute("icon", "mdi:chevron-down");
            chevron.setAttribute("aria-hidden", "true");
            summary.append(icon, body, el("span", "time", row.allDay ? "Egész nap" : time(row.start, zone)), chevron);
            details.append(summary, el("div", "meta detail", info));
            if (row.id && row.observed_start && row.calendarId && !row.allDay) {
              details.append(this.eventOptions(row));
            }
            if (row.delete_revision && this.calendarWrites[row.calendarId]?.delete) {
              details.append(this.eventDeletion(row, zone));
            }
            section.append(details);
          }
          grid.append(section);
        }
        if (groups.length) content.append(grid);
        else if (!this.errors.length) content.append(el("div", "empty", "Nincs esemény a kiválasztott időszakban."));
      }
      card.append(header, content);
      this.shadowRoot.replaceChildren(style, card);
      content.scrollTop = scroll;
    }
  }

  const editorLabels = {
    title: "Kártya címe",
    days: "Megjelenített időszak",
    max_height: "Lista maximális magassága (px)",
    calendars: "Naptárak ezen a kártyán",
  };

  function editorData(config) {
    return {
      title: config.title ?? "Nabu Recall Agenda",
      days: String(config.days ?? 7),
      max_height: validHeight(config.max_height) ? config.max_height : DEFAULT_HEIGHT,
      calendars: calendarIds(config.calendars),
    };
  }

  function applyEditorData(config, data) {
    const result = {...config, type: "custom:" + TAG};
    result.title = typeof data.title === "string" && data.title.trim() ? data.title.trim() : "Nabu Recall Agenda";
    const days = Number(data.days);
    result.days = [1, 7, 14, 30].includes(days) ? days : 7;
    result.max_height = validHeight(data.max_height) ? data.max_height : DEFAULT_HEIGHT;
    const calendars = calendarIds(data.calendars);
    if (calendars.length) result.calendars = calendars;
    else if (!Array.isArray(config.calendars) || config.calendars.length) delete result.calendars;
    // Preserve an intentionally empty legacy override on unrelated edits.
    return result;
  }

  class AgendaEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({mode: "open"});
      this.form = document.createElement("ha-form");
      this.form.computeLabel = field => editorLabels[field.name];
      this.form.computeHelper = field => field.name === "max_height" ? "0 = magasságkorlát nélkül." :
        field.name === "calendars" ? "Üres lista: az integrációban kiválasztott naptárak öröklése." : undefined;
      this.form.addEventListener("value-changed", event => {
        event.stopPropagation();
        const previous = editorData(this.config);
        const data = {...previous, ...event.detail.value};
        this.config = applyEditorData(this.config, data);
        this.dispatchEvent(new CustomEvent("config-changed", {
          detail: {config: this.config}, bubbles: true, composed: true,
        }));
      });
      this.shadowRoot.append(this.form);
    }

    set hass(value) { this.form.hass = value; }

    setConfig(config) {
      this.config = config;
      this.updateForm();
    }

    updateForm() {
      const data = editorData(this.config);
      this.form.data = data;
      this.form.schema = [
        {name: "title", selector: {text: {}}},
        {name: "days", selector: {select: {mode: "dropdown", options: [1, 7, 14, 30].map(days =>
          ({value: String(days), label: days + " nap"}))}}},
        {name: "max_height", selector: {number: {mode: "box", min: 0, max: MAX_HEIGHT, step: 1}}},
        {name: "calendars", selector: {entity: {filter: [{domain: "calendar"}], multiple: true}}},
      ];
    }
  }

  if (!customElements.get(TAG)) customElements.define(TAG, Agenda);
  if (!customElements.get(EDITOR)) customElements.define(EDITOR, AgendaEditor);
  window.customCards = window.customCards || [];
  if (!window.customCards.some(card => card.type === TAG)) {
    window.customCards.push({type: TAG, name: "Nabu Recall Agenda",
      description: "Naptár, személyhez rendelt programok és indulási emlékeztetők", preview: false});
  }
  if (typeof module !== "undefined" && module.exports) module.exports = {refreshError, calendarColor, day, eventsForWindow, validHeight, editorData, applyEditorData};
})();
