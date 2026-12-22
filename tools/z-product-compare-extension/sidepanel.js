/** @file Connect the side panel to Z Product Compare and open sources in the active tab. */

const REVIEW_ORIGIN = "http://127.0.0.1:8765";
const frame = document.querySelector("#review");
const connection = document.querySelector("#connection");
const connectionMessage = document.querySelector("#connectionMessage");
const retry = document.querySelector("#retry");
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
 * Start a new frame load with a timestamp so retrying changes the URL.
 *
 * @returns {void} Leaves the instructions visible until the frame signals readiness.
 */
const connect = () => {
  connection.hidden = false;
  frame.hidden = true;
  frame.src = `${REVIEW_ORIGIN}/?sidepanel=1&retry=${Date.now()}`;
};

/**
 * Report a tab update to the local review frame if it is still available.
 *
 * @param {boolean} ok Whether the browser accepted the navigation request.
 * @param {string} [message=""] Error code or description to display on failure.
 * @returns {void} Posts the result without waiting for a reply.
 */
const sendResult = (ok, message = "") => {
  frame.contentWindow?.postMessage(
    { type: "zproduct:navigate-result", ok, message },
    REVIEW_ORIGIN
  );
};

/**
 * Ask the browser to open an evidence source in the active tab of the current window.
 *
 * @param {string} value Absolute HTTP or HTTPS URL from the review frame.
 * @returns {Promise<void>} Resolves after reporting the tab update or a URL or browser error.
 *   The destination may still be loading. A failure to post the error report rejects the promise.
 */
const navigateActiveTab = async (value) => {
  try {
    const url = new URL(value);
    if (!["http:", "https:"].includes(url.protocol)) throw new Error("unsupportedUrl");
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) throw new Error("activeTabNotFound");
    await chrome.tabs.update(tab.id, { url: url.href });
    sendResult(true);
  } catch (error) {
    sendResult(false, error instanceof Error ? error.message : String(error));
  }
};

// Only the embedded page at the configured origin may reveal the frame or request navigation.
// Tab updates run asynchronously and send their own result messages.
window.addEventListener("message", (event) => {
  if (event.origin !== REVIEW_ORIGIN || event.source !== frame.contentWindow) return;
  if (event.data?.type === "zproduct:loaded") showReview();
  if (event.data?.type === "zproduct:navigate") navigateActiveTab(event.data.url);
});

// Retry the local connection without reloading the extension itself.
retry.addEventListener("click", () => {
  connect();
});

connect();
