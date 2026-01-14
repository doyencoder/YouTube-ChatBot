(() => {
  const existing = document.getElementById("yt-rag-overlay");
  if (existing) return;

  const urlParams = new URLSearchParams(window.location.search);
  const initialVideoId = urlParams.get("v") || "";
  const getVideoId = (val) => {
    if (!val) return "";
    try {
      const u = new URL(val);
      if (u.hostname.includes("youtube.com")) return u.searchParams.get("v") || "";
      if (u.hostname === "youtu.be") return u.pathname.replace("/", "");
    } catch (e) {
      // not a URL, assume raw id
      return val;
    }
    return val;
  };
  let vectorStoreId = "";
  const messages = [];

  const overlay = document.createElement("div");
  overlay.id = "yt-rag-overlay";
  overlay.innerHTML = `
    <div class="yt-rag-header">
      <div>
        <strong>YouTube RAG Chat</strong>
        <div class="yt-rag-sub">Backend: http://localhost:8000</div>
      </div>
      <button id="yt-rag-close">×</button>
    </div>
    <div class="yt-rag-body">
      <div class="yt-rag-field">
        <label>Video ID</label>
        <input id="yt-rag-video" value="${initialVideoId}" placeholder="YouTube video URL or id" />
        <button id="yt-rag-index">Load this video</button>
      </div>
      <div id="yt-rag-status" class="yt-rag-status">Idle</div>
      <div id="yt-rag-messages" class="yt-rag-messages"></div>
    </div>
    <div class="yt-rag-footer">
      <input id="yt-rag-input" placeholder="Ask about this video" />
      <button id="yt-rag-send">Send</button>
    </div>
  `;
  document.body.appendChild(overlay);

  const statusEl = document.getElementById("yt-rag-status");
  const messagesEl = document.getElementById("yt-rag-messages");
  const videoInput = document.getElementById("yt-rag-video");
  const inputEl = document.getElementById("yt-rag-input");
  const closeBtn = document.getElementById("yt-rag-close");
  const indexBtn = document.getElementById("yt-rag-index");
  const sendBtn = document.getElementById("yt-rag-send");

  const setStatus = (text) => {
    if (statusEl) statusEl.textContent = text;
  };

  const renderMessages = () => {
    if (!messagesEl) return;
    const escapeHtml = (str) => str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    const formatText = (str) => {
      const escaped = escapeHtml(str);
      const withBullets = escaped.replace(/^\*\s+/gm, "• ").replace(/^-\s+/gm, "• ");
      const withoutBold = withBullets.replace(/\*\*(.+?)\*\*/g, "$1");
      const paragraphs = withoutBold.split(/\n\n+/).map(p => p.replace(/\n/g, "<br>"));
      return paragraphs.map(p => `<p>${p}</p>`).join("");
    };
    messagesEl.innerHTML = messages
      .map((m) => {
        const content = m.isLoading 
          ? '<div class="loading-dots"><span>●</span><span>●</span><span>●</span></div>' 
          : formatText(m.text);
        return `<div class="yt-rag-msg ${m.role} ${m.isLoading ? 'loading' : ''}"><div class="yt-rag-role">${m.role}</div><div>${content}</div></div>`;
      })
      .join("");
    messagesEl.scrollTop = messagesEl.scrollHeight;
  };

  const indexVideo = () => {
    const vid = getVideoId(videoInput.value.trim());
    if (!vid) {
      setStatus("Enter a video id");
      return;
    }
    setStatus("Indexing...");
    chrome.runtime.sendMessage({ type: "indexVideo", videoId: vid }, (res) => {
      if (!res) return setStatus("No response");
      if (res.status !== 200) {
        setStatus(`Index error ${res.status}`);
        return;
      }
      const data = res.data?.output || res.data;
      vectorStoreId = data.vectorStoreId || "";
      setStatus(vectorStoreId ? `Indexed. Store: ${vectorStoreId}` : "Index complete");
    });
  };

  const sendQuestion = () => {
    const q = inputEl.value.trim();
    if (!q) return;
    if (!vectorStoreId) {
      setStatus("Index a video first");
      return;
    }
    messages.push({ role: "user", text: q });
    messages.push({ role: "assistant", text: "Generating response...", isLoading: true });
    renderMessages();
    inputEl.value = "";
    setStatus("Answering...");
    chrome.runtime.sendMessage({ type: "chat", vectorStoreId, message: q }, (res) => {
      messages.pop(); // remove loading message
      if (!res) {
        setStatus("No response");
        messages.push({ role: "assistant", text: "Error: No response from server" });
        renderMessages();
        return;
      }
      if (res.status !== 200) {
        setStatus(`Chat error ${res.status}`);
        messages.push({ role: "assistant", text: "Error from backend" });
        renderMessages();
        return;
      }
      const data = res.data?.output || res.data;
      const answer = data.answer || "(no answer)";
      messages.push({ role: "assistant", text: answer });
      renderMessages();
      setStatus("Idle");
    });
  };

  indexBtn?.addEventListener("click", indexVideo);
  sendBtn?.addEventListener("click", sendQuestion);
  inputEl?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendQuestion();
  });
  closeBtn?.addEventListener("click", () => overlay.remove());

  renderMessages();
})();
