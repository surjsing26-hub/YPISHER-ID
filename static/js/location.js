(() => {
  const app = document.getElementById("location-app");
  if (!app) return;
  const token = app.dataset.token;
  const status = document.getElementById("status");
  const error = document.getElementById("error");
  const output = document.getElementById("location-output");
  const start = document.getElementById("start-sharing");
  const stop = document.getElementById("stop-sharing");
  let watchId = null;
  let lastSent = 0;

  const endpoint = (suffix) => `/api/location/${encodeURIComponent(token)}/${suffix}`;

  function showError(message) {
    error.textContent = message;
  }

  function updateDisplay(position) {
    const coords = position.coords;
    output.hidden = false;
    document.getElementById("latitude").textContent = coords.latitude.toFixed(6);
    document.getElementById("longitude").textContent = coords.longitude.toFixed(6);
    document.getElementById("accuracy").textContent = `${Math.round(coords.accuracy)} m`;
    document.getElementById("updated-at").textContent = new Date(position.timestamp).toLocaleString();
  }

  async function sendPosition(position) {
    updateDisplay(position);
    if (Date.now() - lastSent < 5000) return;
    lastSent = Date.now();
    const response = await fetch(endpoint("update"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy: position.coords.accuracy,
      }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      showError(body.error || `Location update failed (${response.status}).`);
      if (response.status === 410 && watchId !== null) {
        navigator.geolocation.clearWatch(watchId);
        watchId = null;
        if (status) status.textContent = "This sharing session is no longer active.";
      }
      return;
    }
    showError("");
    if (status) {
      status.textContent = `Sharing live location. Last update: ${new Date(position.timestamp).toLocaleTimeString()}.`;
    }
  }

  function beginWatching() {
    if (!navigator.geolocation) {
      if (status) status.textContent = "Location sharing is unavailable in this browser.";
      showError("This browser does not support location sharing. No coordinates were sent.");
      return;
    }
    if (status) status.textContent = "Waiting for your browser's location permission…";
    watchId = navigator.geolocation.watchPosition(
      (position) => sendPosition(position).catch(() => showError("Could not send this location update.")),
      (problem) => {
        const denied = problem.code === 1;
        if (status) {
          status.textContent = denied
            ? "Location permission was denied. No coordinates were sent."
            : "No location update is currently available.";
        }
        showError(`Location unavailable: ${problem.message}`);
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 },
    );
  }

  if (start) {
    start.addEventListener("click", async () => {
      start.disabled = true;
      try {
        const response = await fetch(endpoint("consent"), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (!response.ok) throw new Error("This sharing session is no longer available.");
        start.hidden = true;
        beginWatching();
      } catch (problem) {
        start.disabled = false;
        showError(problem.message);
      }
    });
  } else if (app.dataset.status === "sharing") {
    beginWatching();
  }

  if (stop) {
    stop.addEventListener("click", async () => {
      stop.disabled = true;
      if (watchId !== null) navigator.geolocation.clearWatch(watchId);
      try {
        const response = await fetch(endpoint("stop"), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (!response.ok) throw new Error("Could not stop sharing. Please retry.");
        output.hidden = true;
        if (status) status.textContent = "Sharing stopped. Stored coordinates have been erased.";
        if (start) start.hidden = true;
        stop.hidden = true;
      } catch (problem) {
        stop.disabled = false;
        showError(problem.message);
      }
    });
  }
})();
