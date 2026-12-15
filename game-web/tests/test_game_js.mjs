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

class FakeDocument {
  constructor() {
    this.listeners = {};
    this.errorBox = { hidden: true, textContent: "" };
    this.typewriterElements = [];
    this.printElements = [];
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
  const window = {
    matchMedia: () => ({ matches: reduceMotion }),
    setTimeout: (callback) => timers.push(callback),
  };
  globalThis.document = document;
  globalThis.window = window;
  delete require.cache[require.resolve(GAME_SCRIPT)];
  require(GAME_SCRIPT);

  return { document, timers };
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
