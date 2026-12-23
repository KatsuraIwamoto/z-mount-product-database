/** @file Exercise Z Product Compare controls and out-of-order replies without opening real tabs or files. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mock, test } from "node:test";
import { setImmediate as settle } from "node:timers/promises";
import { runInNewContext } from "node:vm";

const html = readFileSync(
  new URL("../src/z_mount_product_database/review.html", import.meta.url), "utf8"
);
const panelScript = readFileSync(
  new URL("../tools/z-product-compare-extension/sidepanel.js", import.meta.url), "utf8"
);
const origin = "http://127.0.0.1:8765";

/**
 * Model the properties that the page reads and writes, without simulating layout.
 *
 * @returns {EventTarget} A fresh control that receives the page's real event handlers.
 */
function control() {
  const children = [];
  return Object.assign(new EventTarget(), {
    children, value: "", textContent: "", disabled: false, hidden: false, style: {},
    append: children.push.bind(children),
    replaceChildren: children.splice.bind(children, 0, Infinity),
    classList: { toggle: mock.fn(), remove: mock.fn(), add: mock.fn() },
    scrollIntoView: mock.fn(),
    removeAttribute: mock.fn(), setAttribute: mock.fn(), scrollTo: mock.fn(), select: mock.fn(),
    /** Dispatch a click only when the control is enabled. @returns {void} */
    click() {
      if (!this.disabled) this.dispatchEvent(new Event("click"));
    }
  });
}

/**
 * Bind controls and translation keys from the shipped HTML to a fresh document.
 *
 * @returns {object} The document, controls by ID, and translatable labels by key.
 */
function createDocument() {
  const ui = {};
  const labels = {};
  const document = Object.assign(new EventTarget(), {
    documentElement: { dataset: {} },
    body: control(),
    /**
     * Keep track of elements temporarily attached during clipboard fallback.
     *
     * @returns {object} A removable control whose parent can be the document body.
     */
    createElement() {
      const node = control();
      /** Remove this temporary element if it was appended to the body. @returns {void} */
      node.remove = () => {
        const index = document.body.children.indexOf(node);
        if (index >= 0) document.body.children.splice(index, 1);
      };
      return node;
    },
    /**
     * Return the controls used during initial binding and language changes.
     *
     * @param {string} selector Attribute selector from the page.
     * @returns {object[]} Matching nodes. Title and placeholder changes are outside these tests.
     */
    querySelectorAll(selector) {
      if (selector === "[id]") return Object.values(ui);
      return selector === "[data-i18n]" ? Object.values(labels) : [];
    }
  });
  for (const [tag] of html.split("<script>")[0].matchAll(/<[^>]+>/g)) {
    const id = tag.match(/\bid="([^"]+)"/)?.[1];
    const key = tag.match(/\bdata-i18n="([^"]+)"/)?.[1];
    if (!id && !key) continue;
    const node = control();
    node.hidden = /\bhidden\b/.test(tag);
    if (id) ui[id] = Object.assign(node, { id });
    if (key) {
      node.dataset = { i18n: key };
      // Only the data-i18n attribute supplies a label in these tests.
      node.getAttribute = mock.fn((name) => name === "data-i18n" ? key : null);
      labels[key] = node;
    }
  }
  return { document, ui, labels };
}

/**
 * Hold each browser or server call until the test chooses its outcome.
 *
 * @param {object[]} calls Receives arguments and separate completion controls in call order.
 * @returns {Function} Each call returns a promise settled only by its own resolve or reject.
 */
function deferCalls(calls) {
  /**
   * Record the arguments before handing control back to the caller.
   *
   * @param {...unknown} args Parameters sent to the simulated API.
   * @returns {Promise<unknown>} Resolves with the test response or rejects with its error.
   */
  return function request(...args) {
    const { promise, resolve, reject } = Promise.withResolvers();
    calls.push({ args, resolve, reject });
    return promise;
  };
}

/**
 * Deliver a message with the sender identity checked by the receiving script.
 *
 * @param {EventTarget} receiver Window receiving the message.
 * @param {object} source Window that sent it.
 * @param {string} origin Sender's origin.
 * @param {object} data Message payload.
 * @returns {void} Runs the listener synchronously, leaving API calls pending.
 */
function message(receiver, source, origin, data) {
  receiver.dispatchEvent(Object.assign(new Event("message"), { source, origin, data }));
}

/**
 * Run the unmodified page script and optionally connect the real side panel listener.
 *
 * @param {boolean} [embedded=false] Enable the extension link for tab navigation tests.
 * @returns {object} Controls, pending API calls, and captured messages for this instance.
 * @throws {Error} A missing script or startup error prevents the page from binding its controls.
 */
function start(embedded = false) {
  const { document, ui, labels } = createDocument();
  const requests = [];
  const queries = [];
  const updates = [];
  const storage = new Map();
  const clipboard = { writeText: mock.fn() };
  const window = Object.assign(new EventTarget(), {
    location: new URL(origin),
    clearTimeout: mock.fn(), setTimeout: mock.fn()
  });
  const panel = new EventTarget();
  const frame = { contentWindow: window };
  const retry = control();
  if (embedded) {
    const nodes = { "#review": frame, "#connection": {}, "#connectionMessage": {}, "#retry": retry };
    runInNewContext(panelScript, {
      window: panel, URL, crypto, navigator: { language: "en" },
      document: { documentElement: {}, querySelector: Reflect.get.bind(null, nodes) },
      chrome: { tabs: { query: deferCalls(queries), update: deferCalls(updates) } }
    });
    window.location = new URL(frame.src);
    window.parent = panel;
    panel.postMessage = mock.fn(message.bind(null, panel, window, origin));
    window.postMessage = mock.fn(message.bind(null, window, panel, "chrome-extension://test"));
  } else {
    window.parent = window;
  }
  runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1], {
    window, document, URL, crypto, navigator: { clipboard }, fetch: deferCalls(requests),
    localStorage: {
      getItem: storage.get.bind(storage), setItem: storage.set.bind(storage),
      removeItem: storage.delete.bind(storage)
    },
    history: {
      /**
       * Record the URL that the page would put in the address bar.
       *
       * @param {null} state Unused state.
       * @param {string} title Unused title.
       * @param {URL} url New selection URL.
       * @returns {void}
       */
      replaceState(state, title, url) {
        window.location = url;
      }
    }
  });
  return {
    ui, document, labels, requests, queries, updates, window, panel, frame, retry, storage, clipboard
  };
}

/**
 * Build a small included lens with independent metadata and source URLs.
 *
 * @param {string} id Product ID and display name.
 * @param {string[]} [urls] Recorded sources. Defaults to one valid page for this product.
 * @returns {object} A catalog entry for the review page.
 */
function product(id, urls = ["https://example.org/" + id]) {
  return {
    id, dataset: "lenses", brand: "Example", productName: id, status: "included",
    reviewedOn: "2026-01-01", recordPath: id + ".json", record: { productName: id },
    researchPath: id + "-research.json", research: { decision: { status: "included", recordId: id } },
    // Preserve malformed URLs to exercise the same path as a repository under review.
    sources: urls.map((url) => ({ kind: "researchSource", url }))
  };
}

/**
 * Complete the current catalog request and let its JSON and rendering callbacks finish.
 *
 * @param {object} page Instance with a pending fetch.
 * @param {object[]} products Entries to display, in catalog order.
 * @param {string[]} [validation=[]] Diagnostics shown independently of the data.
 * @returns {Promise<void>} Resolves after the response runs through the event loop.
 *   Rejects if there is no catalog request or the fixture cannot be serialized.
 */
async function load(page, products, validation = []) {
  const request = page.requests.at(-1);
  assert.equal(request.args[0], "/api/catalog");
  request.resolve(Response.json({ products, validation }));
  await settle();
}

/**
 * Select a menu option through the change handler installed by the page.
 *
 * @param {object} select Enabled menu.
 * @param {string} value Option value to choose.
 * @returns {void}
 * @throws {AssertionError} A disabled menu cannot be changed by the reviewer.
 */
function choose(select, value) {
  assert.equal(select.disabled, false);
  select.value = value;
  select.dispatchEvent(new Event("change"));
}

/**
 * A failed catalog request must leave the side panel's connection instructions visible.
 *
 * @returns {Promise<void>} Resolves after checking both failures. Rejects if the page
 *   reveals the frame or signals readiness before it has usable catalog data.
 */
test("an embedded page never reports readiness for a failed or malformed catalog", async () => {
  for (const response of [
    Response.json({ products: [], validation: [] }, { status: 503 }),
    Response.json({ products: [] })
  ]) {
    const page = start(true);
    page.requests[0].resolve(response);
    await settle();
    assert.equal(page.frame.hidden, true);
    assert.equal(page.panel.postMessage.mock.callCount(), 0);
  }
});

/**
 * Replay readiness and navigation with the current connection ID but different senders.
 *
 * @returns {Promise<void>} Resolves after replaying the messages. Rejects if the panel
 *   reveals the frame or starts a tab lookup for the wrong sender, or ignores the right one.
 */
test("the panel accepts messages only from the review frame at the configured origin", async () => {
  const page = start(true);
  page.panel.postMessage = mock.fn();
  await load(page, [product("A")]);
  const queued = page.panel.postMessage.mock.calls;
  for (const call of queued) {
    const [data] = call.arguments;
    message(page.panel, new EventTarget(), origin, data);
    message(page.panel, page.window, "http://127.0.0.1:9000", data);
  }
  assert.equal(page.frame.hidden, true);
  assert.equal(page.queries.length, 0);

  for (const call of queued) message(page.panel, page.window, origin, call.arguments[0]);
  assert.equal(page.frame.hidden, false);
  assert.equal(page.queries.length, 1);
});

/**
 * Send navigation requests directly so the page cannot filter invalid URLs first.
 *
 * @returns {void}
 * @throws {AssertionError} The panel looks up a tab for an invalid request or skips a valid one.
 */
test("panel navigation requires a request ID and a web URL even from the review frame", () => {
  const page = start(true);
  const navigation = {
    type: "zproduct:navigate",
    connectionId: new URL(page.frame.src).searchParams.get("retry"),
    requestId: "current",
    url: "https://example.org/A"
  };
  message(page.panel, page.window, origin, { ...navigation, requestId: "" });
  message(page.panel, page.window, origin, { ...navigation, url: "file:///example" });
  assert.equal(page.queries.length, 0);

  message(page.panel, page.window, origin, navigation);
  assert.equal(page.queries.length, 1);
});

/**
 * Replay a navigation failure for the current request from different senders.
 *
 * @returns {Promise<void>} Resolves after replaying the failure. Rejects if the panel targets
 *   the wrong origin or the frame accepts a different sender or ignores its extension parent.
 */
test("the review frame accepts navigation errors only from its extension parent", async () => {
  const page = start(true);
  page.window.postMessage = mock.fn();
  await load(page, [product("A")]);
  page.queries[0].resolve([]);
  await settle();
  const [failure, targetOrigin] = page.window.postMessage.mock.calls[0].arguments;
  assert.equal(targetOrigin, origin);
  message(page.window, new EventTarget(), "chrome-extension://test", failure);
  message(page.window, page.panel, origin, failure);
  assert.equal(page.ui.statusMessage.textContent, "");

  message(page.window, page.panel, "chrome-extension://test", failure);
  assert.match(page.ui.statusMessage.textContent, /active tab/i);
});

/**
 * Retrying must discard messages that the previous document posted just before the click.
 *
 * @returns {Promise<void>} Resolves after replaying both connections' messages. Rejects
 *   if the old page can start a tab lookup or reveal the frame, or the new page cannot.
 */
test("reconnecting ignores queued navigation and readiness from the previous page", async () => {
  const page = start(true);
  const deliver = page.panel.postMessage;
  page.panel.postMessage = mock.fn();
  await load(page, [product("A")]);
  const queued = page.panel.postMessage.mock.calls;
  assert.equal(queued.length, 2);
  page.retry.click();
  for (const call of queued) deliver(...call.arguments);
  assert.equal(page.frame.hidden, true);
  assert.equal(page.queries.length, 0);

  const connectionId = new URL(page.frame.src).searchParams.get("retry");
  for (const call of queued) deliver({ ...call.arguments[0], connectionId }, "*");
  assert.equal(page.frame.hidden, false);
  assert.equal(page.queries.length, 1);
});

/**
 * Select B while A's tab lookup is pending, then answer B first.
 *
 * @returns {Promise<void>} Resolves after B's tab update is acknowledged. Rejects if
 *   the panel reveals the frame early, updates the wrong tab or URL, or also opens A.
 */
test("a late tab lookup cannot reopen a previous product", async () => {
  const page = start(true);
  assert.equal(page.frame.hidden, true);
  await load(page, [product("A"), product("B")]);
  assert.equal(page.frame.hidden, false);
  page.ui.nextProduct.click();
  page.queries[1].resolve([{ id: 2 }]);
  await settle();
  page.queries[0].resolve([{ id: 1 }]);
  await settle();
  assert.equal(page.updates.length, 1);
  const [tab, target] = page.updates[0].args;
  assert.equal(tab, 2);
  assert.equal(target.url, "https://example.org/B");
  page.updates[0].resolve();
  await settle();
  assert.equal(page.window.postMessage.mock.calls[0].arguments[0].ok, true);
});

/**
 * Switch sources while a tab update is pending and replay its failure in the frame.
 *
 * @returns {Promise<void>} Resolves after the second lookup fails. Rejects if the panel
 *   forwards the old error or the frame displays it instead of the current error.
 */
test("switching sources discards late navigation errors on both sides of the frame", async () => {
  const page = start(true);
  await load(page, [product("A", ["https://example.org/1", "https://example.org/2"])]);
  const first = page.panel.postMessage.mock.calls[0].arguments[0];
  page.queries[0].resolve([{ id: 1 }]);
  await settle();
  page.ui.nextSource.click();
  page.updates[0].reject(new Error("old failure"));
  await settle();
  assert.equal(page.window.postMessage.mock.callCount(), 0);
  message(page.window, page.panel, "chrome-extension://test", {
    type: "zproduct:navigate-result", requestId: first.requestId, ok: false, message: "old failure"
  });
  assert.equal(page.ui.statusMessage.textContent, "");
  page.queries[1].resolve([]);
  await settle();
  assert.match(page.ui.statusMessage.textContent, /active tab/i);
});

/**
 * Select a product with no usable source before the previous tab lookup finishes.
 *
 * @returns {Promise<void>} Resolves after all late lookups finish. Rejects if the tab
 *   changes, a new lookup starts, or the page fails to show the new product and URL.
 */
test("missing, malformed and non-web sources cancel pending navigation", async () => {
  for (const urls of [
    [], ["broken"], ["file:///example"], ["https:/example.org/product"],
    ["https:example.org/product"], ["https:///example.org"], ["https://example.org/a b"],
    ["https://example.org\\product"]
  ]) {
    const page = start(true);
    await load(page, [product("A"), product("B", urls)]);
    choose(page.ui.productSelect, "B");
    page.queries[0].resolve([{ id: 1 }]);
    await settle();
    assert.equal(page.queries.length, 1);
    assert.equal(page.updates.length, 0);
    assert.equal(page.ui.recordPath.value, "B.json");
    assert.equal(JSON.parse(page.ui.jsonView.textContent).productName, "B");
    assert.equal(page.ui.sourceUrl.value, urls[0] ?? "");
    if (urls.length) {
      assert.equal(page.ui.sourceSelect.children[0].textContent, "Invalid source URL");
    }
  }
});

/**
 * Load an invalid first source, switch languages and select the next source.
 *
 * @returns {Promise<void>} Resolves after the valid URL reaches the tab update. Rejects
 *   if the invalid URL navigates, blocks the panel or hides the diagnostic or labels.
 */
test("a bad first URL leaves the product and its working sources available", async () => {
  const page = start(true);
  const { ui } = page;
  await load(page, [product("A", ["broken", "https://example.org/valid"])], ["URL problem"]);
  assert.equal(page.frame.hidden, false);
  assert.equal(ui.sourceSelect.children[0].textContent, "Invalid source URL");
  assert.equal(ui.validationList.children[0].textContent, "URL problem");
  assert.equal(page.queries.length, 0);
  choose(ui.languageSelect, "ja");
  assert.equal(ui.sourceSelect.children[0].textContent, "情報源のURLが無効です");
  ui.nextSource.click();
  page.queries[0].resolve([{ id: 2 }]);
  await settle();
  assert.equal(page.updates[0].args[1].url, "https://example.org/valid");
});

/**
 * Complete B's editor request before reporting a failure for A.
 *
 * @returns {Promise<void>} Resolves after both replies. Rejects if B's success is lost.
 */
test("a VS Code response from an earlier product cannot overwrite the new status", async () => {
  const page = start();
  const { ui, requests } = page;
  await load(page, [product("A"), product("B")]);
  ui.openVSCode.click();
  ui.nextProduct.click();
  ui.openVSCode.click();
  requests[2].resolve(Response.json({}));
  await settle();
  requests[1].reject(new Error("old failure"));
  await settle();
  assert.equal(ui.statusMessage.textContent, "Opened in VS Code");
});

/**
 * Open a lens and then an adapter with the same ID to distinguish their record files.
 *
 * @returns {Promise<void>} Resolves after the adapter request succeeds. Rejects if the
 *   lens reply appears after the switch or VS Code receives the wrong file or line.
 */
test("switching datasets invalidates pending editor feedback even if the ID stays the same", async () => {
  const page = start();
  const { ui, requests } = page;
  const adapter = { ...product("shared"), dataset: "adapters", recordPath: "adapter.json" };
  await load(page, [product("shared"), adapter]);
  ui.openVSCode.click();
  choose(ui.datasetSelect, "adapters");
  requests[1].resolve(Response.json({}));
  await settle();
  assert.equal(ui.recordPath.value, "adapter.json");
  assert.equal(ui.statusMessage.textContent, "");
  ui.openVSCode.click();
  assert.equal(requests[2].args[0], "/api/open-vscode");
  assert.deepEqual(JSON.parse(requests[2].args[1].body), {
    dataset: "adapters", id: "shared", kind: "record", line: 2
  });
  requests[2].resolve(Response.json({}));
  await settle();
  assert.equal(ui.statusMessage.textContent, "Opened in VS Code");
});

/**
 * Switch to the research result, then open it twice before either request completes.
 *
 * @returns {Promise<void>} Resolves after the earlier requests settle. Rejects if the
 *   wrong file is requested or a late success replaces the most recent error.
 */
test("only the latest VS Code request for the displayed file reports its result", async () => {
  const page = start();
  const { ui, requests } = page;
  await load(page, [product("A")]);
  ui.openVSCode.click();
  choose(ui.dataKindSelect, "research");
  requests[1].resolve(Response.json({}));
  await settle();
  assert.equal(ui.statusMessage.textContent, "");
  ui.openVSCode.click();
  ui.openVSCode.click();
  assert.equal(requests[3].args[0], "/api/open-vscode");
  assert.deepEqual(JSON.parse(requests[3].args[1].body), {
    dataset: "lenses", id: "A", kind: "research", line: 1
  });
  requests[3].resolve(Response.json({ error: "current failure" }, { status: 400 }));
  await settle();
  requests[2].resolve(Response.json({}));
  await settle();
  assert.match(ui.statusMessage.textContent, /current failure/);
});

/**
 * A search result must outlast earlier navigation, editor and clipboard requests.
 *
 * @returns {Promise<void>} Resolves after checking a hit and a miss against each late
 *   response. Rejects if a reply replaces the search feedback or triggers a stale copy.
 */
test("search feedback survives a late reply from an earlier action", async () => {
  const searches = [["productName", "Search result 1 / 1"], ["missing", "No matching items"]];
  for (const action of ["navigate", "open", "copy"]) {
    for (const [query, expected] of searches) {
      const page = start(true);
      const { ui } = page;
      await load(page, [product("A")]);
      const copies = [];
      page.clipboard.writeText = deferCalls(copies);
      page.document.execCommand = mock.fn();
      if (action === "open") ui.openVSCode.click();
      if (action === "copy") ui.copyProductName.click();
      ui.recordSearch.value = query;
      ui.recordSearch.dispatchEvent(new Event("input"));
      ui.nextMatch.click();
      assert.equal(ui.statusMessage.textContent, expected);
      if (action === "navigate") page.queries[0].resolve([]);
      if (action === "open") page.requests[1].resolve(Response.json({}));
      if (action === "copy") copies[0].reject(new Error("denied"));
      await settle();
      assert.equal(ui.statusMessage.textContent, expected);
      assert.equal(page.document.execCommand.mock.callCount(), 0);
    }
  }
});

/**
 * Change the scope or dataset to an empty selection with two requests in flight.
 *
 * @returns {Promise<void>} Resolves after both replies and the disabled button clicks.
 *   Rejects if the previous product, saved ID, feedback or actions remain available.
 */
test("empty selections clear the displayed data and prevent stale actions", async () => {
  for (const [menu, value] of [["scopeSelect", "excluded"], ["datasetSelect", "adapters"]]) {
    const page = start(true);
    const { ui } = page;
    await load(page, [product("A")]);
    ui.openVSCode.click();
    choose(ui[menu], value);
    page.requests[1].resolve(Response.json({}));
    page.queries[0].resolve([{ id: 1 }]);
    await settle();
    assert.equal(ui.position.textContent, "0 / 0");
    assert.equal(ui.noProducts.hidden, false);
    assert.equal(ui.sourcePosition.textContent, "0 / 0");
    assert.equal(ui.sourceUrl.value, "");
    assert.equal(ui.recordPath.value, "");
    assert.equal(ui.jsonView.textContent, "");
    assert.equal(ui.recordRows.children.length, 0);
    assert.equal(ui.decisionSummary.children.length, 0);
    assert.equal(ui.statusMessage.textContent, "");
    assert.equal(page.window.location.searchParams.has("id"), false);
    assert.equal(page.storage.has("zproduct-review-product"), false);
    for (const button of [ui.openVSCode, ui.copyRecordPath, ui.copySourceUrl, ui.copyProductName]) {
      assert.equal(button.disabled, true);
      button.click();
    }
    assert.equal(page.requests.length, 2);
    assert.equal(page.updates.length, 0);
    assert.equal(page.clipboard.writeText.mock.callCount(), 0);
  }
});

/**
 * Change languages and retry after a network error and an incomplete response.
 *
 * @returns {Promise<void>} Resolves after loading an empty catalog. Rejects if the
 *   error disappears early, stays in the wrong language or persists after recovery.
 */
test("standalone load failures stay distinct from a successfully loaded empty catalog", async () => {
  const page = start();
  const { ui, labels } = page;
  page.requests[0].reject(new Error("offline"));
  await settle();
  // Expire any temporary notice before checking for an actionable error.
  for (const call of page.window.setTimeout.mock.calls) call.arguments[0]();
  assert.equal(ui.scopeSelect.disabled, true);
  assert.equal(ui.catalogError.hidden, false);
  assert.equal(labels.catalogLoadFailed.textContent, "Could not load the product data.");
  assert.equal(ui.noProducts.hidden, true);
  assert.equal(ui.datasetSelect.disabled, true);
  choose(ui.languageSelect, "ja");
  assert.equal(labels.catalogLoadFailed.textContent, "製品データを読み込めませんでした。");
  ui.retryCatalog.click();
  assert.equal(ui.catalogError.hidden, false);
  assert.equal(ui.retryCatalog.disabled, true);
  page.requests[1].resolve(Response.json({}));
  await settle();
  assert.equal(ui.catalogError.hidden, false);
  assert.equal(ui.noProducts.hidden, true);
  ui.retryCatalog.click();
  await load(page, []);
  assert.equal(ui.catalogError.hidden, true);
  assert.equal(ui.noProducts.hidden, false);
  assert.equal(ui.datasetSelect.disabled, false);
  assert.equal(ui.position.textContent, "0 / 0");
});

/**
 * Deny clipboard access and exercise both return values and an exception from copy.
 *
 * @returns {Promise<void>} Resolves after all fallback attempts. Rejects if a result
 *   is misreported or a temporary text area remains in the document.
 */
test("clipboard fallback reports its actual outcome and always removes the temporary control", async () => {
  const page = start();
  await load(page, [product("A")]);
  /**
   * Simulate a browser that denies clipboard access.
   *
   * @returns {Promise<never>} Always rejects with a permission error to force fallback.
   */
  page.clipboard.writeText = mock.fn(async () => {
    throw new Error("denied");
  });
  for (const result of [false, new Error("blocked"), true]) {
    // Return the browser's success flag or throw a simulated Error before cleanup.
    page.document.execCommand = mock.fn(() => {
      if (result instanceof Error) throw result;
      return result;
    });
    const before = page.document.body.children.length;
    page.ui.copyProductName.click();
    await settle();
    assert.equal(page.document.execCommand.mock.calls[0].arguments[0], "copy");
    assert.equal(page.document.body.children.length, before);
    const expected = result === true ? "Copied" : "Could not copy to the clipboard.";
    assert.equal(page.ui.statusMessage.textContent, expected);
  }
});

/**
 * Hide empty values and restore them using the same button.
 *
 * @returns {Promise<void>} Resolves after both clicks. Rejects if false, zero or an
 *   empty object disappears, or if null and the empty array do not hide and return.
 */
test("hiding null and empty arrays keeps false, zero and empty objects visible", async () => {
  const page = start();
  const entry = product("A");
  entry.record = { enabled: false, count: 0, missing: null, list: [], details: {} };
  await load(page, [entry]);
  const { ui } = page;
  ui.toggleEmpty.click();
  const fields = new Map();
  for (const row of ui.recordRows.children) {
    if (row.className === "field-row") fields.set(row.children[0].textContent, row);
  }
  for (const name of ["enabled", "count", "details"]) assert.equal(fields.get(name).hidden, false);
  for (const name of ["missing", "list"]) assert.equal(fields.get(name).hidden, true);
  ui.toggleEmpty.click();
  for (const row of fields.values()) assert.equal(row.hidden, false);
});
