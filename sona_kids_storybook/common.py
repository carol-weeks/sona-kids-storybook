# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Kids Storybook contributors
"""Saving, settings, progress, and small accessible widget helpers."""

import json
import os
import re

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Atk", "1.0")
from gi.repository import Atk, GLib, Gtk  # noqa: E402


def data_dir():
    path = os.path.join(GLib.get_user_data_dir(), "sona-kids-storybook")
    os.makedirs(path, exist_ok=True)
    return path


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def save_json(path, value):
    """Write atomically so a crash or power cut never spoils saved data."""
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(value, fh, indent=1)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


_READER = re.compile(r"(^|/)(linda|orca)([-.\d]*)(/|$)")


def screen_reader_running():
    """True when Linda or Orca is running for this user. Only reads /proc, so
    it can never disturb the screen reader."""
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return False
    for pid in pids:
        try:
            if os.stat("/proc/" + pid).st_uid != os.getuid():
                continue
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                args = fh.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        for arg in args[:4]:
            if len(arg) < 300 and _READER.search(
                    re.sub(r"/nix/store/[a-z0-9]{32}-", "/", arg)):
                return True
    return False


DEFAULT_SETTINGS = {
    "speech": None,       # the built-in voice for menus; None = decide at start
    "rate": 0,            # -100 (slow) .. 100 (fast)
    "voice": "",          # "module|name", or "" for the computer's own choice
    "reader": "computer",  # who reads the books: "computer" or "screen"
    "text_size": 22,
    "theme": "standard",
}


class Settings:
    """Per-user settings, saved after every change. directory=None: guest."""

    def __init__(self, directory=None):
        self.directory = directory
        self.values = dict(DEFAULT_SETTINGS)
        if directory:
            self.values.update(load_json(os.path.join(directory, "settings.json"), {}))
        if self.values["speech"] is None:
            # A screen reader already speaks, so avoid talking over it.
            self.values["speech"] = not screen_reader_running()
            if not self.values["speech"]:
                self.values["reader"] = "screen"

    def get(self, key):
        return self.values[key]

    def set(self, key, value):
        self.values[key] = value
        self.save()

    def save(self):
        if self.directory:
            save_json(os.path.join(self.directory, "settings.json"), self.values)


class Progress:
    """Quiz results, quizzes not yet finished, and where each book is open.
    Saved after every answer and every page."""

    def __init__(self, directory=None):
        self.directory = directory
        data = load_json(os.path.join(directory, "progress.json"), {}) if directory else {}
        self.quizzes = data.get("quizzes", {})
        self.unfinished = data.get("unfinished", {})
        self.bookmarks = data.get("bookmarks", {})   # book id: [chapter, page]
        self.last_book = data.get("last_book")
        self.quiz_off = data.get("quiz_off", [])     # books with their quiz turned off

    def quiz_on(self, book):
        return book not in self.quiz_off

    def set_quiz(self, book, on):
        """Each quiz is optional: a child or a parent can turn it off for a book."""
        if on:
            self.quiz_off = [b for b in self.quiz_off if b != book]
        elif book not in self.quiz_off:
            self.quiz_off.append(book)
        self.save()

    def record(self, book, score, total, points):
        """Keep the best result, as the reading program at school did."""
        old = self.quizzes.get(book)
        pct = round(100 * score / total) if total else 0
        tries = (old or {}).get("tries", 0) + 1
        if old is None or pct >= old["percent"]:
            old = {"score": score, "total": total, "percent": pct, "points": points}
        self.quizzes[book] = dict(old, tries=tries)
        self.unfinished.pop(book, None)
        self.save()

    def keep_place(self, book, chapter, page):
        self.bookmarks[book] = [chapter, page]
        self.last_book = book
        self.save()

    def save(self):
        if self.directory:
            save_json(os.path.join(self.directory, "progress.json"), {
                "quizzes": self.quizzes, "unfinished": self.unfinished,
                "bookmarks": self.bookmarks, "last_book": self.last_book,
                "quiz_off": self.quiz_off})


# --------------------------------------------------------------------------
# Widgets
# --------------------------------------------------------------------------
def set_a11y(widget, name=None, description=None):
    acc = widget.get_accessible()
    if acc is None:
        return
    if name:
        acc.set_name(name)
    if description:
        acc.set_description(description)


def make_button(label, callback=None, tooltip=None):
    button = Gtk.Button.new_with_mnemonic(label)
    child = button.get_child()
    if isinstance(child, Gtk.Label):
        child.set_line_wrap(True)
        child.set_xalign(0)
    if callback:
        button.connect("clicked", lambda *_: callback())
    if tooltip:
        button.set_tooltip_text(tooltip)
        set_a11y(button, description=tooltip)
    button.set_size_request(-1, 52)
    return button


def heading(text):
    label = Gtk.Label(xalign=0)
    label.set_markup("<b><big><big>%s</big></big></b>" % GLib.markup_escape_text(text))
    label.set_line_wrap(True)
    label.get_accessible().set_role(Atk.Role.HEADING)
    set_a11y(label, text)
    make_readable(label)
    return label


def make_readable(label):
    """Let the keyboard reach a label, so it can be read again."""
    label.set_selectable(True)
    label.set_can_focus(True)


def body_label(text="", focusable=False):
    label = Gtk.Label(label=text, xalign=0)
    label.set_line_wrap(True)
    label.set_max_width_chars(80)
    if focusable:
        make_readable(label)
    return label


def announce(widget, text):
    """Ask the screen reader (Linda or Orca) to say something."""
    acc = widget.get_accessible()
    try:
        if hasattr(Atk, "Live"):
            acc.emit("notification", text, Atk.Live.ASSERTIVE)
            return
    except (TypeError, AttributeError):
        pass
    try:
        acc.emit("announcement", text)
    except (TypeError, AttributeError):
        pass
