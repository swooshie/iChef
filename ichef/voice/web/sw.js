"use strict";
self.addEventListener("push", event => {
  const evening = event.data?.text().includes("evening");
  event.waitUntil(self.registration.showNotification("iChef", {
    body:"Your kitchen briefing is ready.",
    tag:"ichef-briefing",
    data:{url:"/voice/#"+(evening ? "tomorrow" : "today")}
  }));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  const url = new URL(event.notification.data.url,self.location.origin);
  event.waitUntil((async()=>{
    const clients = await self.clients.matchAll({type:"window",includeUncontrolled:true});
    const open = clients.find(client=>new URL(client.url).pathname==="/voice/");
    if (!open) return self.clients.openWindow(url.href);
    open.postMessage(url.hash);
    return open.focus();
  })());
});
