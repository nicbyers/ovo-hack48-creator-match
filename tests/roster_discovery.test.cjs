"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {defaultFilters,filterMatches,availablePlatforms,toggleShortlist,makeStore,storageKey} = require("../frontend/roster-discovery.js");
const creators=[
  {id:"CR-101",name:"Maya Vale",niches:["sustainable lifestyle","home organization"],followers_by_platform:{instagram:200,tiktok:100}},
  {id:"CR-102",name:"Avery Wren",niches:["sustainable lifestyle"],followers_by_platform:{instagram:100}},
  {id:"CR-103",name:"Noah Oak",niches:["fitness"],followers_by_platform:{youtube:500}},
  {id:"CR-104",name:"Sam Lee",niches:["travel"],followers_by_platform:{tiktok:50}}
];
const matches=[
  {creator_id:"CR-101",creator_name:"Maya Vale",status:"eligible",score:95.8},
  {creator_id:"CR-102",creator_name:"Avery Wren",status:"eligible",score:92.2},
  {creator_id:"CR-103",creator_name:"Noah Oak",status:"needs_review",score:null},
  {creator_id:"CR-104",creator_name:"Sam Lee",status:"ineligible",score:null}
];
const creatorMap=new Map(creators.map(c=>[c.id,c]));
const ids=(overrides={},saved=new Set())=>filterMatches(matches,creatorMap,{...defaultFilters(),...overrides},saved).map(m=>m.creator_id);

test("unfiltered view preserves all statuses and server ranking",()=>{
  assert.deepEqual(ids(),matches.map(m=>m.creator_id));
});
test("case-insensitive name, niche, multi-word and creator ID searches",()=>{
  assert.deepEqual(ids({query:"  MAYA VALE  "}),["CR-101"]);
  assert.deepEqual(ids({query:"sustainable"}),["CR-101","CR-102"]);
  assert.deepEqual(ids({query:"maya home"}),["CR-101"]);
  assert.deepEqual(ids({query:"cr-103"}),["CR-103"]);
  assert.deepEqual(ids({query:"not found"}),[]);
});
test("eligibility filters preserve unscored blocked and review matches",()=>{
  assert.deepEqual(ids({status:"eligible"}),["CR-101","CR-102"]);
  assert.deepEqual(ids({status:"ineligible"}),["CR-104"]);
  assert.deepEqual(ids({status:"needs_review"}),["CR-103"]);
});
test("platform options derive from profiles and filter their available platform",()=>{
  assert.deepEqual(availablePlatforms(creators),["instagram","tiktok","youtube"]);
  assert.deepEqual(ids({platform:"tiktok"}),["CR-101","CR-104"]);
  assert.deepEqual(ids({platform:"youtube"}),["CR-103"]);
});
test("score floor excludes null values and keeps exact threshold",()=>{
  assert.deepEqual(ids({minScore:92.2}),["CR-101","CR-102"]);
  assert.deepEqual(ids({minScore:93}),["CR-101"]);
  assert.deepEqual(ids({status:"ineligible",minScore:1}),[]);
  assert.deepEqual(ids({minScore:100}),[]);
});
test("combined filters and shortlisted-only do not alter rankings or mutate results",()=>{
  const before=JSON.stringify(matches);
  assert.deepEqual(ids({query:"sustainable",status:"eligible",platform:"instagram",minScore:90,shortlistedOnly:true},new Set(["CR-102","CR-104"])),["CR-102"]);
  assert.deepEqual(ids({shortlistedOnly:true},new Set(["CR-102","CR-101"])),["CR-101","CR-102"]);
  assert.equal(JSON.stringify(matches),before);
});
test("shortlist can add eligible creators and remove saved ones but not add blocked or review",()=>{
  const original=new Set();
  const saved=toggleShortlist(original,matches[0]);
  assert.deepEqual([...saved],["CR-101"]);
  assert.equal(original.size,0);
  assert.equal(toggleShortlist(saved,matches[2]).size,1);
  assert.equal(toggleShortlist(saved,matches[3]).size,1);
  assert.equal(toggleShortlist(saved,matches[0]).size,0);
  assert.equal(toggleShortlist(new Set(["CR-104"]),matches[3]).size,0);
});
test("storage persists IDs across fresh instances and isolates preset/custom campaigns",()=>{
  const map=new Map();
  const storage={getItem:key=>map.get(key)??null,setItem:(key,val)=>map.set(key,val)};
  const one=makeStore(()=>storage);
  assert.deepEqual([...one.read("CP-101")],[]);
  assert.equal(one.write("CP-101",new Set(["CR-101","CR-102"])),true);
  one.write("CUSTOM-abc",new Set(["CR-104"]));
  const two=makeStore(()=>storage);
  assert.deepEqual([...two.read("CP-101")],["CR-101","CR-102"]);
  assert.deepEqual([...two.read("CUSTOM-abc")],["CR-104"]);
  assert.deepEqual([...two.read("CP-102")],[]);
  assert.notEqual(storageKey("CP-101"),storageKey("CUSTOM-abc"));
  two.write("CP-101",new Set());
  assert.equal(one.read("CP-101").size,0);
});
test("unavailable or corrupt storage falls back to session-only without throwing",()=>{
  const unavailable=makeStore(()=>{throw Error("disabled");});
  assert.equal(unavailable.read("CP-101").size,0);
  assert.equal(unavailable.persistent,false);
  assert.equal(unavailable.write("CP-101",new Set(["CR-101"])),false);
  assert.deepEqual([...unavailable.read("CP-101")],["CR-101"]);
  const corrupt=makeStore(()=>({getItem:()=>"{broken"}));
  assert.equal(corrupt.read("CP-101").size,0);
  assert.equal(corrupt.persistent,false);
});

test("roster UI wiring responds to input, stars, campaign switching and reload in a DOM stub",()=>{
  const fs=require("node:fs");
  const vm=require("node:vm");
  const script=fs.readFileSync(require.resolve("../frontend/roster-discovery.js"),"utf8");
  class Node {
    constructor(){this.children=[];this.attributes={};this.listeners={};this.value="";this.textContent="";this.checked=false;}
    append(...nodes){this.children.push(...nodes);}
    replaceChildren(...nodes){this.children=nodes;}
    setAttribute(k,v){this.attributes[k]=v;}
    addEventListener(name,handler){this.listeners[name]=handler;}
    click(){if(!this.disabled)this.onclick?.();}
    fire(name,changes){Object.assign(this,changes);this.listeners[name]?.({target:this});}
    focus(){}
  }
  const storageMap=new Map();
  const storage={getItem:key=>storageMap.get(key)??null,setItem:(key,val)=>storageMap.set(key,val)};
  function loadUI(){
    const elements=new Map();
    const get=id=>{if(!elements.has(id))elements.set(id,new Node());return elements.get(id);};
    const window={localStorage:storage,addEventListener(){}};
    vm.runInNewContext(script,{window,document:{getElementById:get,createElement:()=>new Node()}});
    let campaignId="CP-101", selectedId=null;
    function render(){
      window.MatchroomRoster.render({campaignId,selectedId,matches,creators,onSelect:match=>{selectedId=match.creator_id;render();}});
    }
    return {get,render,window,switchTo:id=>{campaignId=id;selectedId=null;window.MatchroomRoster.startLoading();render();},selected:()=>selectedId};
  }
  const ui=loadUI(), get=ui.get;
  assert.equal(get("roster-search").disabled,true);
  ui.render();
  assert.equal(get("roster").children.length,4);
  assert.equal(get("roster-search").disabled,false);
  get("roster-search").fire("input",{value:"maya"});
  assert.equal(get("roster").children.length,1);
  assert.equal(get("roster-count").textContent,"1 of 4");
  get("roster").children[0].children[1].click();
  assert.equal(get("roster-shortlist-count").textContent,"1");
  get("roster").children[0].children[0].click();
  assert.equal(ui.selected(),"CR-101");
  get("roster-reset").fire("click",{});
  assert.equal(get("roster").children.length,4);
  assert.equal(get("roster").children[3].children[1].disabled,true);
  get("roster-shortlisted").fire("change",{checked:true});
  assert.equal(get("roster").children.length,1);
  ui.switchTo("CUSTOM-abc");
  assert.equal(get("roster-shortlist-count").textContent,"0");
  assert.equal(get("roster").children.length,4);
  ui.switchTo("CP-101");
  assert.equal(get("roster-shortlist-count").textContent,"1");
  const refresh=loadUI();
  refresh.render();
  assert.equal(refresh.get("roster-shortlist-count").textContent,"1");
  refresh.get("roster-shortlisted").fire("change",{checked:true});
  const starred=refresh.get("roster").children[0].children[1];
  assert.equal(starred.attributes["aria-pressed"],"true");
  starred.click();
  assert.equal(refresh.get("roster-shortlist-count").textContent,"0");
  assert.match(refresh.get("roster").children[0].children[0].textContent,/No shortlisted creators/);
});
