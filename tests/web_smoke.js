// SPDX-License-Identifier: GPL-3.0-or-later
// Tests the Android and Windows app. Needs a (hidden) display:
//   python3 -I tools/export_web.py && electron tests/web_smoke.js
const { app, BrowserWindow, ipcMain } = require("electron");
const fs = require("fs"), os = require("os"), path = require("path"), W = path.join(__dirname, "..", "mobile", "www");
app.setPath("userData", fs.mkdtempSync(path.join(os.tmpdir(), "sonakids2-")));
ipcMain.on("reader", e => { e.returnValue = false; });
app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 420, height: 820, webPreferences: { preload: path.join(__dirname, "../windows/app/preload.js") } });
  const errors = [];
  win.webContents.on("console-message", e => { if (e.level === "error" || e.level === "warning") errors.push(e.message); });
  const helpers = `
      const btns = () => [...document.querySelectorAll("#main button")].filter(b => !b.hidden);
      const find = t => btns().find(b => b.firstChild.textContent === t) || btns().find(b => b.firstChild.textContent.startsWith(t));
      const trail = [];
      const go = t => { const b = find(t); trail.push(t + "@" + document.title.split(" - ")[0]); if (!b) throw new Error("no button " + t + " on " + document.title + " after " + trail.slice(-6).join(" > ")); b.click(); };
      const ok = (c, m) => { if (!c) throw new Error(m); };
      const tick = ms => new Promise(r => setTimeout(r, ms));
      const until = async f => { for (let n = 0; n < 100 && !f(); n++) await tick(50); ok(f(), "waited too long on " + document.title); };
      const box = n => document.querySelectorAll("#main input")[n];
      const lum = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
      const back = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/^rgba.*, 0\\)$/.test(c)) return c; } return "rgb(255,255,255)"; };
      let pages = 0;
      const looks = () => { pages++; for (const e of document.querySelectorAll("#main button,#main p,#main h1,#main legend,#main label,#main li")) {
        if (!e.offsetParent) continue;
        const [x, y] = [lum(getComputedStyle(e).color), lum(back(e))].sort((m, n) => n - m);
        ok((x + .05) / (y + .05) >= 7, "low contrast " + document.title + " " + e.outerHTML.slice(0, 60));
        if (e.matches("button,label.opt")) ok(e.getBoundingClientRect().height >= 48, "too small " + e.outerHTML.slice(0, 60));
      }
        ok(document.activeElement && document.activeElement !== document.body, "no focus on " + document.title);
        ok(document.documentElement.scrollWidth <= innerWidth + 1, "too wide: " + document.title);
        for (const i of document.querySelectorAll("input")) ok(i.closest("label"), "no label"); };`;
  const run = code => win.webContents.executeJavaScript("(async () => {" + helpers + code + "})()");
  let out;
  try {
    await win.loadFile(path.join(W, "index.html"));
    out = await run(`looks(); go("Create a new profile"); box(0).value = "Sam"; box(1).value = box(2).value = "secret1"; go("Create profile");
      await until(() => document.title.startsWith("Home")); looks();
      go("Classic Books"); looks(); go("The Adventures of Tom Sawyer"); looks(); go("Start reading");
      await until(() => document.querySelector(".story p")); looks();
      ok(document.activeElement === find("Read aloud"), "focus on read aloud");
      go("Next page"); go("Next page"); ok(me.marks["the-adventures-of-tom-sawyer"].join() === "0,2", "bookmark");
      // Read aloud with a pretend voice: each paragraph is lit up, then the next.
      me.settings.reader = "computer"; const said = [];
      window.speechSynthesis.speak = u => { said.push(u.text); setTimeout(() => u.onend && u.onend(), 5); }; window.speechSynthesis.cancel = () => {};
      go("Read aloud"); await until(() => said.length >= 3); ok(document.querySelector(".story p.now"), "lit up"); go("Stop reading");
      const n = said.length; await tick(100); ok(said.length === n, "stopped");
      go("Take the quiz"); looks();
      for (let k = 0; k < 5; k++) { go("1. "); ok(!find("Next question") || !find("Next question").hidden || k === 4, "next"); looks(); (find("Next question") || find("See my score")).click(); }
      ok(document.title.startsWith("Quiz score"), "score"); looks(); ok(me.quizzes["the-adventures-of-tom-sawyer"].total === 5, "saved quiz");
      go("Home"); go("Grimm's Fairy Tales"); ok(btns().length > 200, "all tales"); box(0).value = "rapunzel"; box(0).dispatchEvent(new Event("input"));
      go("Rapunzel"); go("Start reading"); await until(() => document.querySelector(".story p")); ok(document.body.textContent.includes("Rapunzel"), "rapunzel");
      go("Take the quiz"); go("2. "); ok([...document.querySelectorAll("#main p")].some(p => !p.hidden && /^(Right|Not quite)/.test(p.textContent)), "answer shown");
      go("Back"); go("Back"); go("Back"); go("Dr. Seuss Quizzes"); go("The Lorax"); looks(); ok(document.body.textContent.includes("copyright"), "elsewhere");
      // Each quiz is optional: turn it off, and the quiz button goes away.
      box(0).click(); looks(); ok(!find("Take the quiz") && document.activeElement === box(0) && !box(0).checked, "quiz off");
      ok(me.quizOff.includes("seuss-the-lorax"), "quiz off saved");
      box(0).click(); ok(find("Take the quiz") && !me.quizOff.length, "quiz on");
      go("Take the quiz"); looks(); go("Back"); go("Back"); go("Back");
      // Every book in the app opens.
      let opened = 0;
      for (const b of CONTENT.books.filter(b => b.parts)) { await new Promise(r => withBook(b.id, ch => { ok(ch[0][1][0].length, b.id); opened++; r(); })); }
      go("My reading log"); looks(); ok(document.body.textContent.includes("Tom Sawyer"), "log"); go("Back");
      go("Settings"); for (const t of ["dark", "light", "", "yellow"]) { document.querySelector("input[name=theme][value='" + t + "']").click(); looks(); }
      document.querySelector("input[name=size][value=xlarge]").click(); looks(); go("Back"); looks();
      return "OK: " + pages + " pages checked, " + opened + " books opened";`);
  } catch (e) { out = "FAIL " + e.message; }
  console.log(out, errors);
  app.exit(out.startsWith("OK") && !errors.length ? 0 : 1);
});
