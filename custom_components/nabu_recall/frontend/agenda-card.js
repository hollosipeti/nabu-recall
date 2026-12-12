/* Nabu Recall Agenda: local, read-only, no external dependencies. */
(() => {
  const TAG = "nabu-recall-agenda";
  const EDITOR = TAG + "-editor";
  const DAY = 86400000;
  const DAYS = [1, 7, 14, 30];
  const STATUS = {pending:"Várakozik", triggered:"Aktiválódott", delivering:"Kézbesítés folyamatban", submitted:"Értesítés elküldve", acknowledged:"Nyugtázva", expired:"Lejárt", needs_review:"Ellenőrizendő", delivery_unknown:"Bizonytalan kézbesítés", delivery_blocked:"Blokkolva", cancelled:"Visszavonva"};
  const defaults = {title:"Nabu Recall Agenda", days:7, calendars:[], recipients:[], show_history:false, show_state:true, group_linked:true, compact:true, layout:"auto", max_items:5, max_height:280, appearance:"theme"};
  const isDate = x => typeof x === "string" && /^\d{4}-\d{2}-\d{2}$/.test(x);
  const instant = x => typeof x === "string" && !isDate(x) ? Date.parse(x) : NaN;
  const norm = x => String(x || "").trim().toLocaleLowerCase("hu-HU");
  const part = (x, tz) => {
    if (isDate(x)) return x;
    if (x==null||x==="") return "";
    const d = new Date(x);
    if (!Number.isFinite(d.getTime())) return "";
    const p = new Intl.DateTimeFormat("en-CA", {timeZone:tz, year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(d);
    const get = k => p.find(v => v.type === k).value;
    return get("year")+"-"+get("month")+"-"+get("day");
  };
  const shift = (day,n) => new Date(Date.parse(day+"T00:00:00Z")+n*DAY).toISOString().slice(0,10);
  const fmtTime = (x,tz) => Number.isFinite(instant(x)) ? new Intl.DateTimeFormat("hu-HU",{timeZone:tz,hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(x)) : "";
  const eventTime = x => typeof x === "string" ? x : x && (x.dateTime || x.date);
  const intRange = (x,lo,hi,fallback) => {
    const n=Number(x);return x!==null&&x!==""&&typeof x!=="boolean"&&Number.isInteger(n)&&n>=lo&&n<=hi?n:fallback;
  };
  const uniq = (items,prefix,limit) => [...new Set((Array.isArray(items)?items:[]).filter(x=>typeof x==="string"&&x.startsWith(prefix)))].slice(0,limit);
  function configOf(config) {
    return {...defaults,...config,days:DAYS.includes(Number(config.days))?Number(config.days):7,
      calendars:uniq(config.calendars,"calendar.",12),recipients:uniq(config.recipients,"person.",50),
      compact:config.compact!==false,layout:config.layout==="single"?"single":"auto",
      max_items:intRange(config.max_items,1,30,5),max_height:config.max_height===0||config.max_height==="0"?0:intRange(config.max_height,120,900,280),
      appearance:config.appearance==="dark"?"dark":"theme"};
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
  function visibleModel(data,cfg,expanded) {
    // Limit top-level entries only; linked reminders stay with their event.
    // Always retain active unscheduled reminders in the expandable list.
    const all=[...data.rows,...data.unscheduled], limit=expanded?all.length:cfg.max_items;
    const rows=data.rows.slice(0,limit);
    const unscheduled=data.unscheduled.slice(0,Math.max(0,limit-rows.length));
    return {today:rows.filter(r=>r.day===data.today),upcoming:rows.filter(r=>r.day!==data.today),
      unscheduled,hidden:all.length-rows.length-unscheduled.length,total:all.length};
  }
  function reminderColor(t,now) {
    if(t.history) return t.status==="submitted"||t.status==="acknowledged"?"done":"muted";
    if(t.status==="delivering"||t.overdue||t.status==="needs_review"||t.status==="delivery_unknown"||t.status==="delivery_blocked")return "urgent";
    const due=instant(t.kind==="travel"?t.plan?.reminder_at||t.at:t.at);
    return Number.isFinite(due)&&due-now<=15*60000?"urgent":"reminder";
  }
  const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=String(txt);return n;};
  class Agenda extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});this._cfg=configOf({});this._generation=0;this._tasks=[];this._events=[];this._errors=[];this._expanded=false;this._open=new Set();}
    static getStubConfig(){return {...defaults};}
    static getConfigElement(){return document.createElement(EDITOR);}
    setConfig(config){
      this._cfg=configOf(config);this._expanded=false;this._open.clear();this._generation++;this._tasks=[];this._events=[];this._errors=[];this._calendarErrors=[];this._entries=[];this._calendarKey="";this._loading=true;
      this._render();this._refresh(true);
    }
    set hass(hass){
      const changed=!this._hass||this._hass.user?.id!==hass.user?.id||this._hass.user?.is_admin!==hass.user?.is_admin||this._hass.config?.time_zone!==hass.config?.time_zone;
      this._hass=hass;
      if(changed){this._generation++;this._expanded=false;this._open.clear();this._tasks=[];this._events=[];this._errors=[];this._calendarErrors=[];this._entries=[];this._calendarKey="";this._render();this._refresh(true);}
    }
    connectedCallback(){this._render();this._refresh(true);if(!this._timer)this._timer=setInterval(()=>this._refresh(false),30000);}
    disconnectedCallback(){clearInterval(this._timer);this._timer=null;this._generation++;}
    getCardSize(){return this._cfg.max_height?Math.max(2,Math.ceil((this._cfg.max_height+70)/50)):5;}
    getGridOptions(){return {columns:12,min_columns:4,min_rows:2};}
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
    _details(key,summary,content,cls){
      const item=el("details",cls||"item");
      item.dataset.key=key;item.open=this._open.has(key);
      item.append(summary,content);
      item.addEventListener("toggle",()=>{
        if(!item.isConnected)return;
        if(item.open)this._open.add(key);else this._open.delete(key);
      });
      return item;
    }
    _summary(iconName,color,title,meta,time){
      const summary=el("summary","row "+color),icon=el("ha-icon","icon");
      icon.setAttribute("icon",iconName);icon.setAttribute("aria-hidden","true");summary.append(icon);
      const body=el("div","body");body.append(el("div","name",title));
      if(meta)body.append(el("div","meta",meta));summary.append(body);
      if(time)summary.append(el("div","time",time));
      const chevron=el("ha-icon","chevron");chevron.setAttribute("icon","mdi:chevron-down");chevron.setAttribute("aria-hidden","true");summary.append(chevron);
      return summary;
    }
    _reminder(parent,t,tz,child=false,now=Date.now()){
      const time=fmtTime(t.at,tz);
      const meta=[t.recipient_name,STATUS[t.status]||t.status,t.kind==="travel"?"Érkezés":null,t.overdue?"Korábbi időpont":null].filter(Boolean).join(" · ");
      const detail=el("div","detail");
      if(t.kind==="state"&&t.condition)detail.append(el("div","meta",t.condition));
      if(t.kind==="travel"){
        if(t.plan){
          const p=t.plan,departure=fmtTime(p.departure_at,tz),reminder=fmtTime(p.reminder_at,tz);
          detail.append(el("div","plan",[reminder?"Jelzés: "+reminder:null,departure?"Indulás: "+departure:null,Number.isFinite(p.travel_minutes)?p.travel_minutes+" perc Waze":null].filter(Boolean).join(" · ")));
        }else detail.append(el("div","meta",t.history?"Nincs tárolt útvonalterv":"Indulási idő később, Waze alapján"));
        if(t.message&&t.message!=="Indulási emlékeztető.")detail.append(el("div","meta",t.message));
      }
      if(t.at)detail.append(el("div","meta","Időpont: "+new Intl.DateTimeFormat("hu-HU",{timeZone:tz,dateStyle:"medium",timeStyle:"short"}).format(new Date(t.at))));
      if(t.history&&t.closed_at)detail.append(el("div","meta","Lezárva: "+new Intl.DateTimeFormat("hu-HU",{timeZone:tz,dateStyle:"medium",timeStyle:"short"}).format(new Date(t.closed_at))));
      const icon=t.kind==="travel"?"mdi:car-clock":t.kind==="state"?"mdi:bell-cog-outline":"mdi:bell-outline";
      const plan=t.kind==="travel"&&t.plan?fmtTime(t.plan.departure_at,tz):"";
      const summary=this._summary(icon,reminderColor(t,now),t.title,meta+(plan?" · Indulás "+plan:""),child?"":time);
      if(!detail.childNodes.length)detail.append(el("div","meta",t.message||meta));
      parent.append(this._details("r:"+t.id,summary,detail,child?"item child":"item"));
    }
    _calendar(parent,row,tz,index,now){
      const start=row.allDay?"Egész nap":fmtTime(row.at,tz),end=row.allDay?"":fmtTime(row.end,tz);
      const meta=[row.sourceName||row.source,end?"Vége: "+end:"",row.children.length?row.children.length+" emlékeztető":""].filter(Boolean).join(" · ");
      const summary=this._summary("mdi:calendar-outline","calendar",row.title,meta,start);
      const detail=el("div","detail");
      detail.append(el("div","meta",row.allDay?"Egész napos naptáresemény":start+(end?"–"+end:"")));
      if(row.children.length)detail.append(el("div","meta","Kapcsolódó emlékeztetők"));
      const item=this._details("c:"+JSON.stringify([row.source,row.at,row.end,row.title,index]),summary,detail);
      parent.append(item);
      // Linked reminders are visible directly below their event even when
      // the calendar's own details are closed.
      for(const child of row.children)this._reminder(parent,child,tz,true,now);
    }
    _section(rows,today,tz,now){
      const section=el("section","day-section");let last="";
      rows.forEach((row,i)=>{
        if(row.day!==last){
          last=row.day;
          const label=new Intl.DateTimeFormat("hu-HU",{timeZone:"UTC",weekday:"long",month:"long",day:"numeric"}).format(new Date(last+"T12:00:00Z"));
          const heading=el("h3");heading.append(el("span","",last===today?"Ma":label),el("span","day-date",last===today?label:""));section.append(heading);
        }
        if(row.kind==="calendar")this._calendar(section,row,tz,i,now);else this._reminder(section,row,tz,false,now);
      });
      return section;
    }
    _render(){
      if(!this.shadowRoot)return;
      // Preserve scrolling and open details during automatic updates.
      for(const node of this.shadowRoot.querySelectorAll("details[data-key]")){
        if(node.open)this._open.add(node.dataset.key);else this._open.delete(node.dataset.key);
      }
      const scrollTop=this.shadowRoot.querySelector(".content")?.scrollTop||0;
      const tz=this._hass?.config?.time_zone||"UTC",now=Date.now();
      const style=el("style");style.textContent=":host{display:block;min-width:0;container-type:inline-size}\nha-card{overflow:hidden;padding:0;color:var(--primary-text-color);border-radius:var(--ha-card-border-radius,12px);background:var(--ha-card-background,var(--card-background-color));border:var(--ha-card-border-width,1px) solid var(--ha-card-border-color,var(--divider-color));--agenda-calendar:#64a5ed;--agenda-reminder:#e5a025;--agenda-done:#43a047;--agenda-urgent:var(--error-color,#e64a4a);--agenda-header:var(--secondary-background-color,var(--card-background-color));--agenda-line:var(--divider-color)}\nha-card.dark{background:#1c1c1c;color:#eee;border-color:#393939;--agenda-header:#050505;--agenda-line:#383838;--secondary-text-color:#bdbdbd;--primary-text-color:#eee;--primary-color:#a9c8ef}\nheader{display:flex;align-items:center;justify-content:center;gap:6px;min-height:37px;padding:3px 8px;background:var(--agenda-header);border-bottom:1px solid var(--agenda-line)}\nheader .header-icon{color:var(--secondary-text-color);--mdc-icon-size:19px}h2{font-size:16px;line-height:1.2;margin:0;font-weight:650;flex:1;text-align:center;overflow-wrap:anywhere}\nbutton{background:transparent;color:inherit;border:0;border-radius:7px;cursor:pointer;font:inherit;min-height:38px;touch-action:manipulation}\nbutton.refresh{min-width:38px;padding:4px}button:hover,summary:hover{background:rgba(127,127,127,.10)}button:focus-visible,summary:focus-visible{outline:2px solid var(--primary-color);outline-offset:-2px}\n.content{padding:0 7px 4px;overflow:auto;overscroll-behavior:contain;scrollbar-width:thin}\n.agenda-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:0 8px;align-items:start}\n@container (min-width:620px){.agenda-grid.two{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.agenda-grid.two>section+section{border-left:1px solid var(--agenda-line);padding-left:8px}}\n.day-section{min-width:0}h3{display:flex;justify-content:space-between;align-items:center;gap:4px;font-size:12px;font-weight:700;color:var(--secondary-text-color);margin:7px 2px 1px;padding-top:7px;border-top:1px solid var(--agenda-line);text-transform:uppercase}.day-date{font-weight:400;text-transform:none;text-align:right;font-size:11px}\n.agenda-grid>section:first-child>h3:first-child,.agenda-grid:empty+.day-section>h3:first-child{border-top:0;padding-top:0}\n@container (min-width:620px){.agenda-grid.two>section+section>h3:first-child{border-top:0;padding-top:0}}\n.item{border-top:1px solid var(--agenda-line)}.day-section>h3+.item{border-top:0}summary{list-style:none;cursor:pointer;min-height:44px;box-sizing:border-box;touch-action:manipulation}summary::-webkit-details-marker{display:none}\n.row{display:flex;align-items:center;gap:7px;padding:5px 3px;overflow-wrap:anywhere}.icon{color:var(--secondary-text-color);flex:none;--mdc-icon-size:21px}\n.calendar .icon{color:var(--agenda-calendar)}.reminder .icon{color:var(--agenda-reminder)}.done .icon{color:var(--agenda-done)}.urgent .icon,.urgent .time{color:var(--agenda-urgent)}.muted .icon{opacity:.7}\n.body{flex:1;min-width:0}.name{font-size:14px;font-weight:600;line-height:1.25}.meta{font-size:11px;color:var(--secondary-text-color);margin-top:2px;white-space:pre-wrap;overflow-wrap:anywhere}\n.compact .row .name,.compact .row .meta{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}.compact .row .meta{-webkit-line-clamp:1}\n.time{font-size:15px;font-weight:650;white-space:nowrap;flex:none;font-variant-numeric:tabular-nums}.chevron{color:var(--secondary-text-color);flex:none;--mdc-icon-size:15px}.item[open]>.row>.chevron{transform:rotate(180deg)}\n.detail{padding:2px 8px 8px 31px}.detail .meta{font-size:12px}.plan{font-size:12px;color:var(--primary-text-color);overflow-wrap:anywhere}.child{margin:0 0 2px 16px;padding-left:4px;border-left:2px solid var(--agenda-reminder);border-top:0}.child .row{min-height:38px}\n.regular .row{padding:9px 5px}.regular .name{font-size:15px}.regular .meta{font-size:13px}.error{color:var(--agenda-urgent);font-size:12px;padding:6px 3px}.empty{padding:9px 3px;color:var(--secondary-text-color);font-size:13px;text-align:center}\n.footer{display:flex;justify-content:center;border-top:1px solid var(--agenda-line)}.more{font-size:12px;color:var(--secondary-text-color);width:100%;padding:5px}\n@media (max-width:320px){.row{gap:4px}.time{font-size:13px}.name{font-size:13px}}";
      const card=el("ha-card",(this._cfg.compact?"compact":"regular")+(this._cfg.appearance==="dark"?" dark":""));
      const header=el("header"),headIcon=el("ha-icon","header-icon");headIcon.setAttribute("icon","mdi:calendar-clock");headIcon.setAttribute("aria-hidden","true");
      header.append(headIcon,el("h2","",this._cfg.title));
      const refresh=el("button","refresh");refresh.type="button";refresh.title="Frissítés";refresh.setAttribute("aria-label","Naptár és emlékeztetők frissítése");
      const refreshIcon=el("ha-icon");refreshIcon.setAttribute("icon","mdi:refresh");refresh.append(refreshIcon);refresh.onclick=()=>this._refresh(true);header.append(refresh);card.append(header);
      const content=el("div","content");
      if(this._cfg.max_height)content.style.maxHeight=this._cfg.max_height+"px";
      for(const error of this._errors||[])content.append(el("div","error",error));
      if((this._entries||[]).length>1&&!this._cfg.entry_id)for(const e of this._entries)content.append(el("div","meta",e.title+" · "+e.id));
      let display=null;
      if(this._loading)content.append(el("div","empty","Betöltés…"));
      else{
        const data=model(this._tasks,this._events,this._cfg,tz,now);
        display=visibleModel(data,this._cfg,this._expanded);
        const grid=el("div","agenda-grid"+(this._cfg.layout==="auto"&&display.today.length&&display.upcoming.length?" two":""));
        if(display.today.length)grid.append(this._section(display.today,data.today,tz,now));
        if(display.upcoming.length)grid.append(this._section(display.upcoming,data.today,tz,now));
        content.append(grid);
        if(display.unscheduled.length){
          const section=el("section","day-section");section.append(el("h3","","Állapotvezérelt emlékeztetők"));
          for(const row of display.unscheduled)this._reminder(section,row,tz,false,now);content.append(section);
        }
        if(!display.total&&!this._errors.length)content.append(el("div","empty","Nincs megjelenítendő esemény."));
      }
      card.append(content);
      if(display&&(display.hidden||this._expanded&&display.total>this._cfg.max_items)){
        const footer=el("div","footer"),more=el("button","more",this._expanded?"Kevesebb esemény":"További események ("+display.hidden+")");
        more.type="button";more.setAttribute("aria-expanded",String(this._expanded));more.onclick=()=>{this._expanded=!this._expanded;this._render();};footer.append(more);card.append(footer);
      }
      this.shadowRoot.replaceChildren(style,card);content.scrollTop=scrollTop;
      // Keep transient per-item UI state bounded.
      if(this._open.size>1000)this._open.clear();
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
      for(const [key,title,options] of [["layout","Elrendezés",[["auto","Automatikus (1 / 2 oszlop)"],["single","Mindig egy oszlop"]]],["appearance","Megjelenés",[["theme","Home Assistant téma"],["dark","Sötét, fekete fejléc"]]]]){
        const label=el("label","",title),select=el("select");for(const [value,name] of options){const option=el("option","",name);option.value=value;option.selected=this._cfg[key]===value;select.append(option);}select.onchange=()=>this._change(key,select.value);label.append(select);root.append(label);
      }
      for(const [key,title,min,max] of [["max_items","Kezdetben látható események száma",1,30],["max_height","Maximális listamagasság (px; 0 = nincs korlát)",0,900]]){
        const label=el("label","",title),input=el("input");input.type="number";input.min=String(min);input.max=String(max);input.step="1";input.value=String(this._cfg[key]);
        input.onchange=()=>{const n=Number(input.value);if(Number.isInteger(n)&&n>=min&&n<=max&&(key!=="max_height"||n===0||n>=120))this._change(key,n);else input.value=String(this._cfg[key]);};label.append(input);root.append(label);
      }
      for(const [key,prefix,title] of [["calendars","calendar.","Naptárak"],["recipients","person.","Címzettek (üres = mindenki)"]]){
        const field=el("fieldset");field.append(el("legend","",title));const states=this._hass?.states||{};
        const ids=[...new Set([...Object.keys(states).filter(id=>id.startsWith(prefix)),...this._cfg[key]])].sort();
        for(const id of ids){const label=el("label"),box=el("input");box.type="checkbox";box.checked=this._cfg[key].includes(id);box.onchange=()=>{const values=this._cfg[key].filter(x=>x!==id);if(box.checked)values.push(id);this._change(key,values);};label.append(box,document.createTextNode(" "+(states[id]?.attributes?.friendly_name||id)));field.append(label);}root.append(field);
      }
      for(const [key,title] of [["compact","Kompakt megjelenés"],["show_history","Lezárt emlékeztetők"],["show_state","Állapotvezérelt emlékeztetők"],["group_linked","Kapcsolt naptári események csoportosítása"]]){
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
  if(typeof module!=="undefined"&&module.exports)module.exports={model,configOf,part,shift,visibleModel,reminderColor};
})();
