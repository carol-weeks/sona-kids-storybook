// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Sona Kids Storybook contributors
// Sona Kids Storybook for Android and Windows: the same library, reader and
// quizzes as the Linux version.
"use strict";
const $ = id => document.getElementById(id);
const native = window.AppNative || null;
const NAME = "Sona Kids Storybook", PASS = 60;
const BOOKS = Object.fromEntries(CONTENT.books.map(b => [b.id, b]));
const SHELF = Object.fromEntries(CONTENT.shelves.map(s => [s[0], s]));

// ---- Saving -------------------------------------------------------------
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { tell("Could not save. The storage for this app may be full."); } }
};
const readerOn = () => !!(native && native.isScreenReaderOn && native.isScreenReaderOn());
const newUser = () => ({ settings: { voice: "", reader: readerOn() ? "screen" : "computer", speech: null, rate: 1, size: "large", theme: "" }, quizzes: {}, unfinished: {}, marks: {}, last: null, quizOff: [] });
let users = store.get("users", []), user = null, me = newUser();
function loadUser(name) {
  user = name;
  const d = newUser(), s = name ? store.get("user:" + name, {}) : {};
  me = { ...d, ...s, settings: { ...d.settings, ...(s.settings || {}) } };
  if (name) store.set("last", name);
  applyLooks();
}
const quizOn = id => !(me.quizOff || []).includes(id);
function setQuiz(id, on) {  // each quiz is optional: it can be turned off for a book
  me.quizOff = (me.quizOff || []).filter(x => x !== id);
  if (!on) me.quizOff.push(id);
  save();
}
const save = () => { if (user) store.set("user:" + user, me); };
function applyLooks() { document.body.className = me.settings.theme; document.documentElement.className = me.settings.size; }
// A convenience lock for shared devices: only a salted hash is stored.
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
async function hashOf(password, salt) {
  const enc = new TextEncoder(), key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 200000 }, key, 256));
}

// ---- Speaking -----------------------------------------------------------
const speechOn = () => me.settings.speech === null ? !readerOn() : me.settings.speech;
const englishVoices = () => window.speechSynthesis ? speechSynthesis.getVoices().filter(v => /^en/i.test(v.lang)) : [];
function voice(text) {
  if (native && native.speakAs) { native.speakAs(text, me.settings.rate, 1, me.settings.voice, true); return; }
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = "en-US"; u.rate = me.settings.rate;
  u.voice = englishVoices().find(v => v.name === me.settings.voice) || null; speechSynthesis.speak(u);
}
function voiceList() {
  if (native && native.voices) return JSON.parse(native.voices()).map((v, n) => [v, "Voice " + (n + 1)]);
  return englishVoices().map(v => [v.name, v.name]);
}
function hush() { reading = 0; if (native && native.stop) native.stop(); else if (window.speechSynthesis) speechSynthesis.cancel(); }
// Read one paragraph of a book, then call done.
let reading = 0, waiting = null;
function readOne(text, done) {
  const id = "p" + (++reading);
  waiting = { id, done };
  if (native && native.read) { native.read(text, me.settings.rate, me.settings.voice, id); return; }
  if (!window.speechSynthesis) { tell("This device has no voice for reading. In Settings, choose My screen reader."); return; }
  const u = new SpeechSynthesisUtterance(text); u.lang = "en-US"; u.rate = me.settings.rate;
  u.voice = englishVoices().find(v => v.name === me.settings.voice) || null;
  u.onend = () => window.appSpoken(id);
  speechSynthesis.cancel(); speechSynthesis.speak(u);
}
window.appSpoken = id => { if (waiting && waiting.id === id && reading) { const w = waiting; waiting = null; w.done(); } };
function say(text) { if (speechOn()) voice(text); }
// tell: an important message, also shown and put in the live region for screen readers.
let flip = false, tellTimer = 0;
function tell(text) {
  flip = !flip; clearTimeout(tellTimer);
  $("status").textContent = "";
  tellTimer = setTimeout(() => { $("status").textContent = text + (flip ? " " : ""); }, 120);
  say(text);
}

// ---- Building pages -----------------------------------------------------
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-") || k === "role") e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...kids); return e;
}
const para = t => el("p", { textContent: t });
function button(text, fn, hint) {
  const b = el("button", { type: "button", onclick: () => fn() }, text);
  if (hint) b.append(el("small", { textContent: hint }));
  return b;
}
let goBack = null;
// Show a page. Focus goes to its heading, or to the first thing to press.
function page(title, back, kids, spoken, focus) {
  hush(); goBack = back; clearTimeout(tellTimer); $("status").textContent = "";
  const h = el("h1", { textContent: title, tabIndex: -1 }), m = $("main");
  m.textContent = ""; m.append(h, ...kids);
  if (back) m.append(button("Back", back));
  document.title = title + " - " + NAME;
  scrollTo(0, 0); (focus || h).focus();
  say(title + ". " + (spoken || ""));
  return h;
}
window.appBack = () => { if (goBack) { goBack(); return true; } return false; };
window.appPause = hush;
addEventListener("keydown", e => { if (e.key === "Escape" && goBack) { e.preventDefault(); goBack(); } });
const field = (text, type) => {
  const i = el("input", { type, maxLength: 30, autocomplete: "off", autocapitalize: type === "password" ? "off" : "words" });
  return [el("label", {}, text, i), i];
};
function options(legend, name, items, value, fn) {
  const f = el("fieldset", {}, el("legend", { textContent: legend }));
  for (const [v, t] of items)
    f.append(el("label", { className: "opt" }, el("input", { type: "radio", name, value: String(v), checked: v === value, onchange: () => fn(v, t) }), t));
  return f;
}
const pts = p => p + (p === 1 ? " point" : " points");
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

// ---- Book texts, loaded when a book is opened ------------------------------
const texts = {};
window.bookLoaded = (id, chapters) => {
  texts[id] = chapters.map(c => {
    const pages = []; let cur = [], size = 0;
    for (const p of c.p) { if (cur.length && size + p.length > CONTENT.pageSize) { pages.push(cur); cur = []; size = 0; } cur.push(p); size += p.length; }
    if (cur.length) pages.push(cur);
    return [c.t, pages];
  });
};
function withBook(id, fn) {
  if (texts[id]) { fn(texts[id]); return; }
  const s = el("script", { src: "books/" + id + ".js" });
  s.onload = () => { s.remove(); fn(texts[id]); };
  s.onerror = () => tell("Sorry, this book could not be opened.");
  document.body.append(s);
}

// ---- Sign in and home ---------------------------------------------------
function signIn() {
  const last = store.get("last", null);
  loadUser(null);
  if (last) { const s = store.get("user:" + last, {}); if (s.settings) { Object.assign(me.settings, s.settings); applyLooks(); } }
  const bs = users.map(u => button("Sign in as " + u.name, () => { if (u.hash) askPassword(u); else { loadUser(u.name); home(); } }, u.hash ? "Needs a password" : ""));
  page("Sign in", null, [
    para("Welcome to " + NAME + ", a library of children's books for blind and sighted readers. Read or listen to a book, then take a quiz and earn reading points. Sign in so your place in every book and your points are saved."),
    ...bs, button("Create a new profile", createProfile), button("Continue as guest", () => { loadUser(null); home(); }, "Your place and points are not saved")
  ], "Choose your profile, create a profile, or continue as guest.");
}
function askPassword(u) {
  const [label, pw] = field("Password for " + u.name, "password");
  async function go() {
    const ok = await hashOf(pw.value, u.salt) === u.hash;
    if (!pw.isConnected) return;
    if (ok) { loadUser(u.name); home(); } else { pw.value = ""; pw.focus(); tell("That password is not correct. Please try again."); }
  }
  pw.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
  page("Sign in as " + u.name, signIn, [label, button("Sign in", go)], "Type your password.", pw);
}
function createProfile() {
  const [l1, name] = field("Your name", "text"), [l2, pw] = field("Password, optional", "password"), [l3, pw2] = field("Type the password again", "password");
  const msg = para(""); let busy = false;
  const wrong = (t, i) => { msg.textContent = t; tell(t); i.focus(); };
  async function create() {
    const n = name.value.trim(), p = pw.value;
    if (busy) return;
    if (!/[\p{L}\p{N}]/u.test(n)) return wrong("Please type a name.", name);
    if (users.some(u => u.name.toLowerCase() === n.toLowerCase())) return wrong("A profile named " + n + " already exists.", name);
    if (p !== pw2.value) return wrong("The two passwords do not match. Please try again.", pw);
    if (p && p.length < 4) return wrong("A password needs at least 4 characters.", pw);
    busy = true;
    const u = { name: n };
    if (p) { u.salt = hex(crypto.getRandomValues(new Uint8Array(16))); u.hash = await hashOf(p, u.salt); }
    users.push(u); store.set("users", users); loadUser(n); save(); home();
  }
  for (const i of [name, pw, pw2]) i.addEventListener("keydown", e => { if (e.key === "Enter") create(); });
  page("Create a new profile", signIn, [para("The password is optional. Leave both password boxes empty for no password."), l1, l2, l3, msg, button("Create profile", create)], "Type your name. The password is optional.", name);
}
const totalPoints = () => Math.round(Object.values(me.quizzes).reduce((s, q) => s + (q.points || 0), 0) * 10) / 10;
function home() {
  const who = user ? "Signed in as " + user + ". You have " + pts(totalPoints()) + "." : "Guest. Your place and points are not saved.";
  const kids = [para(who)];
  let first = null;
  if (me.last && BOOKS[me.last]) { first = button("Keep reading: " + BOOKS[me.last].title, () => read(me.last)); kids.push(first); }
  for (const [k, n, d] of CONTENT.shelves) { const b = button(n, () => shelf(k), d); kids.push(b); first = first || b; }
  kids.push(button("My reading log", log, "Your quizzes and points"), button("Settings", settings, "Voices, reading, text size and colors"),
    para(NAME + ", version " + CONTENT.version + ". Free software under the GNU GPL, version 3 or later. It comes with no warranty. The books in the app are in the public domain. Source code: github.com/carol-weeks/sona-kids-storybook"));
  page("Home", signIn, kids, who + " Choose a shelf.", first);
  $("main").lastElementChild.firstChild.textContent = "Sign out";
}

// ---- Shelves and books -------------------------------------------------------
function bookStatus(b) {
  const out = [], m = me.marks[b.id], q = me.quizzes[b.id];
  if (m && b.parts > 1) out.push("Reading chapter " + (m[0] + 1));
  if (q) out.push("Quiz " + q.score + " of " + q.total);
  return out.join(". ");
}
function shelf(key, text) {
  const [, name, desc] = SHELF[key];
  let books = CONTENT.books.filter(b => b.shelf === key);
  if (key === "grimm" || key === "aesop") books = books.sort((a, b) => a.title.replace(/^The /, "").localeCompare(b.title.replace(/^The /, "")));
  const [label, find] = field("Find a book by its title", "text"), found = para(""), list = el("div");
  find.value = text || "";
  const withAuthor = ["classics", "popular", "picture", "myths"].includes(key);
  function fill() {
    const words = find.value.toLowerCase().split(/\s+/).filter(Boolean), shown = books.filter(b => words.every(w => b.title.toLowerCase().includes(w)));
    list.textContent = "";
    for (const b of shown) list.append(button(b.title + (withAuthor ? ", by " + b.author : ""), () => bookPage(b.id, find.value), bookStatus(b)));
    found.textContent = shown.length + " books." + (words.length ? "" : " Type in the box to find one.");
    return shown.length;
  }
  find.addEventListener("input", () => { const n = fill(); if (find.value) tell(n + " found."); });
  fill();
  page(name, home, [para(desc + "."), label, found, list], found.textContent, text ? find : list.firstChild);
}
function bookPage(id, search, focusSwitch) {
  const b = BOOKS[id], q = me.quizzes[id], back = () => shelf(b.shelf, search);
  const quizText = q ? "Your best quiz score: " + q.score + " of " + q.total + ", " + q.percent + " percent. " + (q.percent >= PASS ? "You passed!" : "Try again to pass.") + " You earned " + pts(q.points) + "."
    : "You have not taken the quiz yet. It is worth up to " + pts(b.points) + ".";
  const kids = [para("By " + b.author + ".")];
  let first = null;
  if (b.parts) {
    if (b.from) kids.push(para("From " + b.from + "."));
    kids.push(para((b.parts > 1 ? b.parts + " chapters" : "One story") + ", about " + (Math.round(b.words / 100) * 100 || b.words).toLocaleString("en-US") + " words."));
    const m = me.marks[id];
    if (m && (m[0] || m[1])) { first = button(b.parts > 1 ? "Keep reading at chapter " + (m[0] + 1) + ", page " + (m[1] + 1) : "Keep reading at page " + (m[1] + 1), () => read(id)); kids.push(first, button("Start from the beginning", () => read(id, 0, 0))); }
    else { first = button("Start reading", () => read(id, 0, 0)); kids.push(first); }
    if (b.parts > 1) kids.push(button("Chapters", () => chapters(id)));
  } else kids.push(para(b.desc), para(CONTENT.elsewhere));
  const on = quizOn(id), qb = on ? button("Take the quiz", () => quiz(id), CONTENT.quizzes[id].length + " questions") : null;
  const box = el("input", { type: "checkbox", checked: on, onchange: e => { setQuiz(id, e.target.checked); bookPage(id, search, true); tell("Quiz turned " + (e.target.checked ? "on" : "off") + " for this book."); } });
  const sw = el("label", { className: "opt" }, box, "Have a quiz for this book");
  const said = on ? quizText : "The quiz is turned off for this book.";
  kids.push(para(said));
  if (qb) kids.push(qb);
  kids.push(sw);
  page(b.title, back, kids, said, focusSwitch ? box : (first || qb || box));
}
function chapters(id) {
  withBook(id, chs => {
    const m = me.marks[id] || [0, 0], bs = chs.map(([t], n) => button(t, () => read(id, n, 0)));
    page("Chapters of " + BOOKS[id].title, () => bookPage(id), bs, "", bs[Math.min(m[0], bs.length - 1)]);
  });
}

// ---- Reading -----------------------------------------------------------------
function read(id, chapter, pageNo) {
  withBook(id, chs => {
    const b = BOOKS[id], m = me.marks[id] || [0, 0];
    let c = Math.max(0, Math.min(chapter === undefined ? m[0] : chapter, chs.length - 1));
    let p = Math.max(0, Math.min(pageNo === undefined ? m[1] : pageNo, chs[c][1].length - 1));
    const where = para(""), story = el("div", { className: "story", tabIndex: -1, role: "region", "aria-label": "Story text" });
    const readB = button("Read aloud", aloud, "Read the book aloud, page after page"), nextB = button("Next page", () => move(1)), prevB = button("Previous page", () => move(-1));
    const quizB = quizOn(id) ? button("Take the quiz", () => quiz(id)) : null;
    const theEnd = t => { if (quizB) { tell(t + " Now you can take the quiz."); quizB.focus(); } else tell(t); };
    function show(say) {
      const [title, pages] = chs[c];
      head.textContent = title;
      story.textContent = ""; for (const t of pages[p]) story.append(para(t));
      let info = "Page " + (p + 1) + " of " + pages.length;
      if (chs.length > 1) info = "Chapter " + (c + 1) + " of " + chs.length + ". " + info;
      where.textContent = info + ".";
      prevB.disabled = c === 0 && p === 0;
      me.marks[id] = [c, p]; me.last = id; save();
      if (say) tell(info + ". " + (p === 0 ? title + "." : ""));
    }
    function move(step) {
      hush(); readB.firstChild.textContent = "Read aloud";
      p += step;
      if (p >= chs[c][1].length) {
        if (c + 1 >= chs.length) { p--; theEnd("This is the end of the book."); return; }
        c++; p = 0;
      } else if (p < 0) { if (c === 0) { p = 0; return; } c--; p = chs[c][1].length - 1; }
      show(true);
    }
    function aloud() {
      if (reading) { hush(); readB.firstChild.textContent = "Read aloud"; tell("Stopped."); return; }
      if (me.settings.reader === "screen") { story.focus(); tell("The story text has the focus. Use your screen reader to read it. The Next page button is after the story."); return; }
      readB.firstChild.textContent = "Stop reading";
      let n = 0;
      const step = () => {
        const paras = story.querySelectorAll("p");
        if (n >= paras.length) {  // the next page, or the next chapter
          if (p + 1 < chs[c][1].length) p++; else if (c + 1 < chs.length) { c++; p = 0; } else { reading = 0; readB.firstChild.textContent = "Read aloud"; theEnd("The end."); return; }
          show(false); n = 0; scrollTo(0, 0); step(); return;
        }
        paras.forEach((x, k) => x.classList.toggle("now", k === n));
        paras[n].scrollIntoView({ block: "nearest" });
        readOne(paras[n].textContent, () => { n++; step(); });
      };
      step();
    }
    const kids = [where, story, el("div", { className: "row" }, readB, nextB, prevB)];
    if (chs.length > 1) kids.push(button("Chapters", () => chapters(id)));
    if (quizB) kids.push(quizB);
    const head = page(chs[c][0], () => bookPage(id), kids, "", readB);
    document.title = b.title + " - " + NAME;
    show(false);
    tell(b.title + ". " + chs[c][0] + ". " + where.textContent);
    $("main").onkeydown = e => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.target.tagName === "INPUT") return;
      if (e.key === "PageDown" || (e.key === "ArrowRight" && e.target !== story)) { e.preventDefault(); move(1); }
      else if (e.key === "PageUp" || (e.key === "ArrowLeft" && e.target !== story)) { e.preventDefault(); move(-1); }
    };
  });
}

// ---- Quizzes, as in the reading program at school -------------------------------
function makeQuiz(id) {
  return shuffle(CONTENT.quizzes[id].map(([q, right, ...wrong]) => { const c = shuffle([right, ...wrong]); return [q, c, c.indexOf(right)]; }));
}
function quiz(id) {
  const b = BOOKS[id], saved = me.unfinished[id], back = () => bookPage(id);
  const qs = saved ? saved.questions : makeQuiz(id);
  let i = saved ? saved.index : 0, score = saved ? saved.score : 0, welcome = saved ? "Welcome back. " : "";
  function ask() {
    const [q, choices, right] = qs[i], where = "Question " + (i + 1) + " of " + qs.length;
    const result = para(""); result.hidden = true;
    const next = button(i + 1 < qs.length ? "Next question" : "See my score", () => { i++; i < qs.length ? ask() : finish(); });
    next.hidden = true;
    let done = false;
    const bs = choices.map((t, n) => button((n + 1) + ". " + t, () => answer(n)));
    function answer(n) {
      if (done) return;
      done = true;  // one try for each question
      const text = n === right ? "Right! " + choices[right] + "." : "Not quite. The answer is: " + choices[right] + ".";
      if (n === right) score++;
      bs.forEach((x, k) => { x.setAttribute("aria-disabled", "true"); if (k === right) x.classList.add("right"); });
      if (i + 1 < qs.length) { me.unfinished[id] = { questions: qs, index: i + 1, score }; save(); }
      result.textContent = text; result.hidden = false; next.hidden = false; next.focus(); tell(text);
    }
    const qp = el("p", { textContent: q, tabIndex: -1 });
    page(b.title + " quiz", back, [para(welcome + where + "."), qp, ...bs, result, next],
      welcome + where + ". " + q + " " + choices.map((t, n) => (n + 1) + ": " + t + ".").join(" "), qp);
    welcome = "";
    $("main").onkeydown = e => {
      if (e.ctrlKey || e.altKey || e.metaKey || done) return;
      const n = "1234".indexOf(e.key);
      if (n >= 0 && n < bs.length) { e.preventDefault(); bs[n].focus(); answer(n); }
    };
  }
  function finish() {
    const total = qs.length, pct = Math.round(100 * score / total), points = Math.round(b.points * score / total * 10) / 10;
    const old = me.quizzes[id], tries = (old ? old.tries || 0 : 0) + 1;
    me.quizzes[id] = !old || pct >= old.percent ? { score, total, percent: pct, points, tries } : { ...old, tries };
    delete me.unfinished[id]; save();
    let t = "You got " + score + " out of " + total + " right. That is " + pct + " percent. " +
      (pct >= PASS ? "You passed! Great reading!" : "You need " + PASS + " percent to pass. Read it again and try once more!") + " You earned " + pts(points) + ".";
    if (!user) t += " You are a guest, so this is not saved.";
    const msg = el("p", { textContent: t, tabIndex: -1 });
    page("Quiz score", back, [msg, button("Take the quiz again", () => quiz(id)), button("Back to the book", back), button("Home", home)], t, msg);
  }
  ask();
}

// ---- Reading log and settings -------------------------------------------------
function log() {
  const qs = me.quizzes, passed = Object.values(qs).filter(q => q.percent >= PASS).length;
  let top = "You have " + pts(totalPoints()) + ". You took " + Object.keys(qs).length + " quizzes and passed " + passed + ".";
  if (!user) top = "You are a guest, so nothing is saved. " + top;
  const kids = [el("p", { textContent: top, tabIndex: -1 })];
  for (const [k, n] of CONTENT.shelves) {
    const rows = Object.entries(qs).filter(([id]) => BOOKS[id] && BOOKS[id].shelf === k);
    if (rows.length) kids.push(el("h2", { textContent: n }), el("ul", {}, ...rows.map(([id, q]) => el("li", { textContent: BOOKS[id].title + ": " + q.score + " of " + q.total + ", " + pts(q.points) + (q.percent >= PASS ? ", passed." : ".") }))));
  }
  const started = Object.keys(me.marks).filter(id => BOOKS[id] && !qs[id]).map(id => BOOKS[id].title);
  if (started.length) kids.push(para("Books you have started: " + started.join(", ") + "."));
  page("My reading log", home, kids, top, kids[0]);
}
function settings() {
  const s = me.settings, set = (k, v) => { s[k] = v; save(); applyLooks(); };
  const check = el("label", { className: "opt" }, el("input", { type: "checkbox", checked: speechOn(), onchange: e => { set("speech", e.target.checked); tell("Built-in voice " + (e.target.checked ? "on." : "off.")); } }), "Built-in voice for menus and messages. Turn this off if you use a screen reader.");
  const kids = [
    para("Changes are saved right away."),
    el("fieldset", {}, el("legend", { textContent: "Speech" }), check),
    options("Who reads the books aloud", "reader", [["computer", "The device's voice, with the words lit up as it reads"], ["screen", "My screen reader"]], s.reader, (v, t) => { set("reader", v); tell(t + "."); }),
    el("label", {}, "Voice", el("select", { onchange: e => { set("voice", e.target.value); voice("Hello! I will read to you."); } },
      ...[["", "The device's own voice"], ...voiceList()].map(([v, t]) => el("option", { value: v, textContent: t, selected: v === s.voice })))),
    options("Voice speed", "rate", [[0.7, "Slow"], [1, "Normal"], [1.5, "Fast"], [2, "Very fast"]], s.rate, v => { set("rate", v); voice("This is the voice speed."); }),
    options("Text size", "size", [["", "Normal"], ["large", "Large"], ["xlarge", "Extra large"]], s.size, (v, t) => { set("size", v); tell(t + " text."); }),
    options("Colors", "theme", [["", "Standard"], ["dark", "White on black"], ["light", "Black on white"], ["yellow", "Yellow on black"]], s.theme, (v, t) => { set("theme", v); tell(t + "."); }),
    para("In a quiz, press 1, 2, 3 or 4 to answer. While reading, Page Down and Page Up turn the page. Escape goes back.")
  ];
  page("Settings", home, kids, "", check.firstChild);
}
signIn();
