"use strict";
function displayBriefings(plans) {
  const tomorrow = location.hash==="#tomorrow" ||
    (location.hash!=="#today" && new Date().getHours()>=20);
  const list = $("plans");
  list.replaceChildren();
  const tabs=document.createElement("div");
  tabs.className="periods";
  for(const [i,label] of ["Today","Tomorrow morning"].entries()) {
    const tab=document.createElement("button");
    tab.textContent=label;
    tab.setAttribute("aria-pressed",String(Boolean(i)===tomorrow));
    tab.onclick=()=>{
      history.replaceState(null,"",i ? "#tomorrow":"#today");
      displayBriefings(plans);
    };
    tabs.append(tab);
  }
  list.append(tabs);
  const plan=plans[Number(tomorrow)];
  function note(message) {
    const line=document.createElement("p");
    line.textContent=message;
    list.append(line);
  }
  const date=new Date(plan.day+"T12:00:00").toLocaleDateString("en-US",
    {weekday:"long",month:"short",day:"numeric"});
  note([date,plan.routine].filter(Boolean).join(" / "));
  for(const recipe of plan.cards) {
    const block=document.createElement("div");
    block.className="dish";
    recipeBlock(block,recipe.label,recipe);
    list.append(block);
  }
  if(plan.missing.length) note("No pantry matches for "+plan.missing.join(", ")+".");
  if(plan.soon.length) note("Use soon: "+plan.soon.join(", ")+".");
  if(plan.low.length) note("Running low: "+plan.low.join(", ")+".");
}

async function configureAlerts() {
  const button=$("alerts"), status=$("alertStatus");
  button.disabled=true;
  if(!("serviceWorker" in navigator && "PushManager" in window && "Notification" in window)
     || !/iPhone|iPad|iPod/.test(navigator.userAgent)
     || !(navigator.standalone || matchMedia("(display-mode: standalone)").matches)) {
    status.textContent="Open iChef from your iPhone Home Screen to enable alerts.";
    return;
  }
  const save=async (sub,remove=false)=>{
    const response=await fetch("/push/device?remove="+remove,{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify(sub.toJSON())});
    if(!response.ok) throw Error();
  };
  try {
    await navigator.serviceWorker.register("sw.js");
    const reg=await navigator.serviceWorker.ready;
    const {key}=await (await fetch("/push/key",{cache:"no-store"})).json();
    const publicKey=Uint8Array.from(atob(key.replace(/-/g,"+").replace(/_/g,"/")+"="),c=>c.charCodeAt(0));
    let sub=await reg.pushManager.getSubscription();
    function renderAlert() {
      button.disabled=false;
      button.textContent=sub ? "Turn off alerts" : "Enable iPhone alerts";
      status.textContent=sub ? "Alerts on at 6 AM and 8 PM. Meal details stay in iChef." :
        "Get a private reminder at 6 AM and 8 PM.";
    }
    renderAlert();
    button.onclick=async()=>{
      button.disabled=true;
      try {
        if(sub) {
          await save(sub,true);
          await sub.unsubscribe();
          sub=null;
        } else {
          const pending=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:publicKey});
          try { await save(pending); } catch(error) { await pending.unsubscribe(); throw error; }
          sub=pending;
        }
        renderAlert();
      } catch {
        status.textContent="Could not change alerts. Check permission and your connection, then try again.";
        button.disabled=false;
      }
    };
  } catch {status.textContent="Alerts unavailable. Reopen the briefing to retry.";}
}
