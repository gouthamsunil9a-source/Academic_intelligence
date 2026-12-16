(() => {
  const conversation = [];
  let sending = false;

  function scrollToLatest() {
    const scrollArea = document.getElementById("chat-scroll-area");
    if (scrollArea) scrollArea.scrollTop = scrollArea.scrollHeight;
  }

  function createMessage(role, text, options = {}) {
    const row = document.createElement("article");
    row.className = `message-row ${role === "user" ? "user-message" : "assistant-message"}`;
    if (role !== "user") {
      const avatar = document.createElement("span");
      avatar.className = "message-avatar";
      const icon = document.createElement("i");
      icon.dataset.lucide = options.loading ? "sparkles" : "sparkles";
      avatar.append(icon);
      row.append(avatar);
    }

    const content = document.createElement("div");
    content.className = "message-content";
    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    if (options.loading) {
      bubble.classList.add("typing-dots");
      bubble.setAttribute("aria-label", "StudentIQ is thinking");
      bubble.innerHTML = "<span></span><span></span><span></span>";
    } else {
      bubble.textContent = text;
    }
    content.append(bubble);
    if (!options.loading) {
      const time = document.createElement("div");
      time.className = "message-time";
      time.textContent = new Intl.DateTimeFormat(undefined, {
        hour: "numeric",
        minute: "2-digit",
      }).format(new Date());
      content.append(time);
      if (role !== "user") {
        const tools = document.createElement("div");
        tools.className = "message-tools";
        const copy = document.createElement("button");
        copy.className = "message-tool";
        copy.type = "button";
        copy.setAttribute("aria-label", "Copy AI response");
        copy.innerHTML = '<i data-lucide="copy"></i><span>Copy</span>';
        copy.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(text);
            window.StudentIQ.toast("Response copied to clipboard.");
          } catch {
            window.StudentIQ.toast("Clipboard access is unavailable in this browser.", "error");
          }
        });
        tools.append(copy);
        content.append(tools);
      }
    }
    row.append(content);
    return row;
  }

  function renderConversation() {
    const messages = document.getElementById("chat-messages");
    const welcome = document.getElementById("chat-welcome");
    if (!messages || !welcome) return;
    messages.replaceChildren();
    welcome.classList.toggle("hidden", conversation.length > 0);
    conversation.forEach((message) => {
      messages.append(createMessage(message.role, message.text));
    });
    if (window.lucide) window.lucide.createIcons();
    scrollToLatest();
  }

  async function sendQuestion(question, form, input, button) {
    const cleaned = question.trim();
    if (!cleaned || sending) return;
    sending = true;
    const messages = document.getElementById("chat-messages");
    const welcome = document.getElementById("chat-welcome");
    if (!messages || !welcome) {
      sending = false;
      return;
    }
    welcome.classList.add("hidden");
    conversation.push({ role: "user", text: cleaned });
    messages.append(createMessage("user", cleaned));
    const loading = createMessage("assistant", "", { loading: true });
    loading.dataset.loading = "true";
    messages.append(loading);
    button.disabled = true;
    input.disabled = true;
    if (window.lucide) window.lucide.createIcons();
    scrollToLatest();

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ question: cleaned }),
      });
      const result = await response.json().catch(() => ({}));
      loading.remove();
      if (!response.ok) {
        throw new Error(result.error || `The assistant could not answer (${response.status}).`);
      }
      const answer = String(result.answer || "The assistant returned an empty response.");
      conversation.push({ role: "assistant", text: answer });
      messages.append(createMessage("assistant", answer));
    } catch (error) {
      loading.remove();
      const message = error.message || "The assistant is temporarily unavailable.";
      conversation.push({ role: "assistant", text: message });
      messages.append(createMessage("assistant", message));
      window.StudentIQ.toast(message, "error");
    } finally {
      sending = false;
      button.disabled = false;
      input.disabled = false;
      input.value = "";
      input.style.height = "auto";
      input.focus();
      if (window.lucide) window.lucide.createIcons();
      scrollToLatest();
    }
  }

  window.initStudentIQChat = function initStudentIQChat() {
    const form = document.getElementById("chat-form");
    const input = document.getElementById("chat-input");
    const button = document.getElementById("send-button");
    if (!form || !input || !button || form.dataset.initialized) return;
    form.dataset.initialized = "true";
    renderConversation();

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      sendQuestion(input.value, form, input, button);
    });
    input.addEventListener("input", () => {
      input.style.height = "auto";
      input.style.height = `${Math.min(input.scrollHeight, 125)}px`;
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        form.requestSubmit();
      }
    });
    document.querySelectorAll(".suggestion-card[data-question]").forEach((card) => {
      card.addEventListener("click", () => {
        sendQuestion(card.dataset.question, form, input, button);
      });
    });
    document.getElementById("clear-chat")?.addEventListener("click", async () => {
      if (!conversation.length) {
        window.StudentIQ.toast("There is no conversation to clear.");
        return;
      }
      if (!window.confirm("Clear this conversation? This cannot be undone.")) return;
      try {
        const response = await fetch("/api/clear-chat", { method: "POST" });
        if (!response.ok) throw new Error("The conversation could not be cleared.");
        conversation.length = 0;
        renderConversation();
        window.StudentIQ.toast("Conversation cleared.");
      } catch (error) {
        window.StudentIQ.toast(error.message, "error");
      }
    });
  };
})();
