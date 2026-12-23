/** @file Connect the side panel to Z Product Compare and open sources in the active tab. */

const REVIEW_ORIGIN = "http://127.0.0.1:8765";
const frame = document.querySelector("#review");
const connection = document.querySelector("#connection");
const connectionMessage = document.querySelector("#connectionMessage");
const retry = document.querySelector("#retry");
let connectionId = "";
let activeRequestId = "";
const language = navigator.language.startsWith("ja") ? "ja" : "en";
const messages = {
  ja: {
    connection: "ローカルサーバーに接続できませんでした。次のコマンドを実行してから、再試行してください。",
    retry: "再試行"
  },
  en: {
    connection: "Could not connect to the local server. Run this command, then retry.",
    retry: "Retry"
  }
};

document.documentElement.lang = language;
connectionMessage.textContent = messages[language].connection;
retry.textContent = messages[language].retry;

/**
 * Reveal the review frame once it reports that its catalog has loaded.
 *
 * @returns {void} Hides the connection instructions and retry button.
 */
const showReview = () => {
  connection.hidden = true;
  frame.hidden = false;
};

/**
 * Give each frame load a distinct ID that the review page echoes in its messages.
 *
 * @returns {void} Leaves the instructions visible until the frame signals readiness.
 */
const connect = () => {
  connectionId = crypto.randomUUID();
  activeRequestId = "";
  connection.hidden = false;
  frame.hidden = true;
  frame.src = `${REVIEW_ORIGIN}/?sidepanel=1&retry=${connectionId}`;
};

/**
 * Report a tab update only while the frame is still displaying the same source.
 *
 * @param {string} requestId ID supplied by the frame for this selection.
 * @param {boolean} ok Whether the browser accepted the navigation request.
 * @param {string} [message=""] Error code or description to display on failure.
 * @returns {void} Posts the result without waiting for a reply.
 */
const sendResult = (requestId, ok, message = "") => {
  if (requestId !== activeRequestId) return;
  frame.contentWindow?.postMessage(
    { type: "zproduct:navigate-result", requestId, ok, message },
    REVIEW_ORIGIN
  );
};

/**
 * Ask the browser to open an evidence source in the active tab of the current window.
 *
 * @param {string} requestId ID of the selection that requested this tab update.
 * @param {string} value Absolute HTTP or HTTPS URL from the review frame.
 * @returns {Promise<void>} Resolves after reporting the result or discarding a stale
 *   request. The page may still be loading. Failure to post an error rejects the promise.
 */
const navigateActiveTab = async (requestId, value) => {
  try {
    const url = new URL(value);
    if (!["http:", "https:"].includes(url.protocol)) throw new Error("unsupportedUrl");
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    // A later selection can finish its tab lookup before this one does.
    if (requestId !== activeRequestId) return;
    if (tab?.id == null) throw new Error("activeTabNotFound");
    await chrome.tabs.update(tab.id, { url: url.href });
    sendResult(requestId, true);
  } catch (error) {
    sendResult(requestId, false, error instanceof Error ? error.message : String(error));
  }
};

// The same frame window can send queued messages from a document replaced by a retry.
// Accept readiness and navigation only from the current load at the configured origin.
window.addEventListener("message", (event) => {
  if (event.origin !== REVIEW_ORIGIN || event.source !== frame.contentWindow) return;
  if (event.data?.connectionId !== connectionId) return;
  if (event.data.type === "zproduct:loaded") showReview();
  if (event.data.type !== "zproduct:navigate") return;
  const { requestId, url } = event.data;
  if (typeof requestId !== "string" || !requestId) return;
  // A null URL cancels the previous lookup without changing the active tab.
  activeRequestId = requestId;
  if (typeof url === "string") void navigateActiveTab(requestId, url);
});

// Retry the local connection without reloading the extension itself.
retry.addEventListener("click", () => {
  connect();
});

connect();
