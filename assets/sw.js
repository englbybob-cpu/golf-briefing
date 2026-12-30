// Shows Golf Briefing notifications. The push itself is empty, so ask the Worker what is new.
const API = "https://golf-notify.englbybob.workers.dev";
addEventListener("push", event => {
  event.waitUntil((async () => {
    let note = {title: "Golf Briefing", body: "New golf headlines", url: "./"};
    try {
      const sub = await registration.pushManager.getSubscription();
      const res = await fetch(API + "/latest", {method: "POST", body: JSON.stringify({endpoint: sub.endpoint})});
      if (res.ok) note = await res.json();
    } catch {}
    await registration.showNotification(note.title, {body: note.body, icon: "icon-192.png?v=7", tag: "golf-news", renotify: true, data: note.url});
  })());
});
addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(clients.openWindow(event.notification.data || "./"));
});
