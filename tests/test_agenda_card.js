/* Run from the repository root with gjs tests/test_agenda_card.js. */
const GLib = imports.gi.GLib;
const source = GLib.file_get_contents("custom_components/nabu_recall/agenda/frontend/agenda-card.js")[1];
const module = {exports: {}};
const elements = new Map();
const customElements = {get: tag => elements.get(tag), define: (tag, element) => elements.set(tag, element)};
const window = {};
const HTMLElement = class {};
const Option = class { constructor(text, value) { Object.assign(this, {text, value}); } };
const document = {createElement: tag => ({
  tag, children: [],
  append(...children) { this.children.push(...children); },
  setAttribute() {},
  addEventListener(_type, listener) { this.submit = listener; },
})};
eval(new TextDecoder().decode(source));
const {eventsForWindow, validHeight, editorData, applyEditorData} = module.exports;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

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
assert(!prefs.default_calendars && prefs.calendars[0] === "calendar.qa", "Existing explicit calendars are preserved");
const defaults = applyEditorData({calendars:["calendar.old"]}, {...prefs, default_calendars:true});
assert(!Object.hasOwn(defaults,"calendars"), "Default uses integration calendars");
const explicit = applyEditorData(defaults, {...prefs, default_calendars:false,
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

checkEventAssignment().then(() => print("Agenda Lovelace PASS: 20 assertions")).catch(error => {
  logError(error);
  imports.system.exit(1);
});
