# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Kids Storybook contributors
"""Sona Kids Storybook: a library of children's books to read and hear,
with reading quizzes. Every page puts the focus on something useful, every
message is shown on screen and also spoken or sent to the screen reader."""

import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import __version__
from .accounts import MIN_PIN, UserStore
from .common import (Progress, Settings, announce, body_label, heading,
                     make_button, make_readable, set_a11y)
from .library import ELSEWHERE, SHELF, SHELVES, Library, points_text
from .speech import Speaker, list_voices

APP_ID = "org.sona.KidsStorybook"
NAME = "Sona Kids Storybook"
PASS = 60  # percent, as in the reading program at school

HELP = ("Keyboard help. Tab and Shift Tab move between controls. Enter presses "
        "a button. Escape goes back. Hold Alt and press the underlined letter "
        "of a button to press it. While reading: Alt N is the next page, Alt P "
        "the page before, and Alt R reads aloud or stops. In a quiz, Alt 1 to "
        "Alt 4 choose an answer. F1 is this help, F5 repeats the last message, "
        "Control plus and Control minus change the text size, Control Home "
        "goes home, and Control Q quits.")

CSS = """
*:focus { outline: 3px solid #0b57d0; outline-offset: 2px; }
label:focus { box-shadow: 0 0 0 3px #0b57d0; }
textview text { padding: 6px; }
"""
THEME_COLORS = {
    "dark": ("#000000", "#ffffff", "#1a1a1a", "#ffff00", "#00ffff"),
    "light": ("#ffffff", "#000000", "#ffffff", "#000000", "#0000ff"),
    "yellow": ("#000000", "#ffff00", "#000000", "#ffff00", "#ffffff"),
}
CONTRAST_CSS = """
window, .background, box, scrolledwindow, viewport, frame, frame > border {{
    background-color: {bg}; color: {fg}; }}
label, radiobutton, checkbutton, frame > label {{ color: {fg}; }}
button {{ background-image: none; background-color: {btn}; color: {fg};
         border: 2px solid {accent}; }}
button:hover {{ background-color: {accent}; color: {bg}; }}
button:hover label {{ color: {bg}; }}
entry, textview, textview text, combobox button {{ background-color: {bg};
         color: {fg}; caret-color: {fg}; border-color: {accent}; }}
label selection, textview text selection {{ background-color: {fg}; color: {bg}; }}
*:focus {{ outline: 4px solid {focus}; outline-offset: 2px; }}
label:focus {{ box-shadow: 0 0 0 3px {focus}; }}
"""
SIZES = [("_Normal text", 16), ("_Large text", 22), ("E_xtra large text", 30)]
SPEEDS = [("_Slow", -40), ("_Normal speed", 0), ("_Fast", 40), ("_Very fast", 80)]
THEMES = [("standard", "_Standard colors"), ("dark", "_White on black"),
          ("light", "Blac_k on white"), ("yellow", "_Yellow on black")]


def esc(name):
    """A name on a button must not turn into a keyboard shortcut."""
    return name.replace("_", "__")


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=NAME)
        self.set_default_size(980, 760)
        self.lib = Library()
        self.store = UserStore()
        self.user = None
        last = self.store.last_user
        self.settings = Settings(self.store.user_dir(last) if last else None)
        self.progress = Progress(None)
        self.speaker = Speaker()
        self.apply_speech()
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.apply_style()
        Gtk.Settings.get_default().set_property("gtk-label-select-on-focus", False)

        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.box.set_border_width(20)
        self.box.set_focus_vadjustment(self.scroller.get_vadjustment())
        self.scroller.add(self.box)
        self.add(self.scroller)
        self.back = None
        self.last_message = ""
        self.reading = None  # the book being read aloud
        self.connect("key-press-event", self.on_key)
        self.connect("delete-event", lambda *_: self.flush() or False)
        self.show_all()
        GLib.idle_add(lambda: self.sign_in_page() and False)

    # -- speaking -------------------------------------------------------------
    def apply_speech(self):
        self.speaker.enabled = self.settings.get("speech")
        self.speaker.rate = self.settings.get("rate")
        self.speaker.set_voice(self.settings.get("voice"))

    def say(self, text):
        """The built-in voice only; a screen reader reads the page itself."""
        self.last_message = text
        self.speaker.say(text)

    def tell(self, text):
        """Something a screen reader would not notice by itself."""
        self.last_message = text
        if self.speaker.enabled and self.speaker.available:
            self.speaker.say(text)
        else:
            GLib.timeout_add(150, lambda: announce(self, text) and False)

    def apply_style(self):
        css = CSS + "* { font-size: %dpx; }\n" % self.settings.get("text_size")
        colors = THEME_COLORS.get(self.settings.get("theme"))
        if colors:
            bg, fg, btn, accent, focus = colors
            css += CONTRAST_CSS.format(bg=bg, fg=fg, btn=btn, accent=accent, focus=focus)
        self.css.load_from_data(css.encode("utf-8"))

    # -- pages ------------------------------------------------------------------
    def page(self, title, back, widgets, focus=None, spoken=""):
        """Show a page: a heading, its parts, and a Back button."""
        self.stop_reading()
        for child in self.box.get_children():
            self.box.remove(child)
        head = heading(title)
        self.box.pack_start(head, False, False, 0)
        for w in widgets:
            self.box.pack_start(w, False, False, 0)
        self.back = back
        if back:
            self.box.pack_start(make_button("_Back", back, "Go back. Shortcut: Escape"),
                                False, False, 0)
        self.box.show_all()
        self.set_title("%s - %s" % (title, NAME))
        self.scroller.get_vadjustment().set_value(0)
        (focus or head).grab_focus()
        self.say("%s. %s" % (title, spoken))
        return head

    def flush(self):
        self.stop_reading()
        self.settings.save()
        self.progress.save()

    def on_key(self, _w, event):
        key, ctrl = event.keyval, event.state & Gdk.ModifierType.CONTROL_MASK
        if key == Gdk.KEY_Escape and self.back:
            self.back()
            return True
        if key == Gdk.KEY_F1:
            self.tell(HELP)
            return True
        if key == Gdk.KEY_F5:
            self.tell(self.last_message)
            return True
        if ctrl and key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add,
                            Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            sizes = [s[1] for s in SIZES]
            now = self.settings.get("text_size")
            i = sizes.index(now) if now in sizes else 1
            i = max(0, min(2, i + (-1 if key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract) else 1)))
            self.settings.set("text_size", sizes[i])
            self.apply_style()
            self.tell(SIZES[i][0].replace("_", ""))
            return True
        if ctrl and key == Gdk.KEY_Home and self.user is not False and self.back:
            self.home()
            return True
        return False

    # -- sign in ------------------------------------------------------------------
    def sign_in_page(self):
        self.user = None
        self.progress = Progress(None)
        users = self.store.users
        widgets = [body_label(
            "Welcome to %s, a library of children's books for blind and sighted "
            "readers. Read or listen to a book, then take a quiz and earn reading "
            "points. Sign in so your place in every book and your points are saved."
            % NAME, True)]
        focus = None
        for u in users:
            lock = ", needs a password" if u.get("hash") else ""
            b = make_button("Sign in as %s%s" % (esc(u["name"]), lock),
                            lambda n=u["name"]: self.choose_user(n))
            widgets.append(b)
            if u["name"] == self.store.last_user or focus is None:
                focus = b
        create = make_button("_Create a new profile", self.create_page)
        widgets += [create,
                    make_button("Continue as _guest", lambda: self.signed_in(None),
                                "Your place and points are not saved"),
                    make_button("_Quit", self.quit_app)]
        self.page("Sign in", None, widgets, focus or create,
                  "Choose your profile, create a profile, or continue as guest.")

    def choose_user(self, name):
        if self.store.has_pin(name):
            self.password_page(name)
        else:
            self.signed_in(name)

    def entry(self, label, secret=False):
        e = Gtk.Entry()
        e.set_max_length(30)
        if secret:
            e.set_visibility(False)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        lab = Gtk.Label.new_with_mnemonic(label)
        lab.set_xalign(0)
        lab.set_mnemonic_widget(e)
        set_a11y(e, label.replace("_", "").rstrip(":"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.pack_start(lab, False, False, 0)
        box.pack_start(e, False, False, 0)
        return box, e

    def password_page(self, name):
        box, pw = self.entry("_Password:", True)
        msg = body_label("", True)

        def go(*_):
            if self.store.verify(name, pw.get_text()):
                self.signed_in(name)
                return
            pw.set_text("")
            msg.set_text("That password is not correct. Please try again.")
            self.tell(msg.get_text())
            pw.grab_focus()
        pw.connect("activate", go)
        self.page("Sign in as " + name, self.sign_in_page,
                  [box, msg, make_button("_Sign in", go)], pw,
                  "Type your password and press Enter.")

    def create_page(self):
        b1, name = self.entry("Your _name:")
        b2, pw = self.entry("Password, _optional:", True)
        b3, pw2 = self.entry("Type the password _again:", True)
        msg = body_label("", True)

        def go(*_):
            error = self.store.validate_new(name.get_text(), pw.get_text(), pw2.get_text())
            if error:
                msg.set_text(error)
                self.tell(error)
                name.grab_focus()
                return
            self.store.create(name.get_text().strip(), pw.get_text())
            self.signed_in(name.get_text().strip())
        name.connect("activate", lambda *_: pw.grab_focus())
        pw.connect("activate", lambda *_: pw2.grab_focus())
        pw2.connect("activate", go)
        self.page("Create a new profile", self.sign_in_page, [
            body_label("A password is optional. Leave both password boxes empty for "
                       "no password. A password needs at least %d characters." % MIN_PIN, True),
            b1, b2, b3, msg, make_button("Create profile and _sign in", go)], name,
            "Type your name. The password is optional.")

    def signed_in(self, name):
        if name:
            folder = self.store.user_dir(name)
            self.store.remember(name)
            self.user = self.store.find(name)["name"]
        else:
            folder, self.user = None, None
        self.settings = Settings(folder)
        self.progress = Progress(folder)
        self.apply_speech()
        self.apply_style()
        self.home()

    def quit_app(self):
        self.flush()
        self.get_application().quit()

    # -- home --------------------------------------------------------------------
    def total_points(self):
        return round(sum(q.get("points", 0) for q in self.progress.quizzes.values()), 1)

    def home(self):
        who = ("Signed in as %s. You have %s." % (self.user, points_text(self.total_points()))
               if self.user else "Guest. Your place and points are not saved.")
        widgets = [body_label(who, True)]
        first = None
        last = self.progress.last_book
        if last in self.lib.books:
            first = make_button("_Keep reading: " + esc(self.lib.books[last]["title"]),
                                lambda: self.read(last))
            widgets.append(first)
        for key, name, desc, _inside in SHELVES:
            b = make_button(name, lambda k=key: self.shelf_page(k), desc)
            widgets.append(b)
            first = first or b
        widgets += [
            make_button("My _reading log", self.log_page, "Your quizzes and points"),
            make_button("Se_ttings", self.settings_page, "Voices, reading, text size and colors"),
            make_button("Sign _out", self.sign_out),
            make_button("_Quit", self.quit_app, "Shortcut: Control Q"),
            body_label("%s, version %s. Free software under the GNU GPL, version 3 "
                       "or later. The books in the app are in the public domain." % (NAME, __version__))]
        self.page("Home", self.sign_out, widgets, first, who + " Choose a shelf.")

    def sign_out(self):
        self.flush()
        self.sign_in_page()

    # -- shelves and books -------------------------------------------------------
    def book_status(self, b):
        parts = []
        mark = self.progress.bookmarks.get(b["id"])
        if mark and b.get("inside") and b["parts"] > 1:
            parts.append("Reading chapter %d" % (mark[0] + 1))
        q = self.progress.quizzes.get(b["id"])
        if q:
            parts.append("Quiz %d of %d" % (q["score"], q["total"]))
        return ". ".join(parts)

    def shelf_page(self, key, text=""):
        _k, name, desc, inside = SHELF[key]
        books = sorted(self.lib.shelf(key), key=lambda b: b["title"].lstrip("The ").lower()) \
            if key in ("grimm", "aesop") else self.lib.shelf(key)
        box, find = self.entry("_Find a book by its title:")
        find.set_text(text)
        found = body_label("", True)
        listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        def fill(*_):
            for c in listbox.get_children():
                listbox.remove(c)
            words = find.get_text().lower().split()
            shown = [b for b in books if all(w in b["title"].lower() for w in words)]
            for b in shown:
                status = self.book_status(b)
                listbox.pack_start(make_button(
                    esc(b["title"]) + (", by " + b["author"] if key in ("classics", "popular", "picture", "myths") else ""),
                    lambda b=b: self.book_page(b["id"], find.get_text()),
                    status or None), False, False, 0)
            listbox.show_all()
            found.set_text("%d books." % len(shown) if words else
                           "%d books. Type in the box to find one." % len(shown))
            return len(shown)
        find.connect("changed", lambda *_: self.tell(
            "%d found." % fill()) if find.get_text() else fill())
        fill()
        self.page(name, self.home, [body_label(desc + ".", True), box, found, listbox],
                  listbox.get_children()[0] if listbox.get_children() and not text else find,
                  found.get_text())

    def book_page(self, book_id, search="", focus_switch=False):
        b = self.lib.books[book_id]
        quiz_on = self.progress.quiz_on(book_id)
        back = lambda: self.shelf_page(b["shelf"], search)  # noqa: E731
        q = self.progress.quizzes.get(book_id)
        if q:
            quiz = "Your best quiz score: %d of %d, %d percent. %s You earned %s." % (
                q["score"], q["total"], q["percent"],
                "You passed!" if q["percent"] >= PASS else "Try again to pass.",
                points_text(q["points"]))
        else:
            quiz = "You have not taken the quiz yet. It is worth up to %s." % points_text(b["points"])
        widgets = [body_label("By %s." % b["author"], True)]
        first = None
        if b.get("inside"):
            if b.get("from"):
                widgets.append(body_label("From %s." % b["from"], True))
            widgets.append(body_label("%s, about %s words." % (
                "%d chapters" % b["parts"] if b["parts"] > 1 else "One story",
                format(round(b["words"], -2) or b["words"], ",")), True))
            mark = self.progress.bookmarks.get(book_id)
            if mark and (mark[0] or mark[1]):
                first = make_button("_Keep reading at chapter %d, page %d" % (mark[0] + 1, mark[1] + 1)
                                    if b["parts"] > 1 else "_Keep reading at page %d" % (mark[1] + 1),
                                    lambda: self.read(book_id))
                widgets += [first, make_button("Start from the _beginning",
                                               lambda: self.read(book_id, 0, 0))]
            else:
                first = make_button("_Start reading", lambda: self.read(book_id, 0, 0))
                widgets.append(first)
            if b["parts"] > 1:
                widgets.append(make_button("_Chapters", lambda: self.chapters_page(book_id)))
        else:
            widgets += [body_label(b["desc"], True), body_label(ELSEWHERE, True)]
        switch = Gtk.CheckButton.new_with_mnemonic("Ha_ve a quiz for this book")
        switch.set_active(quiz_on)
        set_a11y(switch, "Have a quiz for this book",
                 "The quiz is optional. Turn it off to read without a quiz.")

        def toggled(w):
            self.progress.set_quiz(book_id, w.get_active())
            self.book_page(book_id, search, True)
            self.tell("Quiz turned on for this book." if w.get_active()
                      else "Quiz turned off for this book.")
        switch.connect("toggled", toggled)
        qb = None
        if quiz_on:
            widgets.append(body_label(quiz, True))
            qb = make_button("Take the _quiz", lambda: self.quiz(book_id),
                             "%d questions" % len(self.lib.quizzes[book_id]))
            widgets.append(qb)
        else:
            quiz = "The quiz is turned off for this book."
            widgets.append(body_label(quiz, True))
        widgets.append(switch)
        self.page(b["title"], back, widgets,
                  switch if focus_switch else (first or qb or switch), quiz)

    def chapters_page(self, book_id):
        b = self.lib.books[book_id]
        widgets = [make_button(esc(t), lambda n=n: self.read(book_id, n, 0))
                   for n, (t, _p) in enumerate(self.lib.chapters(book_id))]
        mark = self.progress.bookmarks.get(book_id, [0, 0])
        self.page("Chapters of " + b["title"], lambda: self.book_page(book_id), widgets,
                  widgets[min(mark[0], len(widgets) - 1)])

    # -- reading -----------------------------------------------------------------
    def read(self, book_id, chapter=None, page=None):
        b = self.lib.books[book_id]
        chapters = self.lib.chapters(book_id)
        mark = self.progress.bookmarks.get(book_id, [0, 0])
        ch = mark[0] if chapter is None else chapter
        pg = mark[1] if page is None else page
        ch = max(0, min(ch, len(chapters) - 1))
        pg = max(0, min(pg, len(chapters[ch][1]) - 1))
        where = body_label("", True)
        view = Gtk.TextView()
        view.set_editable(False)
        view.set_cursor_visible(True)
        view.set_wrap_mode(Gtk.WrapMode.WORD)
        view.set_accepts_tab(False)
        view.set_left_margin(10)
        view.set_right_margin(10)
        view.set_pixels_below_lines(10)
        buf = view.get_buffer()
        lit = buf.create_tag("reading", background="#ffe066", foreground="#000000")
        lit.set_property("weight", Pango.Weight.BOLD)
        set_a11y(view, "Story text", "Use the arrow keys to read")
        state = {"ch": ch, "pg": pg}

        def show(announce_it=True):
            c, p = state["ch"], state["pg"]
            title, pages = chapters[c]
            text = "\n".join(pages[p])
            buf.set_text(text)
            buf.place_cursor(buf.get_start_iter())
            head.set_markup("<b><big><big>%s</big></big></b>" % GLib.markup_escape_text(title))
            set_a11y(head, title)
            info = "Page %d of %d" % (p + 1, len(pages))
            if len(chapters) > 1:
                info = "Chapter %d of %d. %s" % (c + 1, len(chapters), info)
            where.set_text(info + ".")
            set_a11y(view, "Story text. " + info)
            prev_b.set_sensitive(c > 0 or p > 0)
            self.progress.keep_place(book_id, c, p)
            self.scroller.get_vadjustment().set_value(0)
            if announce_it:
                self.tell(info + ". " + (title + ". " if p == 0 else ""))

        def move(step):
            self.stop_reading()
            c, p = state["ch"], state["pg"]
            p += step
            if p >= len(chapters[c][1]):
                if c + 1 >= len(chapters):
                    if quiz_b:
                        self.tell("This is the end of the book. Now you can take the quiz.")
                        quiz_b.grab_focus()
                    else:
                        self.tell("This is the end of the book.")
                    return
                c, p = c + 1, 0
            elif p < 0:
                if c == 0:
                    return
                c -= 1
                p = len(chapters[c][1]) - 1
            state["ch"], state["pg"] = c, p
            show()

        def light(n):
            """Show which paragraph is being read, for those who follow along."""
            buf.remove_tag(lit, buf.get_start_iter(), buf.get_end_iter())
            start = buf.get_iter_at_line(n)
            end = start.copy()
            end.forward_to_line_end()
            buf.apply_tag(lit, start, end)
            view.scroll_to_iter(start, 0.1, False, 0, 0)

        def aloud():
            if self.reading:
                self.stop_reading()
                self.tell("Stopped.")
                return
            if self.settings.get("reader") == "screen":
                view.grab_focus()
                buf.place_cursor(buf.get_start_iter())
                self.tell("The story text has the focus. Use your screen reader to read it, "
                          "for example with the say all command. Press Alt N for the next page.")
                return
            if not self.speaker.available:
                self.tell("No computer voice is installed. In Settings, choose My screen reader.")
                return
            self.reading = book_id
            read_b.set_label("_Stop reading")
            c = state["ch"]
            pages = chapters[c][1]
            pieces, where_in = [], []
            for p in range(state["pg"], len(pages)):
                for n, para in enumerate(pages[p]):
                    pieces.append(("n", para))
                    where_in.append((p, n))

            def on_piece(i):
                GLib.idle_add(started, i)

            def started(i):
                if self.reading != book_id or state["ch"] != c:
                    return False
                p, n = where_in[i]
                if p != state["pg"]:
                    state["pg"] = p
                    show(False)
                light(n)
                return False

            def done():
                GLib.idle_add(finished)

            def finished():
                if self.reading != book_id or state["ch"] != c:
                    return False
                self.reading = None
                read_b.set_label("_Read aloud")
                if c + 1 < len(chapters):
                    state["ch"], state["pg"] = c + 1, 0
                    show(False)
                    aloud()  # go on with the next chapter
                else:
                    if quiz_b:
                        self.tell("The end. Now you can take the quiz.")
                        quiz_b.grab_focus()
                    else:
                        self.tell("The end.")
                return False
            self.speaker.tell_story(pieces, on_piece, 0, done)

        read_b = make_button("_Read aloud", aloud, "Read the book aloud, page after page. "
                             "Shortcut: Alt R")
        next_b = make_button("_Next page", lambda: move(1), "Shortcut: Alt N")
        prev_b = make_button("_Previous page", lambda: move(-1), "Shortcut: Alt P")
        quiz_b = (make_button("Take the _quiz", lambda: self.quiz(book_id))
                  if self.progress.quiz_on(book_id) else None)
        widgets = [where, view, read_b, next_b, prev_b]
        if len(chapters) > 1:
            widgets.append(make_button("_Chapters", lambda: self.chapters_page(book_id)))
        if quiz_b:
            widgets.append(quiz_b)
        head = self.page(chapters[ch][0], lambda: self.book_page(book_id), widgets, read_b)
        self.set_title("%s - %s" % (b["title"], NAME))
        show(False)
        self.tell("%s. %s %s" % (b["title"], chapters[ch][0] + ".", where.get_text()))

    def stop_reading(self):
        self.reading = None
        self.speaker.stop()

    # -- quizzes -----------------------------------------------------------------
    def quiz(self, book_id):
        b = self.lib.books[book_id]
        saved = self.progress.unfinished.get(book_id)
        if saved:
            qs, state = saved["questions"], {"i": saved["index"], "score": saved["score"]}
        else:
            qs, state = self.lib.make_quiz(book_id), {"i": 0, "score": 0}
        back = lambda: self.book_page(book_id)  # noqa: E731

        def ask(welcome=""):
            i = state["i"]
            q, choices, right = qs[i]
            result = body_label("", True)
            nxt = make_button("_Next question" if i + 1 < len(qs) else "See my _score", lambda: (
                state.update(i=i + 1), ask() if i + 1 < len(qs) else finish()))
            nxt.set_no_show_all(True)
            buttons = []

            def answer(n):
                if any(not x.get_sensitive() for x in buttons):
                    return
                ok = n == right
                if ok:
                    state["score"] += 1
                    text = "Right! " + choices[right] + "."
                else:
                    text = "Not quite. The answer is: %s." % choices[right]
                # Like the reading program: one try for each question.
                for x in buttons:
                    x.set_sensitive(False)
                result.set_text(text)
                if i + 1 < len(qs):
                    self.progress.unfinished[book_id] = {
                        "questions": qs, "index": i + 1, "score": state["score"]}
                    self.progress.save()
                nxt.show()
                nxt.grab_focus()
                self.tell(text)
            for n, c in enumerate(choices):
                buttons.append(make_button("_%d. %s" % (n + 1, esc(c)), lambda n=n: answer(n)))
            question = body_label(q, True)
            where = "Question %d of %d" % (i + 1, len(qs))
            self.page(b["title"] + " quiz", back, [body_label(welcome + where + ".", True),
                                                    question] + buttons + [result, nxt],
                      question, "%s%s. %s %s" % (welcome, where, q, " ".join(
                          "%d: %s." % (n + 1, c) for n, c in enumerate(choices))))

        def finish():
            score, total = state["score"], len(qs)
            pct = round(100 * score / total)
            points = round(b["points"] * score / total, 1)
            self.progress.record(book_id, score, total, points)
            text = "You got %d out of %d right. That is %d percent. %s You earned %s." % (
                score, total, pct,
                "You passed! Great reading!" if pct >= PASS else
                "You need %d percent to pass. Read it again and try once more!" % PASS,
                points_text(points))
            if not self.user:
                text += " You are a guest, so this is not saved."
            msg = body_label(text, True)
            self.page("Quiz score", back, [
                msg, make_button("Take the quiz _again", lambda: self.quiz(book_id)),
                make_button("Back to the _book", back),
                make_button("_Home", self.home)], msg, text)
        ask("Welcome back. " if saved else "")

    # -- reading log -------------------------------------------------------------
    def log_page(self):
        quizzes = self.progress.quizzes
        passed = sum(1 for q in quizzes.values() if q["percent"] >= PASS)
        top = "You have %s. You took %d quizzes and passed %d." % (
            points_text(self.total_points()), len(quizzes), passed)
        if not self.user:
            top = "You are a guest, so nothing is saved. " + top
        widgets = [body_label(top, True)]
        for key, name, _d, _i in SHELVES:
            rows = [(self.lib.books[k], q) for k, q in quizzes.items()
                    if k in self.lib.books and self.lib.books[k]["shelf"] == key]
            if rows:
                widgets.append(body_label(name, True))
                for bk, q in rows:
                    widgets.append(body_label("%s: %d of %d, %s%s." % (
                        bk["title"], q["score"], q["total"], points_text(q["points"]),
                        ", passed" if q["percent"] >= PASS else ""), True))
        reading = [self.lib.books[k]["title"] for k in self.progress.bookmarks
                   if k in self.lib.books and k not in quizzes]
        if reading:
            widgets.append(body_label("Books you have started: " + ", ".join(reading) + ".", True))
        self.page("My reading log", self.home, widgets, widgets[0], top)

    # -- settings ------------------------------------------------------------------
    def settings_page(self):
        s = self.settings
        widgets = [body_label("Changes are saved right away%s." % (
            " for " + self.user if self.user else ""), True)]

        def frame(title, *kids):
            f = Gtk.Frame(label=title)
            set_a11y(f, title)
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            inner.set_border_width(10)
            for k in kids:
                inner.pack_start(k, False, False, 0)
            f.add(inner)
            widgets.append(f)

        def radios(items, key, on_change):
            out, group = [], None
            for label, value in items:
                r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, label)
                group = group or r
                r.set_active(s.get(key) == value)
                r.connect("toggled", lambda w, v=value, t=label: w.get_active() and on_change(v, t.replace("_", "")))
                out.append(r)
            return out

        speech = Gtk.CheckButton.new_with_mnemonic("Built-in _voice for menus and messages")
        speech.set_active(s.get("speech"))

        def on_speech(w):
            s.set("speech", w.get_active())
            self.apply_speech()
            self.tell("Built-in voice " + ("on." if w.get_active() else "off."))
        speech.connect("toggled", on_speech)
        frame("Speech", speech, body_label(
            "Turn this off if you use a screen reader such as Linda or Orca."))

        def set_reader(v, t):
            s.set("reader", v)
            self.tell(t + ".")
        frame("Who reads the books aloud", *radios(
            [("The _computer's voice, with the words lit up as it reads", "computer"),
             ("_My screen reader", "screen")], "reader", set_reader))

        combo = Gtk.ComboBoxText()
        voices = [("", "The computer's own choice")] + list_voices()
        for vid, vname in voices:
            combo.append(vid, vname)
        combo.set_active_id(s.get("voice") if s.get("voice") in [v[0] for v in voices] else "")
        set_a11y(combo, "Voice")
        lab = Gtk.Label.new_with_mnemonic("Vo_ice:")
        lab.set_xalign(0)
        lab.set_mnemonic_widget(combo)

        def on_voice(c):
            s.set("voice", c.get_active_id() or "")
            self.apply_speech()
            self.speaker.say("Hello! I will read to you.", force=True)
        combo.connect("changed", on_voice)

        def set_rate(v, t):
            s.set("rate", v)
            self.apply_speech()
            self.speaker.say("This is the %s." % t.lower(), force=True)
        frame("Voice and speed", lab, combo, *radios(SPEEDS, "rate", set_rate))

        def set_size(v, t):
            s.set("text_size", v)
            self.apply_style()
            self.tell(t + ".")
        frame("Text size", *radios(SIZES, "text_size", set_size))

        def set_theme(v, t):
            s.set("theme", v)
            self.apply_style()
            self.tell(t + ".")
        frame("Colors", *radios(THEMES, "theme", set_theme))
        self.page("Settings", self.home, widgets, speech)


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        act = Gio.SimpleAction.new("quit", None)
        act.connect("activate", lambda *_: [w.flush() for w in self.get_windows()] and self.quit())
        self.add_action(act)
        self.set_accels_for_action("app.quit", ["<Primary>q"])

    def do_shutdown(self):
        for w in self.get_windows():
            if hasattr(w, "flush"):
                w.flush()
        Gtk.Application.do_shutdown(self)

    def do_activate(self):
        wins = self.get_windows()
        (wins[0] if wins else Window(self)).present()


def main():
    GLib.set_prgname("sona-kids-storybook")
    GLib.set_application_name(NAME)
    return Application().run(sys.argv)
