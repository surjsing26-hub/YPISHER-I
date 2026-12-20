"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const frame = document.getElementById("video-frame");
  const empty = document.getElementById("player-empty");
  window.localDemoConfig.then(config => {
    const options = config.options || {};
    if (options.video_id && /^[A-Za-z0-9_-]{11}$/.test(options.video_id)) {
      frame.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(options.video_id) + "?rel=0";
      frame.hidden = false;
      empty.hidden = true;
      document.getElementById("stream-title").textContent = "Operator-supplied live video";
    }
  }).catch(() => {
    empty.querySelector("p").textContent = "Session configuration could not be loaded. Restart the demo from the terminal.";
  });
});
