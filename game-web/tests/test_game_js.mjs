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
} = {}) {
  const document = new FakeDocument();
  document.typewriterElements.push(...typewriterElements);
  document.printElements.push(...printElements);
  const timers = [];
  const intervals = [];
  const visits = [];
  const window = {
    location: { assign: (address) => visits.push(address) },
    matchMedia: () => ({ matches: reduceMotion }),
    setTimeout: (callback) => timers.push(callback),
    setInterval: (callback, delay) => intervals.push({ callback, delay }),
  };
  globalThis.document = document;
  globalThis.window = window;
  delete require.cache[require.resolve(GAME_SCRIPT)];
  require(GAME_SCRIPT);

  return { document, timers, intervals, visits };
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

test("the countdown drops by one each second and stops at zero", () => {
  const clock = new FakeElement("2");
  clock.dataset.secondsLeft = "2";
  const { document, intervals, visits } = loadGameScript();
  document.clocks.push(clock);

  assert.equal(intervals.length, 1);
  assert.equal(intervals[0].delay, 1000);
  const tick = intervals[0].callback;
  tick();
  assert.equal(clock.textContent, 1);
  tick();
  tick();
  assert.equal(clock.textContent, 0);
  assert.equal(clock.dataset.secondsLeft, 0);
  assert.deepEqual(visits, []);
});

function startShiftClocks(...secondsLeft) {
  const { document, intervals, visits } = loadGameScript();
  for (const seconds of secondsLeft) {
    const clock = new FakeElement("");
    clock.dataset.secondsLeft = String(seconds);
    clock.dataset.whenTimeIsUp = "/run?stamped=p1";
    document.clocks.push(clock);
  }

  return { document, visits, tick: intervals[0].callback };
}

test("the shift clock shows minutes and seconds", () => {
  const { document, tick } = startShiftClocks(66, 60, 1);

  tick();

  assert.deepEqual(
    document.clocks.map((clock) => clock.textContent),
    ["1:05", "0:59", "0:00"],
  );
});

test("both clocks together ask for the report once, a second after 0", () => {
  const { visits, tick } = startShiftClocks(1, 1);

  tick();
  assert.deepEqual(visits, []);
  tick();
  tick();
  assert.deepEqual(visits, ["/run?stamped=p1"]);
});

test("a page that arrives at 0 still asks for the report", () => {
  const { visits, tick } = startShiftClocks(0);

  tick();

  assert.deepEqual(visits, ["/run?stamped=p1"]);
});

test("a stamp on its way is answered before the report opens", () => {
  const { document, visits, tick } = startShiftClocks(0);
  document.busyElement = new FakeElement();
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
