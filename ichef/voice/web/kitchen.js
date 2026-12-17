"use strict";
(() => {
  let view = "chat", records = [], serial = 0;
  const buttons = [...document.querySelectorAll("nav button")];
  const labels = {brief:"Daily briefing",pantry:"Pantry",recipes:"Recipes",history:"Cooking history",chat:"Kitchen chat"};
  const empty = {
    pantry:"Tell iChef what you brought home to start your pantry.",
    recipes:"No saved recipes yet. Your saved recipes will appear here.",
    history:"No meals logged yet. Try saying what you made in Kitchen chat."
  };
  function menu(open) {
    $("rail").classList.toggle("open",open);
    $("shade").hidden=!open;
    $("open").setAttribute("aria-expanded",String(open));
  }
  function draw() {
    const query=$("filter").value.trim().toLowerCase();
    const container=$("rows");
    container.replaceChildren();
    for (const [title,detail,amount] of records) {
      if (![title,detail,amount].join(" ").toLowerCase().includes(query)) continue;
      const row=document.createElement("div"), left=document.createElement("div");
      row.className="row";
      const name=document.createElement("b"), note=document.createElement("small"), right=document.createElement("span");
      name.textContent=title; note.textContent=detail; right.textContent=amount;
      left.append(name,note); row.append(left,right); container.append(row);
    }
    if (!container.childElementCount) container.textContent=query?"No matches. Try a different search.":empty[view];
  }
  async function load() {
    const id=++serial;
    try {
      if (view==="brief") {
        const res=await fetch("/briefings",{cache:"no-store"});
        if (!res.ok) throw Error();
        const plans=await res.json();
        if(id===serial) displayBriefings(plans);
        return;
      }
      const response=await fetch("/kitchen",{cache:"no-store"});
      if (!response.ok) throw Error();
      const state=await response.json();
      if (id!==serial) return;
      $("count").textContent=state.stock.filter(s=>s.available).length;
      if (view==="chat") return;
      if (view==="pantry") {
        records=state.stock.sort((a,b)=>a.name.localeCompare(b.name)).map(s=>[
          s.name,[s.kind,s.description,s.best_by && "Best by "+s.best_by].filter(Boolean).join(" / "),
          !s.available?"Unavailable":s.amount==null?"In stock":s.amount+" "+s.unit
        ]);
      } else if (view==="recipes") {
        records=state.recipes.map(r=>[r.dish,[r.ingredients.join(", "),r.method,r.taste_notes].filter(Boolean).join(" / "),r.advance_step||""]);
      } else {
        records=state.history.map(m=>[m.dish,m.source,new Date(m.logged).toLocaleDateString()]);
      }
      draw();
    } catch {
      if (id===serial && view!=="chat") $(view==="brief"?"plans":"rows").textContent="Could not load kitchen data. Select this view again to retry.";
    }
  }
  function show(next) {
    menu(false);
    if (next!=="chat" && view==="chat") pauseCapture();
    view=next;
    $("briefing").hidden=view!=="brief";
    $("filter").hidden=$("rows").hidden=view==="brief";
    if(view==="brief") {
      $("plans").textContent="Checking your kitchen...";
      configureAlerts();
    } else if(location.hash) history.replaceState(null,"",location.pathname);
    for (const button of buttons) {
      if (button.dataset.view===view) button.setAttribute("aria-current","page");
      else button.removeAttribute("aria-current");
    }
    $("section").textContent=$("heading").textContent=labels[view];
    $("chat").hidden=view!=="chat";
    $("library").hidden=view==="chat";
    if (view==="chat" && hands.checked && !document.hidden) start();
    document.querySelectorAll("header label").forEach(label=>label.hidden=view!=="chat");
    $("filter").value=""; $("rows").textContent="Loading..."; records=[];
    $("library").scrollTop=0;
    load();
  }
  buttons.forEach(b=>b.onclick=()=>show(b.dataset.view));
  $("filter").oninput=draw;
  $("clear").addEventListener("click",()=>show("chat"));
  $("open").onclick=()=>menu(true);
  $("shade").onclick=()=>menu(false);
  document.addEventListener("keydown",e=>{if(e.key==="Escape")menu(false);});
  window.addEventListener("resize",()=>{if(innerWidth>850)menu(false);});
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)load();});
  window.addEventListener("focus",load);
  new MutationObserver(()=>{if(view==="chat" && $("thread").lastChild?.className==="assistant")load();})
    .observe($("thread"),{childList:true});
  function openBrief(hash) {
    if (!["#today","#tomorrow"].includes(hash)) return;
    history.replaceState(null,"",hash);
    show("brief");
  }
  navigator.serviceWorker?.addEventListener("message",event=>openBrief(event.data));
  window.addEventListener("hashchange",()=>openBrief(location.hash));
  if (["#today","#tomorrow"].includes(location.hash)) openBrief(location.hash);
  else load();
})();
