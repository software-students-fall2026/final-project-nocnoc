// htmx does not swap 4xx and 5xx responses, so without these the player sees nothing.
function showError(message) {
  const errorBox = document.getElementById("error-box");

  // Screen readers announce an alert only if it is visible when its text changes.
  errorBox.hidden = false;
  errorBox.textContent = message;
}

function showResponseError(event) {
  showError(`Something went wrong (${event.detail.xhr.status}). Try again.`);
}

function showSendError() {
  showError("Could not reach the server. Check your connection and try again.");
}

// Only a success clears the last error. Clearing before every request would make
// the box flicker on screens that poll while the server is down.
function hideErrorAfterSuccess(event) {
  if (event.detail.successful !== true) {
    return;
  }

  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;
  errorBox.textContent = "";
}

document.addEventListener("htmx:responseError", showResponseError);
document.addEventListener("htmx:sendError", showSendError);
document.addEventListener("htmx:afterRequest", hideErrorAfterSuccess);

// The server sends the seconds left with each redraw and reveals the answer itself,
// so this count is only for show.
function tickCountdowns() {
  for (const clock of document.querySelectorAll("[data-seconds-left]")) {
    const left = Math.max(0, Number(clock.dataset.secondsLeft) - 1);
    clock.dataset.secondsLeft = left;
    clock.textContent = left;
  }
}

setInterval(tickCountdowns, 1000);
