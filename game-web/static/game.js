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
// The server rounds the time up, so a shift clock waits one more second at 0.
const REPORT_WAIT_MS = 1000;
const countdownDeadlines = new WeakMap();
let countdownTimer = null;
let hasAskedForReport = false;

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
  const bar = clock.querySelector("progress");
  if (bar !== null) {
    bar.value = secondsLeft;
  }

  return secondsLeft;
}

// A stamp still on its way goes first, or its notice would be lost.
function askForReportWhenDue(clock) {
  const isDue = Date.now() >= readDeadline(clock) + REPORT_WAIT_MS;
  const isBusy = document.querySelector(".htmx-request, .htmx-swapping") !== null;
  if (isDue && !isBusy && !hasAskedForReport) {
    hasAskedForReport = true;
    window.location.assign(clock.dataset.whenTimeIsUp);
  }

  return !hasAskedForReport;
}

// A shift clock keeps the timer going until it has asked for the report.
function tickClock(clock) {
  const secondsLeft = showSecondsLeft(clock);
  if (clock.dataset.whenTimeIsUp === undefined) {
    return secondsLeft > 0;
  }

  return askForReportWhenDue(clock);
}

// The timer runs only while a clock on the screen still has something to do.
function tickCountdowns() {
  const clocks = [...document.querySelectorAll("[data-seconds-left]")];
  const isCounting = clocks.map(tickClock).some(Boolean);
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
// The same time as the print-feed animation in game.css.
const PRINT_DURATION_MS = 2000;
const typewriterElements = new WeakSet();
const printElements = new WeakSet();
const completedTypewriters = new WeakSet();
const completedPrints = new WeakSet();
const deskElements = new WeakSet();
const dragStarts = new WeakMap();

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
  skipButton.addEventListener("click", () => {
    finishPrint(element);
    element.focus();
  });
  window.setTimeout(() => finishPrint(element), PRINT_DURATION_MS);
}

function chooseView(desk, view) {
  document.body.dataset.view = view;
  for (const button of desk.querySelectorAll("[data-view-button]")) {
    button.setAttribute("aria-pressed", String(button.dataset.viewButton === view));
  }
}

function setStampsDisabled(mat, isDisabled) {
  for (const stamp of mat.querySelectorAll("[data-stamp]")) {
    stamp.disabled = isDisabled;
  }
}

function pressStamp(pressed, mat) {
  for (const stamp of mat.querySelectorAll("[data-stamp]")) {
    stamp.dataset.state = stamp === pressed ? "pressed" : "raised";
  }
}

function placeOnMat(paper, mat) {
  mat.prepend(paper);
  mat.dataset.state = "loaded";
  setStampsDisabled(mat, false);
}

function isOver(event, element) {
  const box = element.getBoundingClientRect();
  const isInsideAcross = event.clientX >= box.left && event.clientX <= box.right;
  const isInsideDown = event.clientY >= box.top && event.clientY <= box.bottom;

  return isInsideAcross && isInsideDown;
}

function canDrag(event, paper, mat) {
  const isReady = paper.dataset.state === "printed" && mat.dataset.state === "empty";
  const isMainPress = event.isPrimary && event.button === 0;

  return isReady && isMainPress && event.target.closest("button") === null;
}

function startDrag(event, paper) {
  const { clientX, clientY, pointerId } = event;
  dragStarts.set(paper, { x: clientX, y: clientY, pointerId });
  paper.dataset.dragging = "true";
  paper.setPointerCapture(pointerId);
}

function isDragging(event, paper) {
  return dragStarts.get(paper)?.pointerId === event.pointerId;
}

function followPointer(event, paper) {
  const start = dragStarts.get(paper);
  const right = event.clientX - start.x;
  const down = event.clientY - start.y;
  paper.style.transform = `translate(${right}px, ${down}px)`;
}

function letGo(paper) {
  dragStarts.delete(paper);
  paper.style.transform = "";
  delete paper.dataset.dragging;
}

function dropPaper(event, paper, mat) {
  letGo(paper);
  if (isOver(event, mat)) {
    placeOnMat(paper, mat);
  }
}

function makeDraggable(paper, mat) {
  paper.addEventListener("pointerdown", (event) => {
    if (canDrag(event, paper, mat)) {
      startDrag(event, paper);
    }
  });
  paper.addEventListener("pointermove", (event) => {
    if (isDragging(event, paper)) {
      followPointer(event, paper);
    }
  });
  paper.addEventListener("pointerup", (event) => {
    if (isDragging(event, paper)) {
      dropPaper(event, paper, mat);
    }
  });
  paper.addEventListener("pointercancel", () => letGo(paper));
}

// Without this script the stamps stay enabled, so a paper can still be stamped.
function initializeStamping(paper, mat) {
  setStampsDisabled(mat, true);
  makeDraggable(paper, mat);
  for (const stamp of mat.querySelectorAll("[data-stamp]")) {
    stamp.addEventListener("click", () => pressStamp(stamp, mat));
  }
  // The paper stays for a moment to show the ink. A second press in that time would
  // be refused, and its answer would replace the notice.
  mat.addEventListener("htmx:afterRequest", (event) => {
    setStampsDisabled(mat, event.detail.successful);
  });
  paper.querySelector("[data-move-to-mat]").addEventListener("click", () => {
    placeOnMat(paper, mat);
    // The button just pressed is now hidden. Focus goes to the paper and not to a
    // stamp, because holding Enter would press that stamp.
    paper.focus();
  });
}

function initializeDesk(desk) {
  if (deskElements.has(desk)) {
    return;
  }

  deskElements.add(desk);
  for (const button of desk.querySelectorAll("[data-view-button]")) {
    button.addEventListener("click", () => chooseView(desk, button.dataset.viewButton));
  }
  chooseView(desk, "both");
  const paper = desk.querySelector("[data-paper]");
  if (paper !== null) {
    initializeStamping(paper, desk.querySelector("[data-stamp-mat]"));
  }
}

function initializeEffects() {
  document.querySelectorAll("[data-typewriter]").forEach(initializeTypewriter);
  document.querySelectorAll("[data-print-animation]").forEach(initializePrint);
  document.querySelectorAll("[data-desk]").forEach(initializeDesk);
  startCountdowns();
}

document.addEventListener("htmx:afterSwap", initializeEffects);
initializeEffects();
