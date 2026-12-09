/* Nabu Recall Agenda: local, read-only, no external dependencies. */
(() => {
  const TAG = "nabu-recall-agenda";
  const EDITOR = TAG + "-editor";
  const DAY = 86400000;
  const DAYS = [1, 7, 14, 30];
  const STATUS = {pending:"Várakozik", triggered:"Aktiválódott", delivering:"Kézbesítés folyamatban", submitted:"Értesítés elküldve", acknowledged:"Nyugtázva", expired:"Lejárt", needs_review:"Ellenőrizendő", delivery_unknown:"Bizonytalan kézbesítés", delivery_blocked:"Blokkolva", cancelled:"Visszavonva"};
  const defaults = {title:"Nabu Recall Agenda", days:7, calendars:[], recipients:[], show_history:false, show_state:true, group_linked:true};
  const isDate = x => typeof x === "string" && /^\d{4}-\d{2}-\d{2}$/.test(x);
  const instant = x => typeof x === "string" && !isDate(x) ? Date.parse(x) : NaN;
  const norm = x => String(x || "").trim().toLocaleLowerCase("hu-HU");
  const part = (x, tz) => {
    if (isDate(x)) return x;
    const d = new Date(x);
    if (!Number.isFinite(d.getTime())) return "";
    const p = new Intl.DateTimeFormat("en-CA", {timeZone:tz, year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(d);
    const get = k => p.find(v => v.type === k).value;
    return get("year")+"-"+get("month")+"-"+get("day");
  };
  const shift = (day,n) => new Date(Date.parse(day+"T00:00:00Z")+n*DAY).toISOString().slice(0,10);
  const fmtTime = (x,tz) => Number.isFinite(instant(x)) ? new Intl.DateTimeFormat("hu-HU",{timeZone:tz,hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(x)) : "";
  const eventTime = x => typeof x === "string" ? x : x && (x.dateTime || x.date);
  const uniq = (items,prefix,limit) => [...new Set((Array.isArray(items)?items:[]).filter(x=>typeof x==="string"&&x.startsWith(prefix)))].slice(0,limit);
  function configOf(config) {
    return {...defaults,...config,days:DAYS.includes(Number(config.days))?Number(config.days):7,
      calendars:uniq(config.calendars,"calendar.",12),recipients:uniq(config.recipients,"person.",50)};
  }
  function model(tasks, events, cfg, tz, now) {
    const today = part(now,tz), end = shift(today,cfg.days);
    const unscheduled=[], rows=[];
    for (const e of events) {
      const start = eventTime(e.start), finish = eventTime(e.end);
      const day=part(start,tz), last=part(finish,tz);
      if (!day || day>=end || (day<today && (!last || last<today || (isDate(finish)&&last===today) || (last===today&&fmtTime(finish,tz)==="00:00")))) continue;
      rows.push({kind:"calendar",day:day<today?today:day,originalDay:day,at:start,end:finish,allDay:isDate(start),title:e.summary||"Naptáresemény",source:e.source,sourceName:e.sourceName,children:[]});
    }
    const selected=tasks.filter(t=>(!t.history||cfg.show_history)&&(!cfg.recipients.length||cfg.recipients.includes(t.recipient)));
    for (const task of selected) {
      const t={...task,title:task.kind==="travel"?task.destination:task.message};
      if (t.kind==="state" && !t.history) {
        if (cfg.show_state) unscheduled.push(t);
        continue;
      }
      const at=t.at || t.closed_at, day=part(at,tz);
      // An active, overdue task remains visible rather than disappearing.
      if (!day || day>=end || (day<today&&t.history)) continue;
      const row={...t,at,day:day<today?today:day,overdue:day<today,children:[]};
      if (cfg.group_linked && t.calendar && Number.isFinite(instant(t.at))) {
        const matches=rows.filter(e=>e.kind==="calendar"&&e.source===t.calendar.entity_id&&norm(e.title)===norm(t.calendar.title)&&e.originalDay===t.calendar.day&&instant(e.at)===instant(t.at));
        if(matches.length===1){matches[0].children.push(row);continue;}
      }
      rows.push(row);
    }
    const order = x => x.allDay ? -1 : (Number.isFinite(instant(x.at))?instant(x.at):0);
    rows.sort((a,b)=>a.day.localeCompare(b.day)||order(a)-order(b)||a.title.localeCompare(b.title,"hu"));
    unscheduled.sort((a,b)=>a.title.localeCompare(b.title,"hu"));
    return {rows,unscheduled,today};
  }
  const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=String(txt);return n;};
  class Agenda extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});this._cfg=configOf({});this._generation=0;this._tasks=[];this._events=[];this._errors=[];}
    static getStubConfig(){return {...defaults};}
    static getConfigElement(){return document.createElement(EDITOR);}
    setConfig(config){
      this._cfg=configOf(config);this._generation++;this._tasks=[];this._events=[];this._errors=[];this._calendarErrors=[];this._entries=[];this._calendarKey="";this._loading=true;
      this._render();this._refresh(true);
    }
    set hass(hass){
      const changed=!this._hass||this._hass.user?.id!==hass.user?.id||this._hass.user?.is_admin!==hass.user?.is_admin||this._hass.config?.time_zone!==hass.config?.time_zone;
      this._hass=hass;
      if(changed){this._generation++;this._tasks=[];this._events=[];this._errors=[];this._calendarErrors=[];this._entries=[];this._calendarKey="";this._render();this._refresh(true);}
    }
    connectedCallback(){this._render();this._refresh(true);if(!this._timer)this._timer=setInterval(()=>this._refresh(false),30000);}
    disconnectedCallback(){clearInterval(this._timer);this._timer=null;this._generation++;}
    getCardSize(){return 5;}
    getGridOptions(){return {columns:12,min_columns:6,min_rows:3};}
    async _refresh(force){
      if(!this.isConnected||!this._hass||this._busy===this._generation)return;
      const gen=this._generation;this._busy=gen;
      const h=this._hass,c=this._cfg,tz=h.config?.time_zone||"UTC",today=part(Date.now(),tz);
      const errors=[];
      try{
        if(h.user?.is_admin!==true){
          if(gen===this._generation){this._tasks=[];this._events=[];this._errors=["Az emlékeztetőkhöz adminisztrátori jogosultság szükséges."];this._loading=false;this._render();}
          return;
        }
        let tasks=[],entries=[];
        const msg={type:"nabu_recall/agenda"};if(c.entry_id)msg.entry_id=c.entry_id;
        const taskRequest=h.callWS(msg).then(r=>{
          entries=r.entries||[];
          if(r.status==="ok")tasks=r.tasks||[];
          else errors.push(r.status==="choose_entry"?"Válaszd ki a Recall példányt (entry_id).":"A proaktív feladatnyilvántartás nem elérhető.");
        }).catch(()=>errors.push("Az emlékeztetők lekérdezése sikertelen."));
        const key=JSON.stringify([today,c.days,c.calendars,tz]);
        let ev=this._events,calErrors=this._calendarErrors||[],fresh=false;
        const calRequest=(async()=>{
          if(!force&&this._calendarKey===key&&Date.now()-this._calendarAt<300000)return;
          fresh=true;
          // Broad UTC envelope covers all local midnight offsets and DST changes.
          const start=new Date(Date.parse(today+"T00:00:00Z")-DAY).toISOString();
          const end=new Date(Date.parse(shift(today,c.days)+"T00:00:00Z")+DAY).toISOString();
          calErrors=[];
          const result=await Promise.allSettled(c.calendars.map(async id=>{
            const values=await h.callApi("GET","calendars/"+encodeURIComponent(id)+"?"+new URLSearchParams({start,end}));
            if(!Array.isArray(values))throw Error("Invalid calendar");
            return values.map(e=>({...e,source:id,sourceName:h.states[id]?.attributes?.friendly_name||id}));
          }));
          ev=[];result.forEach((r,i)=>{if(r.status==="fulfilled")ev.push(...r.value);else calErrors.push("Naptár nem elérhető: "+(h.states[c.calendars[i]]?.attributes?.friendly_name||c.calendars[i]));});
        })();
        await Promise.all([taskRequest,calRequest]);
        if(gen!==this._generation||!this.isConnected)return;
        this._tasks=tasks;this._events=ev;this._entries=entries;this._calendarErrors=calErrors;this._errors=[...errors,...calErrors];
        if(fresh){this._calendarKey=key;this._calendarAt=Date.now();}
        this._loading=false;this._render();
      }catch(err){
        if(gen===this._generation){this._tasks=[];this._events=[];this._errors=["A kártya frissítése sikertelen."];this._loading=false;this._render();}
      }finally{if(this._busy===gen)this._busy=null;}
    }
    _reminder(parent,t,tz,child=false){
      const line=el("div",child?"row child":"row"), icon=el("ha-icon","icon");
      icon.setAttribute("icon",t.kind==="travel"?"mdi:car-clock":t.kind==="state"?"mdi:bell-cog-outline":"mdi:bell-outline");
      line.append(icon);const body=el("div","body");
      const time=fmtTime(t.at,tz);
      body.append(el("div","name",(child?"":time?time+" · ":"")+t.title));
      const meta=[t.recipient_name,STATUS[t.status]||t.status,t.kind==="travel"?"Érkezési határidő":null,t.overdue?"Korábbi időpont":null].filter(Boolean).join(" · ");
      body.append(el("div","meta",meta));
      if(t.kind==="state")body.append(el("div","meta",t.condition));
      if(t.kind==="travel"){
        if(t.plan){
          const p=t.plan,departure=fmtTime(p.departure_at,tz),reminder=fmtTime(p.reminder_at,tz);
          body.append(el("div","detail",[reminder?"Jelzés: "+reminder:null,departure?"Indulás: "+departure:null,Number.isFinite(p.travel_minutes)?p.travel_minutes+" perc Waze":null].filter(Boolean).join(" · ")));
        }else body.append(el("div","meta",t.history?"Nincs tárolt útvonalterv":"Indulási idő később, Waze alapján"));
        if(t.message&&t.message!=="Indulási emlékeztető.")body.append(el("div","meta",t.message));
      }
      if(t.history&&t.closed_at)body.append(el("div","meta","Lezárva: "+fmtTime(t.closed_at,tz)));
      line.append(body);parent.append(line);
    }
    _render(){
      if(!this.shadowRoot)return;
      const tz=this._hass?.config?.time_zone||"UTC";
      const style=el("style");style.textContent=":host{display:block}ha-card{overflow:hidden;padding:0 16px 12px;color:var(--primary-text-color)}header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 0 8px}h2{font-size:20px;line-height:1.3;margin:0;font-weight:600}button{background:transparent;color:var(--primary-color);border:1px solid var(--divider-color);border-radius:8px;padding:7px 10px;cursor:pointer}h3{font-size:13px;font-weight:600;color:var(--secondary-text-color);margin:14px 0 5px;text-transform:capitalize}.row{display:flex;align-items:flex-start;gap:10px;padding:9px 0;border-top:1px solid var(--divider-color);overflow-wrap:anywhere}.icon{color:var(--primary-color);flex:none;--mdc-icon-size:21px}.body{flex:1;min-width:0}.name{font-size:14px;font-weight:600;line-height:1.4}.meta{font-size:12px;color:var(--secondary-text-color);margin-top:3px;white-space:pre-wrap}.detail{font-size:12px;color:var(--primary-text-color);margin-top:5px}.child{margin:5px 0 0 5px;padding:8px 0 0 10px;border-top:0;border-left:2px solid var(--primary-color)}.error{color:var(--error-color,#b00020);font-size:13px;padding:6px 0}.empty{padding:10px 0;color:var(--secondary-text-color)}";
      const card=el("ha-card"),header=el("header");header.append(el("h2","",this._cfg.title));
      const refresh=el("button","","Frissítés");refresh.type="button";refresh.setAttribute("aria-label","Naptár és emlékeztetők frissítése");refresh.onclick=()=>this._refresh(true);header.append(refresh);card.append(header);
      for(const error of this._errors||[])card.append(el("div","error",error));
      if((this._entries||[]).length>1&&!this._cfg.entry_id)for(const e of this._entries)card.append(el("div","meta",e.title+" · "+e.id));
      if(this._loading)card.append(el("div","empty","Betöltés…"));
      else{
        const data=model(this._tasks,this._events,this._cfg,tz,Date.now());
        let last="";
        for(const row of data.rows){
          if(row.day!==last){last=row.day;const label=new Intl.DateTimeFormat("hu-HU",{timeZone:"UTC",weekday:"long",month:"long",day:"numeric"}).format(new Date(last+"T12:00:00Z"));card.append(el("h3","",last===data.today?"Ma · "+label:label));}
          if(row.kind!=="calendar"){this._reminder(card,row,tz);continue;}
          const line=el("div","row"),icon=el("ha-icon","icon");icon.setAttribute("icon","mdi:calendar-outline");line.append(icon);
          const body=el("div","body"),start=row.allDay?"Egész nap":fmtTime(row.at,tz),end=row.allDay?"":fmtTime(row.end,tz);
          body.append(el("div","name",start+(end?"–"+end:"")+" · "+row.title),el("div","meta",row.sourceName||row.source));
          for(const child of row.children)this._reminder(body,child,tz,true);
          line.append(body);card.append(line);
        }
        if(data.unscheduled.length){card.append(el("h3","","Állapotvezérelt emlékeztetők"));for(const row of data.unscheduled)this._reminder(card,row,tz);}
        if(!data.rows.length&&!data.unscheduled.length&&!this._errors.length)card.append(el("div","empty","Nincs megjelenítendő esemény."));
      }
      this.shadowRoot.replaceChildren(style,card);
    }
  }
  class Editor extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});}
    setConfig(config){this._cfg=configOf(config);this._render();}
    set hass(hass){const first=!this._hass;this._hass=hass;if(first)this._render();}
    _change(key,value){this._cfg={...this._cfg,[key]:value};this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._cfg},bubbles:true,composed:true}));}
    _render(){
      if(!this._cfg)return;const root=el("div"),style=el("style");style.textContent="label{display:block;margin:10px 0}input:not([type=checkbox]),select{display:block;width:100%;box-sizing:border-box;padding:8px;background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:5px}fieldset{border:1px solid var(--divider-color);margin:10px 0;padding:8px;max-height:200px;overflow:auto}fieldset label{margin:5px 0}";root.append(style);
      for(const [key,name] of [["title","Cím"],["entry_id","Recall entry_id (több példánynál)"]]){
        const label=el("label","",name),input=el("input");input.value=this._cfg[key]||"";input.onchange=()=>this._change(key,input.value.trim());label.append(input);root.append(label);
      }
      const duration=el("label","","Időszak"),select=el("select");for(const d of DAYS){const option=el("option","",d+" nap");option.value=String(d);option.selected=d===this._cfg.days;select.append(option);}select.onchange=()=>this._change("days",Number(select.value));duration.append(select);root.append(duration);
      for(const [key,prefix,title] of [["calendars","calendar.","Naptárak"],["recipients","person.","Címzettek (üres = mindenki)"]]){
        const field=el("fieldset");field.append(el("legend","",title));const states=this._hass?.states||{};
        const ids=[...new Set([...Object.keys(states).filter(id=>id.startsWith(prefix)),...this._cfg[key]])].sort();
        for(const id of ids){const label=el("label"),box=el("input");box.type="checkbox";box.checked=this._cfg[key].includes(id);box.onchange=()=>{const values=this._cfg[key].filter(x=>x!==id);if(box.checked)values.push(id);this._change(key,values);};label.append(box,document.createTextNode(" "+(states[id]?.attributes?.friendly_name||id)));field.append(label);}root.append(field);
      }
      for(const [key,title] of [["show_history","Lezárt emlékeztetők"],["show_state","Állapotvezérelt emlékeztetők"],["group_linked","Kapcsolt naptári események csoportosítása"]]){
        const label=el("label"),box=el("input");box.type="checkbox";box.checked=!!this._cfg[key];box.onchange=()=>this._change(key,box.checked);label.append(box,document.createTextNode(" "+title));root.append(label);
      }
      this.shadowRoot.replaceChildren(root);
    }
  }
  if(!customElements.get(TAG))customElements.define(TAG,Agenda);
  if(!customElements.get(EDITOR))customElements.define(EDITOR,Editor);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(c=>c.type===TAG))window.customCards.push({type:TAG,name:"Nabu Recall Agenda",description:"Emlékeztetők és naptárak közös időrendben",preview:false});
  // Node's test runner executes this same implementation with a minimal DOM stub.
  if(typeof module!=="undefined"&&module.exports)module.exports={model,configOf,part,shift};
})();
