/* Matchroom creator discovery. Presentation-only filters; no changes to match decisions. */
"use strict";
(function(root) {
  const normalize = value => String(value ?? "").trim().toLowerCase();
  const platformNames = {instagram:"Instagram",tiktok:"TikTok",youtube:"YouTube"};
  const statusNames = {eligible:"Eligible",ineligible:"Blocked",needs_review:"Needs review"};
  const defaultFilters = () => ({query:"",status:"",platform:"",minScore:0,shortlistedOnly:false});
  const platformKeys = creator => Object.keys(creator?.followers_by_platform || {});
  const availablePlatforms = creators => [...new Set(creators.flatMap(platformKeys))].sort();
  const storageKey = campaignId => "matchroom.roster.shortlist.v1:" + encodeURIComponent(campaignId);
  function filterMatches(matches, creatorMap, filters, shortlisted) {
    const tokens = normalize(filters.query).split(/\s+/).filter(Boolean);
    const minimum = Number(filters.minScore) || 0;
    return matches.filter(match => {
      const creator = creatorMap.get(match.creator_id);
      const haystack = normalize([match.creator_name, match.creator_id, creator?.name, ...(creator?.niches || [])].join(" "));
      if (!tokens.every(token => haystack.includes(token))) return false;
      if (filters.status && match.status !== filters.status) return false;
      if (filters.platform && !platformKeys(creator).includes(filters.platform)) return false;
      // With a score floor, unscored blocked/review cases do not count as scored matches.
      if (minimum > 0 && (match.score == null || !Number.isFinite(Number(match.score)) || Number(match.score) < minimum)) return false;
      return !filters.shortlistedOnly || shortlisted.has(match.creator_id);
    });
  }
  function toggleShortlist(ids, match) {
    const next = new Set(ids);
    if (next.has(match.creator_id)) next.delete(match.creator_id);
    else if (match.status === "eligible") next.add(match.creator_id);
    return next;
  }
  function makeStore(getStorage) {
    const memory = new Map();
    let failed = false;
    return {
      get persistent(){return !failed;},
      read(campaignId) {
        const key = storageKey(campaignId);
        if (!failed) {
          try {
            const raw = getStorage().getItem(key);
            const decoded = raw === null ? [] : JSON.parse(raw);
            if (!Array.isArray(decoded) || decoded.some(id => typeof id !== "string")) throw new Error("Invalid shortlist");
            memory.set(key,new Set(decoded));
          } catch { failed = true; }
        }
        return new Set(memory.get(key) || []);
      },
      write(campaignId, ids) {
        const key = storageKey(campaignId);
        memory.set(key,new Set(ids));
        if (!failed) {
          try { getStorage().setItem(key,JSON.stringify([...ids])); }
          catch { failed = true; }
        }
        return !failed;
      }
    };
  }
  const logic = {defaultFilters,availablePlatforms,filterMatches,toggleShortlist,makeStore,storageKey};
  if (typeof module !== "undefined" && module.exports) { module.exports = logic; return; }

  const $ = id => document.getElementById(id);
  const filtersPanel = $("roster-filters");
  const list = $("roster");
  const store = makeStore(() => root.localStorage);
  const controls = ["roster-search","roster-status","roster-platform","roster-min","roster-shortlisted","roster-reset"].map($);
  let context = null;
  let filters = defaultFilters();
  let shortlist = new Set();
  const el = (tag, className, content) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
  };
  const initials = name => String(name || "?").split(/\s+/).filter(Boolean).slice(0,2).map(x => x[0]).join("").toUpperCase();
  function syncControls() {
    $("roster-search").value = filters.query;
    $("roster-status").value = filters.status;
    $("roster-platform").value = filters.platform;
    $("roster-min").value = filters.minScore;
    $("roster-min-label").textContent = filters.minScore === 0 ? "Any score" : filters.minScore + "+";
    $("roster-shortlisted").checked = filters.shortlistedOnly;
  }
  function clearFilters() {
    filters = defaultFilters();
    syncControls();
    redraw();
  }
  function updatePlatformOptions(creators) {
    const select = $("roster-platform");
    const first = el("option",null,"All platforms");first.value="";
    select.replaceChildren(first);
    availablePlatforms(creators).forEach(platform => {
      const opt = el("option",null,platformNames[platform] || platform);
      opt.value=platform;select.append(opt);
    });
  }
  function setControlsEnabled(enabled) {
    for (const control of controls) control.disabled = !enabled;
    filtersPanel.setAttribute("aria-busy",String(!enabled));
  }
  function startLoading() {
    context=null;
    filters=defaultFilters(); shortlist=new Set();
    syncControls();setControlsEnabled(false);
    $("roster-shortlist-count").textContent="0";
    $("roster-filter-status").textContent="";
    $("roster-storage-warning").hidden=true;
  }
  function render(next) {
    if (!context || context.campaignId !== next.campaignId) {
      filters = defaultFilters();
      shortlist = store.read(next.campaignId);
      updatePlatformOptions(next.creators);
      syncControls();
    }
    context = {...next, creatorMap:new Map(next.creators.map(c => [c.id,c]))};
    setControlsEnabled(true);
    redraw();
  }
  function redraw(focusBookmarkId=null) {
    if (!context) return;
    const visible = filterMatches(context.matches,context.creatorMap,filters,shortlist);
    const currentIds = new Set(context.matches.map(m => m.creator_id));
    const count = [...shortlist].filter(id => currentIds.has(id)).length;
    $("roster-shortlist-count").textContent=String(count);
    $("roster-count").textContent=visible.length === context.matches.length
      ? context.matches.length+" creators" : visible.length+" of "+context.matches.length;
    $("roster-filter-status").textContent=context.selectedId && !visible.some(m => m.creator_id === context.selectedId)
      ? "Your selected creator is outside the current filters." : "";
    $("roster-storage-warning").hidden=store.persistent;
    $("roster-min-label").textContent=filters.minScore === 0 ? "Any score" : filters.minScore+"+";
    list.replaceChildren();
    if (!visible.length) {
      const empty = el("div","roster-no-results");
      empty.append(el("strong",null,filters.shortlistedOnly && count === 0 ? "No shortlisted creators yet" : "No matching creators"));
      empty.append(el("p",null,filters.shortlistedOnly && count === 0 ? "Star an eligible creator to save them for this campaign." : "Try a different search or clear your filters."));
      const reset=el("button","secondary","Clear filters");reset.type="button";reset.onclick=clearFilters;
      empty.append(reset);list.append(empty);
      if (focusBookmarkId) $("roster-shortlisted").focus();
      return;
    }
    const order = new Map(context.matches.map((m,i) => [m.creator_id,i]));
    let focusTarget=null;
    for (const match of visible) {
      const creator = context.creatorMap.get(match.creator_id) || {};
      const selected = match.creator_id === context.selectedId;
      const saved = shortlist.has(match.creator_id);
      const name=match.creator_name || creator.name || match.creator_id;
      const row = el("div","roster-row"+(selected?" selected":""));
      const select = el("button","creator-card");
      select.type="button";select.setAttribute("aria-pressed",String(selected));
      const avatar=el("span","avatar tone-"+(order.get(match.creator_id)%4),initials(name));avatar.setAttribute("aria-hidden","true");
      const info=el("span","roster-identity");
      const tagStatus=Object.hasOwn(statusNames,match.status)?match.status:"neutral";
      info.append(el("span","creator-name",name),el("span","creator-meta",(creator.niches||[]).join(" · ")||match.creator_id),
        el("span","tag "+tagStatus,statusNames[tagStatus]||"Unknown"));
      const score=el("span","creator-score",match.score == null || !Number.isFinite(Number(match.score))?"—":Number(match.score).toFixed(1));
      score.append(el("small",null,"Fit score"));
      select.append(avatar,info,score);
      select.onclick=()=>context.onSelect(match);
      const star=el("button","roster-star"+(saved?" saved":""),saved?"★":"☆");
      star.type="button";star.setAttribute("aria-pressed",String(saved));
      star.setAttribute("aria-label",(saved?"Remove ":"Shortlist ")+name+(saved?" from shortlist":""));
      star.disabled=!saved&&match.status!=="eligible";
      star.title=star.disabled?"Only eligible creators can be shortlisted":saved?"Remove from shortlist":"Add to shortlist";
      star.onclick=()=>{
        // Reload the persisted set first to avoid clobbering updates from another tab.
        shortlist=toggleShortlist(store.read(context.campaignId),match);
        store.write(context.campaignId,shortlist);
        redraw(match.creator_id);
      };
      if (match.creator_id===focusBookmarkId)focusTarget=star;
      row.append(select,star);list.append(row);
    }
    if(focusBookmarkId) (focusTarget||$("roster-shortlisted")).focus({preventScroll:true});
  }
  $("roster-search").addEventListener("input",e=>{filters.query=e.target.value;redraw();});
  $("roster-status").addEventListener("change",e=>{filters.status=e.target.value;redraw();});
  $("roster-platform").addEventListener("change",e=>{filters.platform=e.target.value;redraw();});
  $("roster-min").addEventListener("input",e=>{filters.minScore=Number(e.target.value);redraw();});
  $("roster-shortlisted").addEventListener("change",e=>{filters.shortlistedOnly=e.target.checked;redraw();});
  $("roster-reset").addEventListener("click",clearFilters);
  root.addEventListener("storage",e=>{
    if (context && (e.key===storageKey(context.campaignId)||e.key===null)) {
      shortlist=store.read(context.campaignId);redraw();
    }
  });
  root.MatchroomRoster={startLoading,render};
  startLoading();
})(typeof window !== "undefined" ? window : globalThis);
