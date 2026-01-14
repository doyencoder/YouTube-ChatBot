const BASE_URL = "http://localhost:8000";

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === "indexVideo") {
    fetch(`${BASE_URL}/routines/index/invoke`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input: { videoId: request.videoId } })
    })
      .then(async (res) => ({ status: res.status, data: await res.json() }))
      .then((payload) => sendResponse(payload))
      .catch((err) => sendResponse({ status: 500, error: String(err) }));
    return true;
  }

  if (request.type === "chat") {
    fetch(`${BASE_URL}/routines/chat/invoke`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input: { vectorStoreId: request.vectorStoreId, message: request.message } })
    })
      .then(async (res) => ({ status: res.status, data: await res.json() }))
      .then((payload) => sendResponse(payload))
      .catch((err) => sendResponse({ status: 500, error: String(err) }));
    return true;
  }
});
