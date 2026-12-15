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
  constructor(secondsLeft) {
    this.dataset = { secondsLeft: String(secondsLeft) };
    this.parts = {
      "[data-clock-face]": { textContent: "" },
      progress: { value: secondsLeft },
    };
  }

  querySelector(selector) {
    return this.parts[selector];
  }

  shows() {
    return [this.parts["[data-clock-face]"].textContent, this.parts.progress.value];
  }
}

class FakeDocument {
  constructor() {
    this.listeners = {};
    this.errorBox = { hidden: true, textContent: "" };
    this.typewriterElements = [];
    this.printElements = [];
    this.clocks = [];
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
  const window = {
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

  return { document, timers, intervals, cleared };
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

// A real timer that never stops keeps Node running, so the test step never ends.
test("loading the script starts no real timer", () => {
  const before = countRealTimers();

  loadGameScript();

  assert.equal(countRealTimers(), before);
});
