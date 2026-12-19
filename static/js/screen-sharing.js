(() => {
  const app = document.getElementById("screen-share-app");
  if (!app) return;

  const token = app.dataset.token;
  const role = app.dataset.role;
  const stunUrl = app.dataset.stun;
  const status = document.getElementById("status");
  const error = document.getElementById("error");
  const base = `/api/screen/${encodeURIComponent(token)}/${role}`;
  let peer = null;
  let stream = null;
  let cursor = 0;
  let stopped = false;
  let polling = false;
  let activeScreenshotRequest = null;
  const handledRequests = new Set();

  function showError(message) {
    error.textContent = message;
  }

  async function send(suffix, body) {
    const response = await fetch(`${base}/${suffix}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || `The request failed (${response.status}).`);
    return result;
  }

  async function createPeer() {
    const configuration = stunUrl ? { iceServers: [{ urls: stunUrl }] } : { iceServers: [] };
    peer = new RTCPeerConnection(configuration);
    if (role === "share") {
      stream.getTracks().forEach((track) => peer.addTrack(track, stream));
    } else {
      peer.ontrack = (event) => {
        const video = document.getElementById("remote-screen");
        video.srcObject = event.streams[0];
        video.play().catch(() => {
          status.textContent = "The participant is sharing. Press play on the video to view.";
        });
        status.textContent = "LIVE SCREEN SHARE · participant can stop at any time";
        document.getElementById("take-screenshot").disabled = false;
      };
    }
    return peer;
  }

  function waitForIceGathering() {
    if (peer.iceGatheringState === "complete") return Promise.resolve();
    return new Promise((resolve, reject) => {
      const timeout = window.setTimeout(() => reject(new Error("Network setup timed out.")), 15000);
      peer.addEventListener("icegatheringstatechange", () => {
        if (peer.iceGatheringState === "complete") {
          window.clearTimeout(timeout);
          resolve();
        }
      });
    });
  }

  async function poll() {
    if (polling || stopped) return;
    polling = true;
    try {
      const response = await fetch(`${base}/signals?after=${cursor}`, { cache: "no-store" });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(result.error || `This session is no longer available (${response.status}).`);
      }
      for (const signal of result.signals) {
        cursor = Math.max(cursor, signal.id);
        await receiveSignal(signal);
      }
      if (role === "share") await checkScreenshotRequests();
    } catch (problem) {
      if (!stopped) {
        showError(problem.message);
        if (/expired|stopped|no longer available/i.test(problem.message)) await stopLocal(false);
      }
    } finally {
      polling = false;
      if (!stopped) window.setTimeout(poll, 800);
    }
  }

  async function receiveSignal(signal) {
    if (signal.kind === "offer" && role === "viewer") {
      if (peer) return;
      await createPeer();
      await peer.setRemoteDescription(signal.payload);
      const answer = await peer.createAnswer();
      await peer.setLocalDescription(answer);
      await waitForIceGathering();
      await send("signals", { kind: "answer", payload: peer.localDescription.toJSON() });
      status.textContent = "Connecting to the participant's approved screen…";
    } else if (signal.kind === "answer" && role === "share" && peer) {
      await peer.setRemoteDescription(signal.payload);
      status.textContent = "Screen sharing is active. The authorized viewer is connecting.";
    }
  }

  async function startSharing() {
    const start = document.getElementById("start-sharing");
    start.disabled = true;
    showError("");
    let serverSessionStarted = false;
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
        throw new Error("Screen sharing requires a supported browser and a secure HTTPS page (or localhost).");
      }
      stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
      const source = document.getElementById("capture-source");
      source.srcObject = stream;
      await source.play();
      await send("start", {});
      serverSessionStarted = true;
      await createPeer();
      stream.getVideoTracks()[0].addEventListener("ended", () => stopLocal(true));
      const offer = await peer.createOffer();
      await peer.setLocalDescription(offer);
      await waitForIceGathering();
      await send("signals", { kind: "offer", payload: peer.localDescription.toJSON() });
      document.getElementById("sharing-indicator").hidden = false;
      start.hidden = true;
      status.textContent = "SCREEN SHARE ACTIVE. The browser's sharing indicator is also visible. Use STOP SHARING NOW at any time.";
      poll();
    } catch (problem) {
      if (stream) stream.getTracks().forEach((track) => track.stop());
      stream = null;
      if (peer) peer.close();
      peer = null;
      let cleanupMessage = "";
      if (serverSessionStarted) {
        try {
          await send("stop", {});
        } catch (stopProblem) {
          cleanupMessage = ` The server session could not be stopped: ${stopProblem.message}`;
        }
        start.hidden = true;
        status.textContent = "Screen setup failed and this invitation was closed. Ask the sender for a new invitation.";
      } else {
        start.disabled = false;
      }
      const message = problem.name === "NotAllowedError"
        ? "Screen selection was cancelled or permission was not granted. Nothing is being shared."
        : problem.message;
      showError(message + cleanupMessage);
    }
  }

  async function sendScreenshot(requestId) {
    const source = document.getElementById("capture-source");
    if (!source.videoWidth || !source.videoHeight) throw new Error("The shared frame is not ready yet.");
    const canvas = document.createElement("canvas");
    canvas.width = source.videoWidth;
    canvas.height = source.videoHeight;
    canvas.getContext("2d").drawImage(source, 0, 0);
    const image = await new Promise((resolve, reject) => {
      canvas.toBlob((blob) => blob ? resolve(blob) : reject(new Error("Could not capture this frame.")), "image/png");
    });
    const response = await fetch(`${base}/screenshots/${requestId}`, {
      method: "POST",
      headers: { "Content-Type": "image/png" },
      body: image,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.error || `The approved screenshot could not be saved (${response.status}).`);
    }
  }

  async function checkScreenshotRequests() {
    if (activeScreenshotRequest) return;
    const response = await fetch(`${base}/screenshot-requests`, { cache: "no-store" });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(result.error || `Could not check screenshot requests (${response.status}).`);
    }
    for (const item of result.requests) {
      if (handledRequests.has(item.id)) continue;
      handledRequests.add(item.id);
      activeScreenshotRequest = item;
      document.getElementById("screenshot-request").hidden = false;
      document.getElementById("screenshot-request-text").textContent =
        `The authorized viewer requests one screenshot (${new Date(item.created_at).toLocaleString()}). Nothing will be captured unless you approve.`;
      status.textContent = "A screenshot request is waiting for your decision.";
      break;
    }
  }

  async function decideScreenshotRequest(approved) {
    if (!activeScreenshotRequest) return;
    const requestId = activeScreenshotRequest.id;
    const approveButton = document.getElementById("approve-screenshot");
    const denyButton = document.getElementById("deny-screenshot");
    approveButton.disabled = true;
    denyButton.disabled = true;
    try {
      await send(`screenshot-requests/${requestId}`, { approved });
    } catch (problem) {
      approveButton.disabled = false;
      denyButton.disabled = false;
      showError(problem.message);
      return;
    }

    activeScreenshotRequest = null;
    document.getElementById("screenshot-request").hidden = true;
    if (!approved) {
      status.textContent = "You declined the screenshot request. No image was captured.";
      approveButton.disabled = false;
      denyButton.disabled = false;
      return;
    }

    try {
      await sendScreenshot(requestId);
      status.textContent = "You approved the screenshot. It was saved on the session host.";
    } catch (problem) {
      status.textContent = "You approved the screenshot, but it could not be sent.";
      showError(problem.message);
    } finally {
      approveButton.disabled = false;
      denyButton.disabled = false;
    }
  }

  async function stopLocal(notifyServer) {
    if (stopped) return;
    stopped = true;
    if (stream) stream.getTracks().forEach((track) => track.stop());
    if (peer) peer.close();
    const stop = document.getElementById("stop-sharing");
    if (stop) stop.hidden = true;
    const indicator = document.getElementById("sharing-indicator");
    if (indicator) indicator.hidden = true;
    const requestPrompt = document.getElementById("screenshot-request");
    if (requestPrompt) requestPrompt.hidden = true;
    activeScreenshotRequest = null;
    status.textContent = "Sharing stopped. No further screen frames are sent.";
    if (notifyServer) {
      try {
        await send("stop", {});
      } catch (problem) {
        showError(problem.message);
      }
    }
  }

  if (role === "share") {
    const start = document.getElementById("start-sharing");
    const stop = document.getElementById("stop-sharing");
    const approve = document.getElementById("approve-screenshot");
    const deny = document.getElementById("deny-screenshot");
    if (start) start.addEventListener("click", startSharing);
    if (stop) stop.addEventListener("click", () => stopLocal(true));
    if (approve) approve.addEventListener("click", () => decideScreenshotRequest(true));
    if (deny) deny.addEventListener("click", () => decideScreenshotRequest(false));
    if (app.dataset.status === "pending") poll();
    window.addEventListener("pagehide", () => {
      if (stream && !stopped) {
        const body = new Blob(["{}"], { type: "application/json" });
        navigator.sendBeacon(`${base}/stop`, body);
      }
    });
  } else {
    const button = document.getElementById("take-screenshot");
    button.addEventListener("click", async () => {
      button.disabled = true;
      const message = document.getElementById("screenshot-status");
      try {
        const result = await send("screenshot-requests", {});
        message.textContent = "Screenshot request sent. Waiting for the participant's decision…";
        const requestId = result.request_id;
        const startedAt = Date.now();
        while (!stopped && Date.now() - startedAt < 120000) {
          await new Promise((resolve) => window.setTimeout(resolve, 1200));
          const response = await fetch(`${base}/screenshot-requests/${requestId}`, { cache: "no-store" });
          const state = await response.json().catch(() => ({}));
          if (!response.ok) {
            throw new Error(state.error || `Could not check screenshot status (${response.status}).`);
          }
          if (state.status === "saved") {
            message.textContent = "Participant approved. Screenshot saved on the session host.";
            break;
          }
          if (state.status === "denied") {
            message.textContent = "The participant declined this screenshot request.";
            break;
          }
          if (state.status === "expired") {
            message.textContent = "Screenshot request expired.";
            break;
          }
        }
        if (Date.now() - startedAt >= 120000) message.textContent = "No response. Please ask again later.";
      } catch (problem) {
        showError(problem.message);
      } finally {
        button.disabled = stopped || !peer || peer.connectionState !== "connected";
      }
    });
    poll();
  }
})();
