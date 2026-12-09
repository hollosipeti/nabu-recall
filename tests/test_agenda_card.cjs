const test=require("node:test");
const assert=require("node:assert/strict");
global.HTMLElement=class {};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const {model,configOf,part,shift}=require("../custom_components/nabu_recall/frontend/agenda-card.js");
const tz="Europe/Budapest", now=Date.parse("2026-12-09T10:00:00Z");
const base={id:"r",kind:"travel",at:"2026-12-09T14:00:00Z",destination:"Station",message:"Reminder",status:"pending",recipient:"person.test"};
const event={source:"calendar.test",sourceName:"Test",summary:"Meeting",start:{dateTime:"2026-12-09T15:00:00+01:00"},end:{dateTime:"2026-12-09T16:00:00+01:00"}};
const cfg=configOf({days:7});
test("same time independent events stay separate",()=>assert.equal(model([base],[event],cfg,tz,now).rows.length,2));
test("explicit unambiguous linked event groups exactly once",()=>{
  const reminder={...base,calendar:{entity_id:"calendar.test",title:"Meeting",day:"2026-12-09"}};
  const rows=model([reminder],[event],cfg,tz,now).rows;
  assert.equal(rows.length,1);assert.equal(rows[0].children[0].id,"r");
  assert.equal(model([reminder],[event,event],cfg,tz,now).rows.length,3);
  assert.equal(model([{...reminder,at:"2026-12-09T13:00:00Z"}],[event],cfg,tz,now).rows.length,2);
});
test("all day ordering and timezone date boundaries",()=>{
  const all={source:"calendar.test",summary:"Holiday",start:{date:"2026-12-09"},end:{date:"2026-12-10"}};
  const rows=model([base],[event,all],cfg,tz,now).rows;
  assert.equal(rows[0].title,"Holiday");
  assert.equal(part("2026-12-09T23:30:00Z",tz),"2026-12-10");
  assert.equal(shift("2026-12-31",1),"2027-01-01");
});
test("recipient, history and state filters",()=>{
  const state={...base,id:"s",kind:"state",at:null,condition:"Lamp",message:"State"};
  const closed={...base,id:"c",history:true,status:"submitted"};
  assert.equal(model([base,state,closed],[],cfg,tz,now).rows.length,1);
  assert.equal(model([base,state,closed],[],cfg,tz,now).unscheduled.length,1);
  assert.equal(model([base,state,closed],[],configOf({show_history:true,show_state:false}),tz,now).rows.length,2);
  assert.equal(model([base],[],configOf({recipients:["person.other"]}),tz,now).rows.length,0);
});
test("past active tasks remain visible; old closed tasks do not",()=>{
  const past={...base,at:"2026-12-08T12:00:00Z"};
  const rows=model([past,{...past,history:true}],[],configOf({show_history:true}),tz,now).rows;
  assert.equal(rows.length,1);assert.equal(rows[0].overdue,true);
});
