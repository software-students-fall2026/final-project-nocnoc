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
// so this count is only for show. Each clock counts down to a deadline, so a tab the
// browser paused shows the right time again as soon as it runs.
const COUNTDOWN_TICK_MS = 250;
const MS_PER_SECOND = 1000;
const SECONDS_PER_MINUTE = 60;
const countdownDeadlines = new WeakMap();
let countdownTimer = null;

function readDeadline(clock) {
  if (!countdownDeadlines.has(clock)) {
    const msLeft = Number(clock.dataset.secondsLeft) * MS_PER_SECOND;
    countdownDeadlines.set(clock, Date.now() + msLeft);
  }

  return countdownDeadlines.get(clock);
}

function formatClock(secondsLeft) {
  const minutes = Math.floor(secondsLeft / SECONDS_PER_MINUTE);
  const seconds = String(secondsLeft % SECONDS_PER_MINUTE).padStart(2, "0");

  return `${minutes}:${seconds}`;
}

function showSecondsLeft(clock) {
  const msLeft = Math.max(0, readDeadline(clock) - Date.now());
  const secondsLeft = Math.ceil(msLeft / MS_PER_SECOND);
  clock.querySelector("[data-clock-face]").textContent = formatClock(secondsLeft);
  clock.querySelector("progress").value = secondsLeft;

  return secondsLeft;
}

// The timer runs only while a clock on the screen still has time left.
function tickCountdowns() {
  const clocks = [...document.querySelectorAll("[data-seconds-left]")];
  const isCounting = clocks.map(showSecondsLeft).some((seconds) => seconds > 0);
  if (!isCounting) {
    window.clearInterval(countdownTimer);
    countdownTimer = null;
  }

  return isCounting;
}

function startCountdowns() {
  if (tickCountdowns() && countdownTimer === null) {
    countdownTimer = window.setInterval(tickCountdowns, COUNTDOWN_TICK_MS);
  }
}

const TYPEWRITER_INTERVAL_MS = 25;
const PRINT_DURATION_MS = 1200;
const typewriterElements = new WeakSet();
const printElements = new WeakSet();
const completedTypewriters = new WeakSet();
const completedPrints = new WeakSet();

function showTypewriterText(element, fullText) {
  if (completedTypewriters.has(element)) {
    return;
  }

  const nextLength = element.textContent.length + 1;
  element.textContent = fullText.slice(0, nextLength);
  if (nextLength < fullText.length) {
    window.setTimeout(
      () => showTypewriterText(element, fullText),
      TYPEWRITER_INTERVAL_MS,
    );
    return;
  }

  completedTypewriters.add(element);
}

function finishTypewriter(element, fullText) {
  element.textContent = fullText;
  completedTypewriters.add(element);
}

function addKeyboardSkip(element, fullText) {
  element.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      finishTypewriter(element, fullText);
    }
  });
}

function initializeTypewriter(element) {
  if (typewriterElements.has(element)) {
    return;
  }

  typewriterElements.add(element);
  const fullText = element.textContent;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    completedTypewriters.add(element);
    return;
  }

  element.textContent = "";
  element.setAttribute("role", "button");
  element.setAttribute("tabindex", "0");
  element.addEventListener("click", () => finishTypewriter(element, fullText));
  addKeyboardSkip(element, fullText);
  showTypewriterText(element, fullText);
}

function finishPrint(element) {
  if (completedPrints.has(element)) {
    return;
  }

  element.dataset.state = "printed";
  completedPrints.add(element);
}

function initializePrint(element) {
  if (printElements.has(element)) {
    return;
  }

  printElements.add(element);
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    finishPrint(element);
    return;
  }

  const skipButton = element.querySelector("[data-skip-print]");
  if (!skipButton) {
    finishPrint(element);
    return;
  }

  element.dataset.state = "printing";
  skipButton.addEventListener("click", () => finishPrint(element));
  window.setTimeout(() => finishPrint(element), PRINT_DURATION_MS);
}

function initializeEffects() {
  document.querySelectorAll("[data-typewriter]").forEach(initializeTypewriter);
  document.querySelectorAll("[data-print-animation]").forEach(initializePrint);
  startCountdowns();
}

document.addEventListener("htmx:afterSwap", initializeEffects);
initializeEffects();
