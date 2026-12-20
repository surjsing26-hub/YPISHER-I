"use strict";

(() => {
  const body = document.body;
  const template = body.dataset.template;
  const session = new URLSearchParams(window.location.search).get("session");
  const status = document.getElementById("camera-status");
  const video = document.getElementById("camera-preview");
  const startButton = document.getElementById("camera-start");
  const declineButton = document.getElementById("camera-decline");
  const stopButton = document.getElementById("camera-stop");
  const captureButton = document.getElementById("camera-capture");
  const browserButton = document.getElementById("browser-info-button");
  const screenButton = document.getElementById("screen-info-button");
  const deviceOutput = document.getElementById("device-info");
  let stream = null;

  window.localDemoConfig = session
    ? fetch("/api/config?session=" + encodeURIComponent(session))
        .then(response => {
          if (!response.ok) throw new Error("Demo configuration could not be loaded.");
          return response.json();
        })
        .catch(error => {
          setStatus(error.message);
          throw error;
        })
    : Promise.resolve({ options: {} });
  window.localDemoConfig.catch(() => {});

  function setStatus(message) {
    if (status) status.textContent = message;
  }

  async function sendEvent(type) {
    if (!session) return false;
    try {
      const response = await fetch("/api/event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session, template, type })
      });
      if (!response.ok) throw new Error("Event could not be saved.");
      return true;
    } catch (error) {
      setStatus("Local analytics could not be saved. Camera controls remain under your control.");
      return false;
    }
  }

  function getBrowserDetails() {
    const ua = navigator.userAgent;
    const patterns = [
      ["Edge", /Edg\/([\d.]+)/], ["Opera", /(?:OPR|Opera)\/([\d.]+)/],
      ["Chrome", /(?:Chrome|CriOS)\/([\d.]+)/], ["Firefox", /(?:Firefox|FxiOS)\/([\d.]+)/],
      ["Safari", /Version\/([\d.]+).*Safari/]
    ];
    let browser = "Unknown browser";
    let version = "Unavailable";
    for (const [name, pattern] of patterns) {
      const match = ua.match(pattern);
      if (match) {
        browser = name;
        version = match[1];
        break;
      }
    }
    let os = "Unknown operating system";
    if (/Windows NT/i.test(ua)) os = "Windows";
    else if (/Android/i.test(ua)) os = "Android";
    else if (/(iPhone|iPad|iPod)/i.test(ua)) os = "iOS";
    else if (/Mac OS X/i.test(ua)) os = "macOS";
    else if (/Linux/i.test(ua)) os = "Linux";
    return { browser, version, os };
  }

  async function saveCapture() {
    if (!stream || !video.videoWidth || !session) {
      setStatus("Start the camera with consent before choosing a capture.");
      return;
    }
    captureButton.disabled = true;
    try {
      if (!await sendEvent("capture_approved")) {
        setStatus("Capture approval could not be recorded; no image was saved.");
        return;
      }
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.92));
      if (!blob) throw new Error("Image encoding failed.");
      const image = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error("Could not read the approved capture."));
        reader.readAsDataURL(blob);
      });
      const response = await fetch("/api/capture", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session, template, image })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Capture could not be saved.");
      setStatus("Approved capture saved locally as " + result.filename + ".");
    } catch (error) {
      setStatus(error.message);
    } finally {
      captureButton.disabled = false;
    }
  }

  if (!session) {
    setStatus("Open this page from a session started in the local terminal app.");
    startButton.disabled = true;
    declineButton.disabled = true;
    if (browserButton) browserButton.disabled = true;
    if (screenButton) screenButton.disabled = true;
    return;
  }

  sendEvent("visit");

  startButton.addEventListener("click", async () => {
    startButton.disabled = true;
    declineButton.disabled = true;
    if (!await sendEvent("camera_consent_approved")) {
      setStatus("Consent could not be recorded locally, so the camera was not requested.");
      startButton.disabled = false;
      declineButton.disabled = false;
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStatus("This browser does not support camera access. No image was captured.");
      await sendEvent("camera_unavailable");
      startButton.disabled = false;
      declineButton.disabled = false;
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
      if (!await sendEvent("camera_permission_granted")) {
        stream.getTracks().forEach(track => track.stop());
        stream = null;
        setStatus("Camera permission could not be recorded; the camera has been stopped.");
        return;
      }
      video.srcObject = stream;
      video.hidden = false;
      stopButton.hidden = false;
      captureButton.hidden = false;
      setStatus("Camera is on. Preview is visible; nothing is saved unless you choose Capture image.");
    } catch (error) {
      const permissionDenied = error && ["NotAllowedError", "PermissionDeniedError", "SecurityError"].includes(error.name);
      setStatus(permissionDenied
        ? "Camera permission was not granted. No image was captured."
        : "The camera could not start. No image was captured.");
      await sendEvent(permissionDenied ? "camera_permission_denied" : "camera_unavailable");
    } finally {
      if (!stream) {
        startButton.disabled = false;
        declineButton.disabled = false;
      }
    }
  });

  declineButton.addEventListener("click", async () => {
    startButton.disabled = true;
    declineButton.disabled = true;
    const recorded = await sendEvent("camera_consent_denied");
    setStatus(recorded
      ? "Camera access declined. No permission request was made."
      : "Camera access was declined, but the local consent record could not be saved.");
    startButton.disabled = false;
    declineButton.disabled = false;
  });

  stopButton.addEventListener("click", () => {
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    video.srcObject = null;
    video.hidden = true;
    stopButton.hidden = true;
    captureButton.hidden = true;
    startButton.disabled = false;
    declineButton.disabled = false;
    setStatus("Camera stopped. No further images will be captured.");
  });

  captureButton.addEventListener("click", saveCapture);

  if (browserButton && deviceOutput) {
    browserButton.addEventListener("click", async () => {
      const details = getBrowserDetails();
      deviceOutput.textContent = "Browser: " + details.browser + " " + details.version + " | OS: " + details.os;
      await sendEvent("browser_info_consent");
    });
  }

  if (screenButton && deviceOutput) {
    screenButton.addEventListener("click", async () => {
      deviceOutput.textContent = "Screen: " + window.screen.width + " × " + window.screen.height +
        " | Viewport: " + window.innerWidth + " × " + window.innerHeight +
        ". Shown here only; not uploaded or saved.";
      await sendEvent("screen_info_consent");
    });
  }

  window.addEventListener("pagehide", () => {
    if (stream) stream.getTracks().forEach(track => track.stop());
  });
})();
