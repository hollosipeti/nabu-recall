/* Run from the repository root with gjs tests/test_agenda_card.js. */
const GLib = imports.gi.GLib;
const source = GLib.file_get_contents("custom_components/nabu_recall/agenda/frontend/agenda-card.js")[1];
const module = {exports: {}};
const elements = new Map();
const customElements = {get: tag => elements.get(tag), define: (tag, element) => elements.set(tag, element)};
const window = {};
const HTMLElement = class {};
const CSS = {supports: (_property, value) => /^#[a-f0-9]{6}$/i.test(value)};
const Option = class { constructor(text, value) { Object.assign(this, {text, value}); } };
const document = {createElement: tag => ({
  tag, children: [],
  append(...children) {
    for (const child of children) if (child && typeof child === "object") child.parentElement = this;
    this.children.push(...children);
  },
  setAttribute() {},
  addEventListener(_type, listener) { this.submit = listener; },
})};
eval(new TextDecoder().decode(source));
const {refreshError, calendarColor, eventsForWindow, validHeight, editorData, applyEditorData} = module.exports;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(refreshError({code:"agenda_unavailable"}).includes("háttérszolgáltatása"), "Show a known backend error");
assert(refreshError({code:"unknown_error", message:"internal response"}).endsWith("(unknown_error)"),
  "Expose only the safe error code");
assert(!refreshError({code:"<script>", message:"internal response"}).includes("<script>"), "Discard unsafe codes");
const theme = {getPropertyValue: key => ({"--amber-color":" #ffbf00 "})[key] || ""};
assert(calendarColor("amber", "#ff8800", theme) === "#ffbf00", "Resolve HA theme color");
assert(calendarColor("#008080", "#ff8800", theme) === "#008080", "Use a native CSS color");
assert(calendarColor("var(--amber-color)", "#ff8800", theme) === "#ffbf00", "Resolve an explicit theme variable");
assert(calendarColor("var(--missing-color)", "#ff8800", theme) === "#ff8800", "Use saved fallback when a variable is missing");
assert(calendarColor("invalid-color", "#ff8800", theme) === "#ff8800", "Use saved fallback when native color is invalid");
assert(calendarColor(null, "#ff8800", theme) === "#ff8800", "Use saved fallback when native color is absent");
assert(calendarColor("invalid-color", null, theme) === "", "Keep the card's own color when neither is available");

const zone = "Europe/Budapest";
const result = eventsForWindow(
  [{id:"1", title:"Egész napos", starts_at:"2027-01-03"},
   {id:"2", title:"Rendelt program", starts_at:"2027-01-02T23:15:00Z"},
   {id:"3", title:"Kieső", starts_at:"2027-01-04"}],
  [{summary:"Folyamatban", start:{date:"2027-01-01"}, end:{date:"2027-01-04"}, source:"Teszt"},
   {summary:"Már lezárt", start:{date:"2027-01-01"}, end:{date:"2027-01-03"}, source:"Teszt"}],
  zone, Date.parse("2027-01-02T23:05:00Z"), 1
);
assert(result.today === "2027-01-03", "Local midnight");
assert(result.rows.length === 3, "Window and exclusive all-day end");
assert(result.rows[0].allDay && result.rows[1].allDay, "All-day rows first");
assert(result.rows[2].id === "2", "Agenda appears after all-day calendar entries");
assert(result.rows[2].day === "2027-01-03", "UTC input uses the HA time zone");
assert(elements.has("nabu-recall-agenda"), "Lovelace custom element registered");
assert(elements.has("nabu-recall-agenda-editor"), "Lovelace height editor registered");
assert(elements.get("nabu-recall-agenda").getStubConfig().max_height === 360, "Default height");
assert([0, 360, 1200].every(validHeight), "Default, explicit maximum and unlimited height");
assert([-1, 1201, 10.5, "360", null].every(value => !validHeight(value)), "Invalid heights");
const cardPrototype = elements.get("nabu-recall-agenda").prototype;
assert(cardPrototype.getCardSize.call({config:{max_height:600}})
  > cardPrototype.getCardSize.call({config:{max_height:200}}), "Configured height informs masonry layout");
const duplicateCalendar = eventsForWindow([], [
  {uid:"one", summary:"Program", start:{date:"2027-01-03"}, end:{date:"2027-01-04"}},
  {uid:"one", summary:"Azonos program másik naptárból", start:{date:"2027-01-03"}, end:{date:"2027-01-04"}},
  {uid:"two", summary:"Program", start:{date:"2027-01-03"}, end:{date:"2027-01-04"}},
], zone, Date.parse("2027-01-02T23:05:00Z"), 1);
assert(duplicateCalendar.rows.length === 2, "Deduplicate calendar copies without collapsing unrelated events");
const prefs = editorData({title:"Teszt", days:14, max_height:480, calendars:["calendar.qa"]});
assert(prefs.title === "Teszt" && prefs.days === "14" && prefs.max_height === 480, "All display settings are editable");
assert(prefs.calendars[0] === "calendar.qa", "Existing explicit calendars are preserved");
const defaults = applyEditorData({calendars:["calendar.old"]}, {...prefs, calendars:[]});
assert(!Object.hasOwn(defaults,"calendars"), "Default uses integration calendars");
const explicit = applyEditorData(defaults, {...prefs,
  calendars:["calendar.qa","calendar.qa","light.desk"]});
assert(explicit.calendars.length === 1 && explicit.calendars[0] === "calendar.qa", "Calendar selector stores valid unique entities");

async function checkEventAssignment() {
  const calls = [];
  const card = {people: {person_a: {name: "Teszt A"}},
    home: {callWS: async payload => calls.push(payload)}, refresh: async () => {}};
  const form = cardPrototype.eventOptions.call(card, {
    calendar: true, calendarId: "calendar.qa", id: "event_id", observed_start: "2027-01-03T08:15:00+01:00",
    person_name: "Teszt B",
  });
  const person = form.children[0].children[0];
  assert(form.children.length === 3, "Only the person selector, save button, and status are shown");
  assert(person.children[0].text === "Automatikus felismerés – Teszt B" && person.value === "",
    "The inferred person is visible while automatic assignment remains selected");
  person.value = "person_a";
  await form.submit({preventDefault() {}});
  assert(calls[0].set_event.calendar === "calendar.qa", "Save uses the calendar entity ID");
  assert(calls[0].set_event.person_id === "person_a" && !Object.hasOwn(calls[0].set_event, "remind"),
    "Save keeps the selected person and leaves automation to the global setting");
}

async function checkEventControls() {
  const calls = [];
  const card = {calendarName: id => id, defaultCalendar: "calendar.preferred",
    writeEvent: async (action, data) => calls.push({action, data})};
  const form = cardPrototype.createForm.call(card, ["calendar.other", "calendar.preferred"], zone);
  const fields = form.children.slice(0, 8).map(label => label.children[0]);
  const [title, calendar, allDay, start, end, startTime, endTime, location] = fields;
  assert(calendar.value === "calendar.preferred", "Select the integration's writable default");
  title.value = "Próba";
  start.value = "2027-01-03";
  end.value = "";
  startTime.value = "08:15";
  endTime.value = "08:45";
  location.value = "Műhely";
  await form.submit({preventDefault() {}});
  assert(calls[0].action === "create_event" && calls[0].data.location === "Műhely"
    && calls[0].data.start_time === "08:15" && calls[0].data.end_time === "08:45", "Create sends local form fields");
  allDay.checked = true;
  allDay.onchange();
  end.value = "2027-01-04";
  await form.submit({preventDefault() {}});
  assert(calls[1].data.all_day && !Object.hasOwn(calls[1].data, "start_time")
    && calls[1].data.end_date === "2027-01-04", "All-day excludes clock fields");
  const row = {calendarId: "calendar.preferred", source: "Próbanaptár", title: "Próba",
    id: "event", delete_revision: "revision", observed_start: "2027-01-03T08:15:00+01:00",
    start: "2027-01-03T08:15:00+01:00"};
  const [remove] = cardPrototype.eventDeletion.call(card, row, zone).children;
  window.confirm = () => false;
  await remove.onclick();
  assert(calls.length === 2, "Cancelling never writes");
  let prompt;
  window.confirm = message => { prompt = message; return true; };
  await remove.onclick();
  assert(prompt.includes("Próbanaptár") && prompt.includes("08:15") && prompt.includes("Próba"),
    "Deletion confirms the calendar, title and start");
  assert(calls[2].action === "delete_event" && calls[2].data.revision === "revision"
    && calls[2].data.agenda_event_id === "event", "Delete operates on the confirmed revision");
}

async function checkFamilyRefresh() {
  const calls = [];
  const response = {events: [{calendar: "calendar.shared", title: "Családi program"}], failed: [], legacy: []};
  const card = {generation: 1, isConnected: true, config: {days: 7},
    home: {user: {is_admin: false}, config: {time_zone: zone}, states: {},
      callWS: async message => {
        calls.push(message);
        return response;
      }},
    render() {},
  };
  await cardPrototype.refresh.call(card);
  assert(calls.length === 1 && calls[0].type === "nabu_recall/agenda", "Non-admins load the Agenda");
  assert(card.items[0].title === "Családi program" && !card.errors.length, "Family event is displayed");
  assert(!Object.keys(card.calendarWrites).length, "Read-only responses expose no writing controls");
  response.calendar_writes = {"calendar.shared": {create: true, delete: true}};
  response.default_calendar = "calendar.shared";
  await cardPrototype.refresh.call(card);
  assert(card.defaultCalendar === "calendar.shared" && card.calendarWrites["calendar.shared"].create &&
    card.calendarWrites["calendar.shared"].delete, "Family card uses the server-authorized calendar actions");
}

Promise.all([checkEventAssignment(), checkEventControls(), checkFamilyRefresh()]).then(() => print("Agenda Lovelace PASS: 40 assertions")).catch(error => {
  logError(error);
  imports.system.exit(1);
});
