"use strict";

document.addEventListener("DOMContentLoaded", () => {
  let followers = 1284;
  document.getElementById("sample-follow").addEventListener("click", event => {
    followers += 1;
    document.getElementById("followers").textContent = followers.toLocaleString("en-US");
    document.getElementById("follow-status").textContent = "Sample number only — no real account action.";
    event.currentTarget.textContent = "Sample interaction complete";
    event.currentTarget.disabled = true;
  });
});
