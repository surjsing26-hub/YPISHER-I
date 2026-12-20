"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("chat-form");
  const input = document.getElementById("message");
  const log = document.getElementById("chat-log");
  const typing = document.getElementById("typing-indicator");
  const send = document.getElementById("send-message");
  const history = [];
  const replies = [
    { match: /what can you do|help/i, text: "I can offer a friendly sample response, suggest a mindful pause, and demonstrate this chat interface. I'm offline, so I don't connect to an AI service." },
    { match: /kind|nice|encourag/i, text: "A gentle reminder: you don't have to do everything at once. One small step is still progress." },
    { match: /hello|hi\b|hey\b/i, text: "Hello! It's nice to meet you in this little offline demo. What would you like to explore?" },
    { match: /time|date/i, text: "I don't use a clock or external service in this demo, but I hope you have a peaceful day." }
  ];

  function addMessage(role, text) {
    const message = document.createElement("div");
    message.className = "message " + role;
    if (role === "assistant") {
      const avatar = document.createElement("span");
      avatar.className = "message-avatar";
      avatar.textContent = "✳";
      message.appendChild(avatar);
    }
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    const time = document.createElement("time");
    time.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    bubble.append(paragraph, time);
    message.appendChild(bubble);
    log.appendChild(message);
    log.scrollTop = log.scrollHeight;
    document.querySelector(".history-active").textContent =
      "◷ Current conversation (" + history.length + " messages)";
  }

  function getReply(message) {
    const match = replies.find(item => item.match.test(message));
    return match ? match.text : "Thanks for sharing that. I'm a sample assistant, so I don't send messages anywhere, but I'm glad you tried this conversation.";
  }

  function submitMessage(text) {
    const clean = text.trim().slice(0, 500);
    if (!clean || send.disabled) return;
    history.push({ role: "user", text: clean });
    addMessage("user", clean);
    input.value = "";
    send.disabled = true;
    typing.hidden = false;
    window.setTimeout(() => {
      const reply = getReply(clean);
      history.push({ role: "assistant", text: reply });
      addMessage("assistant", reply);
      typing.hidden = true;
      send.disabled = false;
      input.focus();
    }, 650);
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    submitMessage(input.value);
  });

  document.querySelectorAll(".prompt-suggestion").forEach(button => {
    button.addEventListener("click", () => submitMessage(button.textContent));
  });

  document.getElementById("clear-chat").addEventListener("click", () => {
    history.length = 0;
    log.replaceChildren();
    addMessage("assistant", "Conversation cleared. Ask me something for a new offline sample chat.");
    input.value = "";
  });
});
