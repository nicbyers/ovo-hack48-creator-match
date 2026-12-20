"use strict";
const $ = (id) => document.getElementById(id);
const money = (n) => n == null || !Number.isFinite(Number(n)) ? "—" : Number(n).toLocaleString("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0});
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const label = (v) => String(v ?? "unknown").replace(/_/g," ").replace(/^./,c=>c.toUpperCase());
const known = new Set(["eligible","ineligible","needs_review","acceptance","rejection","counteroffer","question","within_cap","above_cap","not_applicable"]);
const tag = (v) => '<span class="tag '+ (known.has(v) ? v : "neutral") +'">'+esc(label(v))+'</span>';
const initials = n => String(n ?? "?").split(/\s+/).filter(Boolean).slice(0,2).map(s=>s[0]).join("").toUpperCase();
const datum = (k,v) => '<div class="datum"><span>'+esc(k)+'</span><strong>'+esc(v)+'</strong></div>';
const list = (items) => (Array.isArray(items) && items.length) ? '<ul class="note-list">'+items.map(v=>'<li>'+esc(v)+'</li>').join("")+'</ul>' : "";
const state = {campaigns:[],creators:[],campaign:null,matchData:null,selected:null,details:new Map(),version:0,campaignRequest:0,busyOutreach:false,busyReply:false};
function setError(id,message=""){const el=$(id);el.textContent=message;el.hidden=!message;}
function setConnection(ok){const el=$("connection");el.className="connection "+(ok?"online":"offline");el.innerHTML="<i></i>"+(ok?"API connected":"API unavailable");}
async function api(path,options={}){
  const resp = await fetch(path,{...options,headers:{"Accept":"application/json",...(options.body?{"Content-Type":"application/json"}:{}),...options.headers}});
  let body;try{body=await resp.json();}catch{throw new Error("The server returned an unreadable response.");}
  if(!resp.ok) throw new Error(typeof body?.detail==="string"?body.detail:"Request failed ("+resp.status+").");
  return body;
}
function dealPath(action){return "/api/campaigns/"+encodeURIComponent(state.campaign.id)+"/creators/"+encodeURIComponent(state.selected.creator_id)+"/"+action;}
function currentKey(){return state.campaign?.id+"|"+state.selected?.creator_id;}
function currentDeal(){if(!state.selected)return null;const k=currentKey();if(!state.details.has(k))state.details.set(k,{message:"",outreach:null,reply:null});return state.details.get(k);}
function tab(which){for(const name of ["outreach","reply"]){$(name+"-pane").hidden=name!==which;$(name+"-tab").classList.toggle("active",name===which);$(name+"-tab").setAttribute("aria-pressed",String(name===which));}}
function updateButtons(){
  const eligible=state.selected?.status==="eligible";
  $("generate-outreach").disabled=!eligible||state.busyOutreach;
  $("generate-outreach").textContent=state.busyOutreach?"Generating draft…":"Generate outreach draft";
  $("message").disabled=!eligible||state.busyReply;
  $("analyze-reply").disabled=!eligible||state.busyReply||!$("message").value.trim();
  $("analyze-reply").textContent=state.busyReply?"Analyzing reply…":"Analyze reply";
  document.querySelectorAll("#samples button").forEach(b=>b.disabled=!eligible||state.busyReply);
}
function renderOverview(){
  const c=state.campaign,d=state.matchData;if(!c||!d){$("campaign-overview").innerHTML='<p class="muted">No campaign results available.</p>';return;}
  const metrics=[["Creators",d.total_creators],["Eligible",d.eligible_count],["Blocked",d.ineligible_count],["Needs review",d.needs_review_count]];
  const terms=(c.deliverables||[]).map(x=>x.quantity+" × "+x.platform+" "+x.content_format).join(" · ");
  $("campaign-overview").innerHTML='<div class="campaign-info"><div class="brand-name">'+esc(d.brand_name||c.brand_name)+'</div><h2>'+esc(d.campaign_name||c.campaign_name)+'</h2><p class="muted">'+esc(terms||c.objective||"")+'</p></div><div class="metrics">'+metrics.map(([k,v])=>'<div class="metric"><strong>'+esc(v??"—")+'</strong><span>'+esc(k)+'</span></div>').join("")+'</div>';
}
function getCreator(id){return state.creators.find(c=>c.id===id)||{};}
function renderRoster(){
  const matches=state.matchData?.matches||[];
  $("roster-count").textContent=matches.length+" creators";
  $("roster").replaceChildren();
  matches.forEach((m,i)=>{
    const c=getCreator(m.creator_id),b=document.createElement("button");
    b.type="button";b.className="creator-card"+(state.selected?.creator_id===m.creator_id?" selected":"");
    b.setAttribute("aria-pressed",String(state.selected?.creator_id===m.creator_id));
    b.innerHTML='<span class="avatar tone-'+(i%4)+'">'+esc(initials(m.creator_name))+'</span><span><span class="creator-name">'+esc(m.creator_name)+'</span><div class="creator-meta">'+esc((c.niches||[]).join(" · ")||m.creator_id)+'</div>'+tag(m.status)+'</span><span class="creator-score">'+esc(m.score==null?"—":Number(m.score).toFixed(1))+'<small>Fit score</small></span>';
    b.onclick=()=>selectCreator(m);$("roster").append(b);
  });
}
function renderDetail(){
  const m=state.selected;if(!m){$("creator-detail").className="panel-body empty";$("creator-detail").textContent="Select a creator to inspect their match.";return;}
  const c=getCreator(m.creator_id),idx=(state.matchData?.matches||[]).findIndex(x=>x.creator_id===m.creator_id);
  $("creator-detail").className="panel-body";
  const bars=Object.entries(m.score_breakdown||{}).map(([k,v])=>{const n=Number(v);return '<div class="bar-row"><span>'+esc(label(k))+'</span><div class="bar-track"><div class="bar-fill" style="width:'+Math.max(0,Math.min(100,Number.isFinite(n)?n:0))+'%"></div></div><span class="bar-val">'+esc(v??"—")+'</span></div>';}).join("");
  const blockers=(m.blockers||[]),reviews=(m.review_reasons||[]);
  $("creator-detail").innerHTML='<div class="profile-top"><div class="avatar tone-'+Math.max(0,idx%4)+'">'+esc(initials(m.creator_name))+'</div><div><h3>'+esc(m.creator_name)+'</h3><p>'+esc((c.niches||[]).join(" · ")||m.creator_id)+'</p>'+tag(m.status)+'</div></div>'+(c.bio?'<p class="profile-text">'+esc(c.bio)+'</p>':'')+'<div class="score-card"><div><h3>Weighted match score</h3><p class="muted">Heuristic fit, not a probability</p></div><div><strong>'+esc(m.score==null?"—":Number(m.score).toFixed(1))+'</strong><small>/100</small></div></div>'+(bars?'<div class="section-title">Score breakdown</div>'+bars:'')+'<div class="detail-pairs">'+datum("Estimated base fee",money(m.estimated_base_fee_usd))+datum("Campaign offer",money(state.campaign.creator_offer_usd))+datum("Engagement",c.engagement_rate_pct==null?"—":c.engagement_rate_pct+"%")+datum("Reliability",c.reliability_pct==null?"—":c.reliability_pct+"%")+'</div>'+(blockers.length?'<div class="notes-box danger"><strong>Eligibility blockers</strong>'+list(blockers)+'</div>':'')+(reviews.length?'<div class="notes-box"><strong>Needs manager review</strong>'+list(reviews)+'</div>':'')+(m.notes?.length?'<div class="section-title">Match notes</div>'+list(m.notes):'');
}
function sampleButtons(){
  const c=state.campaign; if(!c){$("samples").replaceChildren();return;}
  const offer=Number(c.creator_offer_usd),cap=Number(c.creator_fee_cap_usd);
  const samples=[["Accept","I accept the current offer and all of the proposed campaign terms. Happy to move forward!"],["Counter · within cap",Number.isFinite(cap)&&cap>offer?"I'd love to participate, but I would need "+money(Math.round((offer+cap)/2))+" total instead.":"I'd love to participate, but I would need a higher fee."],["Counter · above cap",Number.isFinite(cap)&&cap>0?"I can do the campaign for a total fee of "+money(cap+1000)+".":"I can do the campaign for $12,000 total."],["Question","Could you clarify whether paid usage includes running ads from my own account?"],["Decline","Thank you for considering me, but I have to pass on this campaign."]];
  $("samples").replaceChildren();
  samples.forEach(([name,message])=>{const b=document.createElement("button");b.type="button";b.textContent=name;b.onclick=()=>{$("message").value=message;currentDeal().message=message;currentDeal().reply=null;renderReply();setError("reply-error");updateButtons();};$("samples").append(b);});
}
function copyButton(container,text){
  const b=document.createElement("button");b.type="button";b.className="secondary";b.textContent="Copy draft";
  b.onclick=async()=>{try{await navigator.clipboard.writeText(text);b.textContent="Copied";}catch{b.textContent="Select text to copy";}};container.append(b);
}
function renderOutreach(){
  const deal=currentDeal(),r=deal?.outreach,el=$("outreach-result");el.replaceChildren();
  if(state.selected&&state.selected.status!=="eligible"){el.innerHTML='<div class="notes-box danger">Outreach is unavailable until the eligibility issues are resolved.</div>';return;}
  if(!r)return;
  el.innerHTML='<div class="result-card"><div class="result-header"><div><h3>'+esc(r.subject)+'</h3><p>Proposed compensation: '+esc(money(r.proposed_compensation_usd))+'</p></div>'+tag("needs_review")+'</div><div class="draft-text">'+esc(r.draft)+'</div><div class="approval"><span>Draft only · approval required</span><div id="copy-outreach"></div></div>'+(r.manager_notes?.length?'<div class="section-title">Manager notes</div>'+list(r.manager_notes):'')+'</div>';
  copyButton($("copy-outreach"),r.draft||"");
}
function renderReply(){
  const r=currentDeal()?.reply,el=$("reply-result");el.replaceChildren();if(!r)return;
  const c=r.classification||{},evidence=(c.evidence||[]).map(v=>'<div class="evidence">“'+esc(v)+'”</div>').join("");
  const signedMoney=n=>n==null?"—":(n>0?"+":"")+money(n);
  el.innerHTML='<div class="result-card"><div class="result-header"><div><h3>Intent classification</h3><p>Deal signal: '+esc(label(c.deal_status))+'</p></div>'+tag(c.intent)+'</div>'+((c.validation_status!=="valid")?'<div class="notes-box danger"><strong>Manual review required</strong><p>'+esc(c.review_reason||"The prediction did not pass validation.")+'</p></div>':'')+(evidence?'<div class="section-title">Evidence from creator</div>'+evidence:'')+'<div class="section-title">Internal fee review</div><div class="fee-pairs">'+datum("Current offer",money(r.current_offer_usd))+datum("Internal cap",money(r.internal_fee_cap_usd))+datum("Requested total",money(r.requested_fee_usd))+datum("Requested change",signedMoney(r.requested_increase_usd))+'</div>'+tag(r.fee_assessment)+(r.fee_evidence?'<div class="evidence">“'+esc(r.fee_evidence)+'”</div>':'')+'<div class="section-title">Recommended next action</div><p class="next-action">'+esc(r.recommended_action||c.recommended_action||"Review manually.")+'</p><div class="section-title">Draft reply</div><div class="draft-text">'+esc(r.draft_reply||"No draft available.")+'</div><div class="approval"><span>Draft only · approval required</span><div id="copy-reply"></div></div><p class="model-note">Classifier: '+esc(c.model_id||"Unavailable")+' · Output validation: '+esc(label(c.validation_status))+'</p></div>';
  if(r.draft_reply)copyButton($("copy-reply"),r.draft_reply);
}
function selectCreator(m){
  state.selected=m;state.version++;state.busyOutreach=false;state.busyReply=false;
  $("deal-subtitle").textContent=m.creator_name+" · "+m.creator_id;
  $("message").value=currentDeal().message;
  setError("outreach-error");setError("reply-error");
  renderRoster();renderDetail();sampleButtons();renderOutreach();renderReply();updateButtons();tab("outreach");
}
async function selectCampaign(id){
  const req=++state.campaignRequest;state.version++;state.selected=null;state.busyOutreach=state.busyReply=false;
  state.campaign=state.campaigns.find(c=>c.id===id);state.matchData=null;
  $("campaign").disabled=true;$("roster").textContent="Loading matches…";$("roster-count").textContent="";$("campaign-overview").innerHTML='<p class="muted">Loading campaign matches…</p>';
  $("deal-subtitle").textContent="Select a creator";$("message").value="";$("samples").replaceChildren();setError("global-error");setError("outreach-error");setError("reply-error");renderDetail();renderOutreach();renderReply();updateButtons();
  try{
    const data=await api("/api/campaigns/"+encodeURIComponent(id)+"/matches");
    if(req!==state.campaignRequest)return;
    state.matchData=data;renderOverview();renderRoster();
    const next=(data.matches||[]).find(m=>m.status==="eligible")||data.matches?.[0];
    if(next)selectCreator(next);
    else $("roster").textContent="No creators found.";
  }catch(e){if(req===state.campaignRequest){setError("global-error",e.message);$("roster").textContent="Unable to load matches.";renderOverview();}}
  finally{if(req===state.campaignRequest)$("campaign").disabled=false;}
}
$("outreach-tab").onclick=()=>tab("outreach");$("reply-tab").onclick=()=>tab("reply");
$("campaign").onchange=e=>selectCampaign(e.target.value);
$("message").oninput=()=>{const d=currentDeal();if(d){d.message=$("message").value;d.reply=null;renderReply();setError("reply-error");}updateButtons();};
$("generate-outreach").onclick=async()=>{
  if($("generate-outreach").disabled)return;
  const version=state.version,d=currentDeal(),path=dealPath("outreach");state.busyOutreach=true;updateButtons();setError("outreach-error");
  try{const result=await api(path,{method:"POST"});if(version===state.version){d.outreach=result;renderOutreach();}}
  catch(e){if(version===state.version)setError("outreach-error",e.message);}
  finally{if(version===state.version){state.busyOutreach=false;updateButtons();}}
};
$("analyze-reply").onclick=async()=>{
  if($("analyze-reply").disabled)return;
  const version=state.version,d=currentDeal(),path=dealPath("reply"),message=$("message").value.trim();
  d.message=$("message").value;d.reply=null;renderReply();state.busyReply=true;updateButtons();setError("reply-error");
  try{const result=await api(path,{method:"POST",body:JSON.stringify({message})});if(version===state.version){d.reply=result;renderReply();}}
  catch(e){if(version===state.version)setError("reply-error",e.message);}
  finally{if(version===state.version){state.busyReply=false;updateButtons();}}
};
async function init(){
  try{
    await api("/api/health");setConnection(true);
    const [campaigns,creators]=await Promise.all([api("/api/campaigns"),api("/api/creators")]);
    state.campaigns=campaigns;state.creators=creators;
    $("campaign").replaceChildren();
    campaigns.forEach(c=>{const opt=document.createElement("option");opt.value=c.id;opt.textContent=c.campaign_name+" · "+c.brand_name;$("campaign").append(opt);});
    if(!campaigns.length){setError("global-error","No campaigns are available.");renderOverview();return;}
    await selectCampaign(campaigns[0].id);
  }catch(e){setConnection(false);setError("global-error","Unable to connect to the backend. "+e.message);$("campaign-overview").textContent="Start the API and refresh this page.";}
}
init();
