"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const musicButton = document.getElementById("music-button");
  const layer = document.getElementById("confetti-layer");
  let audioContext = null;
  let musicTimer = null;
  let noteIndex = 0;
  const notes = [523.25, 659.25, 783.99, 659.25, 587.33, 698.46, 880, 698.46];

  window.localDemoConfig.then(config => {
    const recipient = (config.options || {}).recipient;
    if (typeof recipient === "string" && recipient.trim()) {
      document.getElementById("recipient-name").textContent = recipient;
      document.title = "Birthday Wish for " + recipient + " | Local Demo";
    }
  }).catch(() => {});

  document.getElementById("confetti-button").addEventListener("click", () => {
    const colors = ["#eb8ab7", "#efbd58", "#78c8b3", "#9d8ae5", "#f58d78"];
    for (let i = 0; i < 50; i += 1) {
      const piece = document.createElement("span");
      piece.className = "confetti";
      piece.style.left = Math.random() * 100 + "vw";
      piece.style.backgroundColor = colors[i % colors.length];
      piece.style.animationDelay = Math.random() * 0.8 + "s";
      layer.appendChild(piece);
      window.setTimeout(() => piece.remove(), 3800);
    }
  });

  function playNote() {
    if (!audioContext || audioContext.state !== "running") return;
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = "sine";
    oscillator.frequency.value = notes[noteIndex % notes.length];
    noteIndex += 1;
    gain.gain.setValueAtTime(0.0001, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.045, audioContext.currentTime + 0.04);
    gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + 0.45);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start();
    oscillator.stop(audioContext.currentTime + 0.46);
  }

  musicButton.addEventListener("click", async () => {
    if (musicTimer) {
      window.clearInterval(musicTimer);
      musicTimer = null;
      if (audioContext) await audioContext.suspend();
      musicButton.textContent = "♫ Play gentle music";
      musicButton.setAttribute("aria-pressed", "false");
      return;
    }
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) {
      musicButton.textContent = "Music is not supported by this browser";
      musicButton.disabled = true;
      return;
    }
    audioContext = audioContext || new AudioContext();
    await audioContext.resume();
    playNote();
    musicTimer = window.setInterval(playNote, 480);
    musicButton.textContent = "♫ Pause music";
    musicButton.setAttribute("aria-pressed", "true");
  });
});
