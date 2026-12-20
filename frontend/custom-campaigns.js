/* Additive Matchroom campaign editor. Uses the existing app.js state and selectCampaign. */
"use strict";
(() => {
  const picker = document.getElementById("campaign");
  const button = document.createElement("button");
  button.id = "new-campaign"; button.className = "secondary";
  button.type = "button"; button.textContent = "+ New campaign";
  picker.parentElement.append(button);
  const dialog = document.createElement("dialog");
  dialog.className = "campaign-dialog";
  dialog.setAttribute("aria-labelledby", "cc-title");
  dialog.innerHTML = `
    <form id="cc-form">
      <header class="cc-header"><div><h2 id="cc-title">Create campaign</h2><p class="muted">Define the brief and constraints for your creator search.</p></div><button type="button" id="cc-close" class="secondary" aria-label="Close campaign form">Close</button></header>
      <div class="cc-body">
        <p class="cc-hint">Terms start from the active campaign. Review every field before saving. New campaigns use the current creator catalog.</p>
        <div class="cc-grid">
          <label>Campaign name<input name="campaign_name" required maxlength="120" placeholder="Spring product launch"></label>
          <label>Brand name<input name="brand_name" required maxlength="120" placeholder="Brand or client"></label>
          <label>Brand category<select name="brand_category" required></select></label>
          <label>Campaign objective<textarea name="objective" required maxlength="2000" rows="2" placeholder="What should the partnership achieve?"></textarea></label>
        </div>
        <fieldset><legend>Target creator niches</legend><div id="cc-niches" class="cc-checks"></div></fieldset>
        <fieldset><legend>Audience regions</legend><div id="cc-countries" class="cc-checks cc-regions"></div></fieldset>
        <fieldset><legend>Required deliverables</legend><div id="cc-deliverables"></div><button type="button" id="cc-add" class="secondary">+ Add deliverable</button></fieldset>
        <fieldset><legend>Compensation (USD)</legend>
          <div class="cc-grid cc-three">
            <label>Total campaign budget<input name="total_campaign_budget_usd" type="number" required min="0" max="100000000" step="1"></label>
            <label>Initial creator offer<input name="creator_offer_usd" type="number" required min="0" max="100000000" step="1"></label>
            <label>Maximum creator fee<input name="creator_fee_cap_usd" type="number" required min="0" max="100000000" step="1"></label>
          </div><p class="muted">Offer ≤ per-creator cap ≤ total budget. Matching evaluates individual creators, not a multi-creator allocation.</p>
        </fieldset>
        <fieldset><legend>Timeline and rights</legend>
          <div class="cc-grid">
            <label>Start date<input type="date" name="start_date" required></label>
            <label>Delivery deadline<input type="date" name="due_date" required></label>
          </div>
          <div class="cc-grid cc-three">
            <label>Organic usage (days)<input name="organic_usage_days" type="number" min="0" max="3650" step="1" required></label>
            <label>Paid usage (days)<input name="paid_usage_days" type="number" min="0" max="3650" step="1" required></label>
            <label>Exclusivity (days)<input name="exclusivity_days" type="number" min="0" max="3650" step="1" required></label>
          </div>
        </fieldset>
        <p id="cc-error" class="error" role="alert" hidden></p>
      </div>
      <div class="cc-footer"><span class="muted">Saved locally. No messages are sent.</span><button type="submit" id="cc-submit" class="primary">Create &amp; match creators</button></div>
    </form>`;
  document.body.append(dialog);
  const form = dialog.querySelector("form");
  const byId = id => dialog.querySelector("#"+id);
  const field = name => form.elements.namedItem(name);
  const submit = byId("cc-submit");
  const deliverables = byId("cc-deliverables");
  let options = null, saving = false, opening = false;
  function fail(msg=""){const e=byId("cc-error");e.textContent=msg;e.hidden=!msg;if(msg)e.scrollIntoView({block:"nearest"});}
  function fillSelect(select, values, selected) {
    select.replaceChildren();
    for (const v of values) {
      const opt=document.createElement("option");opt.value=v;opt.textContent=v;select.append(opt);
    }
    if(values.includes(selected))select.value=selected;
  }
  function fillChecks(id, name, values, selected) {
    const holder=byId(id);holder.replaceChildren();
    values.forEach(v => {
      const label=document.createElement("label"), check=document.createElement("input");
      check.type="checkbox";check.name=name;check.value=v;check.checked=(selected||[]).includes(v);
      label.append(check, document.createTextNode(v));holder.append(label);
    });
  }
  function addDeliverable(initial={}) {
    if(deliverables.children.length>=20)return;
    const row=document.createElement("div");row.className="cc-deliverable";
    row.innerHTML='<label>Platform<select class="cc-platform" required></select></label><label>Format<select class="cc-format" required></select></label><label>Quantity<input class="cc-qty" type="number" min="1" max="100" step="1" required></label><button type="button" class="secondary cc-remove">Remove</button>';
    const platform=row.querySelector(".cc-platform"), format=row.querySelector(".cc-format");
    fillSelect(platform,Object.keys(options.formats),initial.platform);
    const formatForPlatform=selected=>fillSelect(format,options.formats[platform.value]||[],selected);
    formatForPlatform(initial.content_format);platform.onchange=()=>formatForPlatform();
    row.querySelector(".cc-qty").value=initial.quantity??1;
    row.querySelector(".cc-remove").onclick=()=>{if(deliverables.children.length>1)row.remove();else fail("At least one deliverable is required.");};
    deliverables.append(row);
  }
  function checked(name){return Array.from(form.querySelectorAll('input[name="'+name+'"]:checked'),el=>el.value);}
  button.onclick=async()=>{
    if(opening||saving)return;
    if(!state.campaign){setError("global-error","Wait for the campaign catalog to finish loading.");return;}
    opening=true;button.disabled=true;
    try{
      options=await api("/api/campaign-options");
      if(!options.categories.length||!options.niches.length||!options.countries.length||!Object.keys(options.formats).length)throw new Error("The active catalog has insufficient creator and campaign data.");
      const active=state.campaign;
      form.reset();fail();
      fillSelect(field("brand_category"),options.categories,active.brand_category);
      fillChecks("cc-niches","target_niches",options.niches,active.target_niches);
      fillChecks("cc-countries","target_countries",options.countries,active.target_countries);
      deliverables.replaceChildren();
      for(const d of active.deliverables||[])addDeliverable(d);
      if(!deliverables.children.length)addDeliverable();
      for(const name of ["total_campaign_budget_usd","creator_offer_usd","creator_fee_cap_usd","start_date","due_date","organic_usage_days","paid_usage_days","exclusivity_days"])field(name).value=active[name]??(name.endsWith("_days")?0:"");
      dialog.showModal();
      field("campaign_name").focus();
    }catch(e){setError("global-error",e.message);}
    finally{opening=false;button.disabled=false;}
  };
  byId("cc-add").onclick=()=>addDeliverable();
  byId("cc-close").onclick=()=>{if(!saving)dialog.close();};
  dialog.addEventListener("cancel", e=>{if(saving)e.preventDefault();});
  form.onsubmit=async e=>{
    e.preventDefault();if(saving)return;fail();
    const payload={};
    for(const name of ["campaign_name","brand_name","brand_category","objective","start_date","due_date"])payload[name]=field(name).value.trim();
    for(const name of ["total_campaign_budget_usd","creator_offer_usd","creator_fee_cap_usd","organic_usage_days","paid_usage_days","exclusivity_days"])payload[name]=Number(field(name).value);
    payload.target_niches=checked("target_niches");payload.target_countries=checked("target_countries");
    payload.deliverables=Array.from(deliverables.children, row=>({platform:row.querySelector(".cc-platform").value,content_format:row.querySelector(".cc-format").value,quantity:Number(row.querySelector(".cc-qty").value)}));
    if(!payload.target_niches.length||!payload.target_countries.length){fail("Choose at least one niche and audience region.");return;}
    if(payload.start_date>payload.due_date){fail("Deadline must be on or after the start date.");return;}
    if(payload.creator_offer_usd>payload.creator_fee_cap_usd||payload.creator_fee_cap_usd>payload.total_campaign_budget_usd){fail("Offer must be at or below the fee cap, and the cap at or below the total budget.");return;}
    saving=true;submit.disabled=true;byId("cc-close").disabled=true;submit.textContent="Creating campaign…";
    try{
      const response=await fetch("/api/campaigns",{method:"POST",headers:{"Content-Type":"application/json","Accept":"application/json"},body:JSON.stringify(payload)});
      const result=await response.json();
      if(!response.ok){
        const detail=result.detail;
        throw new Error(typeof detail==="string"?detail:Array.isArray(detail)?detail.map(d=>d.msg).join("; "):"Request failed ("+response.status+").");
      }
      state.campaigns.push(result);
      const opt=document.createElement("option");opt.value=result.id;opt.textContent=result.campaign_name+" · "+result.brand_name+" (Custom)";picker.append(opt);
      picker.value=result.id;
      dialog.close();
      await selectCampaign(result.id);
    }catch(err){fail(err.message||"Could not save the campaign.");}
    finally{saving=false;submit.disabled=false;byId("cc-close").disabled=false;submit.textContent="Create & match creators";}
  };
})();
