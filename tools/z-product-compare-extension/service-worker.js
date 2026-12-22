/** @file Configure the Z Product Compare toolbar action to open the side panel. */

// On install or update, request the panel setting without awaiting the browser response.
chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
});
