import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import test from "node:test";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const GAME_SCRIPT = fileURLToPath(new URL("../static/game.js", import.meta.url));

class FakeElement {
  constructor(textContent = "") {
    this.textContent = textContent;
    this.dataset = {};
    this.listeners = {};
    this.attributes = {};
    this.skipButton = null;
    this.isFocused = false;
  }

  focus() {
    this.isFocused = true;
  }

  addEventListener(name, listener) {
    this.listeners[name] = listener;
  }

  setAttribute(name, value) {
    this.attributes[name] = value;
  }

  querySelector() {
    if (this.skipButton?.dataset.skipPrint !== undefined) {
      return this.skipButton;
    }

    return null;
  }

  dispatch(name, event = {}) {
    this.listeners[name](event);
  }
}

// A countdown as the Lounge page draws it: the digits and a progress bar inside.
class FakeClock {
  constructor(secondsLeft, { whenTimeIsUp } = {}) {
    this.dataset = { secondsLeft: String(secondsLeft) };
    this.parts = {
      "[data-clock-face]": { textContent: "" },
      progress: { value: secondsLeft },
    };
    if (whenTimeIsUp !== undefined) {
      // A shift clock: the digits only, and the page to open when time is up.
      this.dataset.whenTimeIsUp = whenTimeIsUp;
      this.parts.progress = null;
    }
  }

  querySelector(selector) {
    return this.parts[selector];
  }

  shows() {
    return [this.parts["[data-clock-face]"].textContent, this.parts.progress?.value];
  }
}

// A desk with one printout, its mat with two stamps, and the view buttons.
class FakeDesk {
  constructor({ hasPaper = true } = {}) {
    this.views = ["both", "monitor", "paper"].map((view) => {
      const button = new FakeElement();
      button.dataset.viewButton = view;
      return button;
    });
    this.stamps = [new FakeElement(), new FakeElement()];
    this.moveButton = new FakeElement();
    this.mat = this.buildMat();
    this.paper = hasPaper ? this.buildPaper() : null;
  }

  buildMat() {
    const mat = new FakeElement();
    mat.dataset.state = "empty";
    mat.papers = [];
    mat.prepend = (paper) => mat.papers.unshift(paper);
    mat.querySelectorAll = () => this.stamps;
    mat.getBoundingClientRect = () => ({ left: 100, right: 200, top: 10, bottom: 90 });
    return mat;
  }

  buildPaper() {
    const paper = new FakeElement();
    paper.dataset.printAnimation = "";
    paper.skipButton = new FakeElement();
    paper.skipButton.dataset.skipPrint = "";
    paper.style = {};
    paper.setPointerCapture = (pointerId) => (paper.pointerId = pointerId);
    paper.querySelector = (selector) =>
      selector === "[data-move-to-mat]" ? this.moveButton : paper.skipButton;
    return paper;
  }

  querySelectorAll() {
    return this.views;
  }

  querySelector(selector) {
    return selector === "[data-paper]" ? this.paper : this.mat;
  }
}

class FakeDocument {
  constructor() {
    this.listeners = {};
    this.errorBox = { hidden: true, textContent: "" };
    this.typewriterElements = [];
    this.printElements = [];
    this.clocks = [];
    this.desks = [];
    this.body = { dataset: {} };
    this.busyElement = null;
  }

  querySelector(selector) {
    assert.equal(selector, ".htmx-request, .htmx-swapping");
    return this.busyElement;
  }

  addEventListener(name, listener) {
    this.listeners[name] = listener;
  }

  getElementById() {
    return this.errorBox;
  }

  querySelectorAll(selector) {
    if (selector === "[data-typewriter]") {
      return this.typewriterElements.filter(
        (element) => element.dataset.typewriter !== undefined,
      );
    }

    if (selector === "[data-seconds-left]") {
      return this.clocks;
    }

    if (selector === "[data-desk]") {
      return this.desks;
    }

    return this.printElements.filter(
      (element) => element.dataset.printAnimation !== undefined,
    );
  }

  dispatch(name, event = {}) {
    this.listeners[name](event);
  }
}

function loadGameScript({
  reduceMotion = false,
  typewriterElements = [],
  printElements = [],
  clocks = [],
} = {}) {
  const document = new FakeDocument();
  document.typewriterElements.push(...typewriterElements);
  document.printElements.push(...printElements);
  document.clocks.push(...clocks);
  const timers = [];
  const intervals = [];
  const cleared = [];
  const visits = [];
  const window = {
    location: { assign: (address) => visits.push(address) },
    matchMedia: () => ({ matches: reduceMotion }),
    setTimeout: (callback) => timers.push(callback),
    // The id of an interval is its place in the list, counted from 1.
    setInterval: (callback, delay) => intervals.push({ callback, delay }),
    clearInterval: (id) => cleared.push(id),
  };
  globalThis.document = document;
  globalThis.window = window;
  delete require.cache[require.resolve(GAME_SCRIPT)];
  require(GAME_SCRIPT);

  return { document, timers, intervals, cleared, visits };
}

// Fakes the wall clock for one test, so a test can jump ahead in time.
function fakeTheTime(t) {
  t.mock.timers.enable({ apis: ["Date"], now: 1_000_000 });

  return (ms) => t.mock.timers.tick(ms);
}

function countRealTimers() {
  return process
    .getActiveResourcesInfo()
    .filter((resource) => resource === "Timeout").length;
}

function advanceTimers(timers) {
  while (timers.length > 0) {
    timers.shift()();
  }
}

test("response errors show their HTTP status", () => {
  const { document } = loadGameScript();

  document.dispatch("htmx:responseError", { detail: { xhr: { status: 502 } } });

  assert.equal(document.errorBox.hidden, false);
  assert.equal(document.errorBox.textContent, "Something went wrong (502). Try again.");
});

test("send errors show the connection message", () => {
  const { document } = loadGameScript();

  document.dispatch("htmx:sendError");

  assert.equal(document.errorBox.hidden, false);
  assert.equal(
    document.errorBox.textContent,
    "Could not reach the server. Check your connection and try again.",
  );
});

test("only successful requests clear the error", () => {
  const { document } = loadGameScript();
  document.dispatch("htmx:sendError");

  document.dispatch("htmx:afterRequest", { detail: { successful: false } });
  assert.equal(document.errorBox.hidden, false);

  document.dispatch("htmx:afterRequest", { detail: { successful: true } });
  assert.equal(document.errorBox.hidden, true);
  assert.equal(document.errorBox.textContent, "");
});

test("typewriter reveals one character at a time", async () => {
  const element = new FakeElement("Memo text");
  element.dataset.typewriter = "";
  const { document, timers } = await loadGameScript();
  document.typewriterElements.push(element);
  document.dispatch("htmx:afterSwap");

  assert.equal(element.textContent, "M");
  assert.equal(element.attributes.role, "button");
  assert.equal(element.attributes.tabindex, "0");
  timers.shift()();
  assert.equal(element.textContent, "Me");
  advanceTimers(timers);
  assert.equal(element.textContent, "Memo text");
});

test("clicking the typewriter reveals the remainder", async () => {
  const element = new FakeElement("Memo text");
  element.dataset.typewriter = "";
  const { document, timers } = await loadGameScript();
  document.typewriterElements.push(element);
  document.dispatch("htmx:afterSwap");

  assert.equal(element.textContent, "M");
  element.dispatch("click");
  advanceTimers(timers);
  assert.equal(element.textContent, "Memo text");
});

test("typewriter accepts keyboard skip", async () => {
  for (const key of ["Enter", " ", "x"]) {
    const element = new FakeElement("Memo text");
    element.dataset.typewriter = "";
    const { document } = await loadGameScript();
    document.typewriterElements.push(element);
    document.dispatch("htmx:afterSwap");
    let prevented = false;
    const event = { key, preventDefault: () => (prevented = true) };

    element.dispatch("keydown", event);

    if (key === "x") {
      assert.equal(element.textContent, "M");
      assert.equal(prevented, false);
    } else {
      assert.equal(element.textContent, "Memo text");
      assert.equal(prevented, true);
    }
  }
});

test("initial page content receives effects", async () => {
  const memo = new FakeElement("Memo text");
  memo.dataset.typewriter = "";
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  print.skipButton = new FakeElement();
  print.skipButton.dataset.skipPrint = "";

  const { document } = loadGameScript({
    typewriterElements: [memo],
    printElements: [print],
  });
  assert.equal(memo.textContent, "M");
  assert.equal(print.dataset.state, "printing");

  document.dispatch("htmx:afterSwap");
});

test("htmx swaps do not restart effects on existing elements", () => {
  const memo = new FakeElement("Memo text");
  memo.dataset.typewriter = "";
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  print.skipButton = new FakeElement();
  print.skipButton.dataset.skipPrint = "";

  const { document, timers } = loadGameScript({
    typewriterElements: [memo],
    printElements: [print],
  });
  timers.shift()();
  assert.equal(memo.textContent, "Me");
  const activeTimerCount = timers.length;

  document.dispatch("htmx:afterSwap");

  assert.equal(timers.length, activeTimerCount);
  assert.equal(memo.textContent, "Me");
  assert.equal(print.dataset.state, "printing");
});

test("reduced motion keeps memo text complete and skips print animation", async () => {
  const memo = new FakeElement("Memo text");
  memo.dataset.typewriter = "";
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  const { document, timers } = await loadGameScript({ reduceMotion: true });
  document.typewriterElements.push(memo);
  document.printElements.push(print);
  document.dispatch("htmx:afterSwap");

  assert.equal(memo.textContent, "Memo text");
  assert.equal(print.dataset.state, "printed");
  assert.equal(timers.length, 0);
});

test("print skip completes the animation", async () => {
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  print.skipButton = new FakeElement();
  print.skipButton.dataset.skipPrint = "";
  const { document, timers } = await loadGameScript();
  document.printElements.push(print);
  document.dispatch("htmx:afterSwap");

  assert.equal(print.dataset.state, "printing");
  print.skipButton.dispatch("click");
  advanceTimers(timers);
  assert.equal(print.dataset.state, "printed");
  assert.equal(print.isFocused, true);
});

test("print animation completes when its timer ends", async () => {
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  print.skipButton = new FakeElement();
  print.skipButton.dataset.skipPrint = "";
  const { document, timers } = await loadGameScript();
  document.printElements.push(print);
  document.dispatch("htmx:afterSwap");

  advanceTimers(timers);

  assert.equal(print.dataset.state, "printed");
});

test("print animation is disabled when its skip button is absent", async () => {
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  const { document, timers } = await loadGameScript();
  document.printElements.push(print);

  document.dispatch("htmx:afterSwap");

  assert.equal(print.dataset.state, "printed");
  assert.equal(timers.length, 0);
});

test("swapped content receives effects", async () => {
  const memo = new FakeElement("New memo");
  memo.dataset.typewriter = "";
  const print = new FakeElement();
  print.dataset.printAnimation = "";
  print.skipButton = new FakeElement();
  print.skipButton.dataset.skipPrint = "";
  const { document } = await loadGameScript();
  document.typewriterElements.push(memo);
  document.printElements.push(print);

  document.dispatch("htmx:afterSwap");

  assert.equal(memo.textContent, "N");
  assert.equal(print.dataset.state, "printing");
});

test("reduced motion disables print keyframes in CSS", async () => {
  const stylesheet = await readFile(
    new URL("../static/game.css", import.meta.url),
    "utf8",
  );

  assert.match(stylesheet, /prefers-reduced-motion: reduce/);
  assert.match(
    stylesheet,
    /\[data-print-animation\]\[data-state="printing"\]\s*{\s*animation: none;/,
  );
});

test("the countdown shows minutes and seconds from the server's time", (t) => {
  fakeTheTime(t);
  const clock = new FakeClock(75);

  loadGameScript({ clocks: [clock] });

  assert.deepEqual(clock.shows(), ["1:15", 75]);
});

test("a clock counts to its deadline, so a paused tab catches up", (t) => {
  const waitMs = fakeTheTime(t);
  const clock = new FakeClock(30);
  const { intervals } = loadGameScript({ clocks: [clock] });
  assert.equal(intervals.length, 1);
  assert.equal(intervals[0].delay, 250);

  waitMs(12_500);
  intervals[0].callback();

  assert.deepEqual(clock.shows(), ["0:18", 18]);
});

test("the countdown never goes below zero and then stops its timer", (t) => {
  const waitMs = fakeTheTime(t);
  const clock = new FakeClock(2);
  const { intervals, cleared } = loadGameScript({ clocks: [clock] });

  waitMs(5_000);
  intervals[0].callback();

  assert.deepEqual(clock.shows(), ["0:00", 0]);
  assert.deepEqual(cleared, [1]);
});

test("the timer runs only while a clock with time left is on screen", (t) => {
  fakeTheTime(t);
  const { document, intervals } = loadGameScript();
  assert.equal(intervals.length, 0);

  document.clocks.push(new FakeClock(0));
  document.dispatch("htmx:afterSwap");
  assert.equal(intervals.length, 0);

  document.clocks.push(new FakeClock(5));
  document.dispatch("htmx:afterSwap");
  document.dispatch("htmx:afterSwap");
  assert.equal(intervals.length, 1);
});

test("a redrawn clock counts from the server's new time", (t) => {
  const waitMs = fakeTheTime(t);
  const { document, intervals } = loadGameScript({ clocks: [new FakeClock(30)] });
  waitMs(10_000);
  const redrawn = new FakeClock(25);

  document.clocks.splice(0, 1, redrawn);
  document.dispatch("htmx:afterSwap");
  intervals[0].callback();

  assert.deepEqual(redrawn.shows(), ["0:25", 25]);
});

test("a clock that runs out lets a later clock start a new timer", (t) => {
  const waitMs = fakeTheTime(t);
  const { document, intervals, cleared } = loadGameScript({
    clocks: [new FakeClock(1)],
  });
  waitMs(1_000);
  intervals[0].callback();

  document.clocks.splice(0, 1, new FakeClock(20));
  document.dispatch("htmx:afterSwap");

  assert.deepEqual(cleared, [1]);
  assert.equal(intervals.length, 2);
});

function startShiftClocks(t, ...secondsLeft) {
  const waitMs = fakeTheTime(t);
  const clocks = secondsLeft.map(
    (seconds) => new FakeClock(seconds, { whenTimeIsUp: "/run?stamped=p1" }),
  );
  const { document, intervals, cleared, visits } = loadGameScript({ clocks });

  return { document, clocks, cleared, visits, waitMs, tick: intervals[0].callback };
}

test("the shift clock shows minutes and seconds and has no bar", (t) => {
  const { clocks } = startShiftClocks(t, 66, 60, 1);

  assert.deepEqual(
    clocks.map((clock) => clock.shows()),
    [
      ["1:06", undefined],
      ["1:00", undefined],
      ["0:01", undefined],
    ],
  );
});

test("both shift clocks together ask for the report once, a second after 0", (t) => {
  const { visits, cleared, waitMs, tick } = startShiftClocks(t, 1, 1);

  waitMs(1_000);
  tick();
  assert.deepEqual(visits, []);
  waitMs(1_000);
  tick();
  tick();
  assert.deepEqual(visits, ["/run?stamped=p1"]);
});

test("a shift page that arrives at 0 still asks for the report", (t) => {
  const { visits, waitMs, tick } = startShiftClocks(t, 0);

  waitMs(1_000);
  tick();

  assert.deepEqual(visits, ["/run?stamped=p1"]);
});

test("a stamp on its way is answered before the report opens", (t) => {
  const { document, visits, waitMs, tick } = startShiftClocks(t, 0);
  document.busyElement = new FakeElement();
  waitMs(1_000);
  tick();
  assert.deepEqual(visits, []);

  document.busyElement = null;
  tick();
  assert.deepEqual(visits, ["/run?stamped=p1"]);
});

// A real timer that never stops keeps Node running, so the test step never ends.
test("loading the script starts no real timer", () => {
  const before = countRealTimers();

  loadGameScript();

  assert.equal(countRealTimers(), before);
});

function openDesk(options) {
  const desk = new FakeDesk(options);
  const { document, timers } = loadGameScript();
  document.desks.push(desk);
  if (desk.paper !== null) {
    document.printElements.push(desk.paper);
  }
  document.dispatch("htmx:afterSwap");

  return { document, desk, timers };
}

function pointAt(clientX, clientY, button = null) {
  const target = { closest: () => button };
  return { clientX, clientY, pointerId: 7, isPrimary: true, button: 0, target };
}

function areStampsDisabled(desk) {
  return desk.stamps.map((stamp) => stamp.disabled);
}

test("a printed paper follows the pointer and lands on the mat", () => {
  const { desk, timers } = openDesk();
  advanceTimers(timers);
  assert.deepEqual(areStampsDisabled(desk), [true, true]);

  desk.paper.dispatch("pointerdown", pointAt(20, 30));
  desk.paper.dispatch("pointermove", pointAt(120, 45));
  assert.equal(desk.paper.style.transform, "translate(100px, 15px)");
  assert.equal(desk.paper.dataset.dragging, "true");
  assert.equal(desk.paper.pointerId, 7);
  desk.paper.dispatch("pointerup", pointAt(120, 45));

  assert.deepEqual(desk.mat.papers, [desk.paper]);
  assert.equal(desk.mat.dataset.state, "loaded");
  assert.deepEqual(areStampsDisabled(desk), [false, false]);
  assert.equal(desk.paper.style.transform, "");
  assert.equal(desk.paper.dataset.dragging, undefined);
});

test("a paper dropped beside the mat goes back", () => {
  const { desk, timers } = openDesk();
  advanceTimers(timers);

  for (const [x, y] of [
    [99, 50],
    [201, 50],
    [150, 9],
    [150, 91],
  ]) {
    desk.paper.dispatch("pointerdown", pointAt(20, 30));
    desk.paper.dispatch("pointermove", pointAt(x, y));
    desk.paper.dispatch("pointerup", pointAt(x, y));

    assert.equal(desk.paper.style.transform, "");
    assert.deepEqual(desk.mat.papers, []);
    assert.deepEqual(areStampsDisabled(desk), [true, true]);
  }
});

test("a cancelled drag puts the paper back", () => {
  const { desk, timers } = openDesk();
  advanceTimers(timers);
  desk.paper.dispatch("pointerdown", pointAt(20, 30));
  desk.paper.dispatch("pointermove", pointAt(150, 50));

  desk.paper.dispatch("pointercancel");
  desk.paper.dispatch("pointerup", pointAt(150, 50));

  assert.equal(desk.paper.style.transform, "");
  assert.deepEqual(desk.mat.papers, []);
});

test("a paper cannot be dragged while printing, by a button, or off the mat", () => {
  const { desk, timers } = openDesk();
  const drag = (button) => {
    desk.paper.dispatch("pointerdown", pointAt(20, 30, button));
    desk.paper.dispatch("pointermove", pointAt(150, 50));
    return desk.paper.style.transform;
  };

  assert.equal(drag(null), undefined);
  advanceTimers(timers);
  assert.equal(drag(desk.moveButton), undefined);
  desk.mat.dataset.state = "loaded";
  assert.equal(drag(null), undefined);
});

test("only the main button of the first pointer drags", () => {
  const { desk, timers } = openDesk();
  advanceTimers(timers);

  for (const other of [{ button: 2 }, { isPrimary: false }]) {
    desk.paper.dispatch("pointerdown", { ...pointAt(20, 30), ...other });
    desk.paper.dispatch("pointermove", { ...pointAt(150, 50), ...other });
    assert.equal(desk.paper.style.transform, undefined);
  }

  desk.paper.dispatch("pointerdown", pointAt(20, 30));
  desk.paper.dispatch("pointermove", pointAt(30, 30));
  const secondFinger = { ...pointAt(150, 50), pointerId: 8, isPrimary: false };
  desk.paper.dispatch("pointermove", secondFinger);
  desk.paper.dispatch("pointerup", secondFinger);
  assert.equal(desk.paper.style.transform, "translate(10px, 0px)");
  assert.deepEqual(desk.mat.papers, []);
});

function openLoadedDesk() {
  const { desk, timers } = openDesk();
  advanceTimers(timers);
  desk.moveButton.dispatch("click");
  return desk;
}

test("the pressed stamp leaves its ink and the other one lifts away", () => {
  const desk = openLoadedDesk();

  desk.stamps[1].dispatch("click");

  assert.deepEqual(
    desk.stamps.map((stamp) => stamp.dataset.state),
    ["raised", "pressed"],
  );
});

test("an accepted stamp cannot be pressed again, but a failed one can", () => {
  const desk = openLoadedDesk();
  const isDisabled = () => desk.stamps.map((stamp) => stamp.disabled);

  desk.mat.dispatch("htmx:afterRequest", { detail: { successful: false } });
  assert.deepEqual(isDisabled(), [false, false]);

  desk.mat.dispatch("htmx:afterRequest", { detail: { successful: true } });
  assert.deepEqual(isDisabled(), [true, true]);
});

test("the printing takes as long in the script as in the CSS", async () => {
  const script = await readFile(GAME_SCRIPT, "utf8");
  const css = await readFile(new URL("../static/game.css", import.meta.url), "utf8");

  const scriptMs = Number(script.match(/PRINT_DURATION_MS = (\d+);/)[1]);
  const cssSeconds = Number(css.match(/animation: print-feed (\d+)s/)[1]);

  assert.equal(scriptMs, cssSeconds * 1000);
});

test("the move button works without dragging", () => {
  const { desk, timers } = openDesk();
  advanceTimers(timers);

  desk.moveButton.dispatch("click");

  assert.deepEqual(desk.mat.papers, [desk.paper]);
  assert.deepEqual(areStampsDisabled(desk), [false, false]);
  assert.equal(desk.paper.isFocused, true);
});

test("the view buttons switch between the monitor and the paper", () => {
  const { document, desk } = openDesk({ hasPaper: false });
  const pressed = () => desk.views.map((button) => button.attributes["aria-pressed"]);
  assert.equal(document.body.dataset.view, "both");
  assert.deepEqual(pressed(), ["true", "false", "false"]);

  desk.views[2].dispatch("click");

  assert.equal(document.body.dataset.view, "paper");
  assert.deepEqual(pressed(), ["false", "false", "true"]);
});

test("a swap elsewhere keeps the desk as it is, and a new desk shows both", () => {
  const { document, desk } = openDesk();
  desk.moveButton.dispatch("click");
  desk.views[1].dispatch("click");

  document.dispatch("htmx:afterSwap");
  assert.equal(document.body.dataset.view, "monitor");
  assert.deepEqual(areStampsDisabled(desk), [false, false]);

  document.desks.push(new FakeDesk({ hasPaper: false }));
  document.dispatch("htmx:afterSwap");
  assert.equal(document.body.dataset.view, "both");
});
