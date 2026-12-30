// Shows golf alerts and opens the story when one is tapped.
self.addEventListener("push", event => {
  const alert = event.data ? event.data.json() : {};
  event.waitUntil(self.registration.showNotification(alert.title || "Golf briefing", {
    body: alert.body || "New golf headlines", icon: "icon-192.png", data: { url: alert.url || "./" },
  }));
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(clients.openWindow(event.notification.data.url));
});
