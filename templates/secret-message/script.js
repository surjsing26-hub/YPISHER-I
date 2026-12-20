"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const reveal = document.getElementById("reveal-message");
  const output = document.getElementById("message-content");
  window.localDemoConfig.then(config => {
    const options = config.options || {};
    if (typeof options.title === "string" && options.title) {
      document.getElementById("message-title").textContent = options.title;
    }
    if (typeof options.source_name === "string") {
      document.getElementById("file-note").textContent =
        options.source_name === "sample"
          ? "Showing the built-in sample note."
          : "Loaded locally from " + options.source_name + ".";
    }
    reveal.addEventListener("click", () => {
      output.textContent = typeof options.message === "string"
        ? options.message
        : "No message was configured for this session.";
      output.hidden = false;
      reveal.disabled = true;
      reveal.textContent = "Message opened";
    });
  }).catch(() => {
    reveal.disabled = true;
    reveal.textContent = "Message could not be loaded";
  });
});
