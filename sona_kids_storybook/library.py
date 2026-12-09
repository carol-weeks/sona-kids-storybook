# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Kids Storybook contributors
"""The books, shelves and quizzes. Made by tools/build_library.py and
tools/build_quizzes.py; the same data is used by the phone and Windows apps."""

import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "library")

# key, name, what it is, and whether the books themselves are in the app.
SHELVES = [
    ("classics", "Classic Books", "Famous stories, chapter by chapter", True),
    ("picture", "Picture Book Stories", "Short stories for young readers", True),
    ("grimm", "Grimm's Fairy Tales", "All 200 tales and 10 legends of the Brothers Grimm", True),
    ("aesop", "Aesop's Fables", "315 short fables, each with a lesson", True),
    ("myths", "Greek Myths", "Heroes, monsters and gods of ancient Greece", True),
    ("poems", "Poems and Rhymes", "Stevenson, Mother Goose and Edward Lear, poem by poem", True),
    ("seuss", "Dr. Seuss Quizzes", "Read these books from a library, then take the quiz", False),
    ("littlebear", "Little Bear Quizzes", "Read these books from a library, then take the quiz", False),
    ("silverstein", "Shel Silverstein Quizzes", "Read his poems and stories from a library, then take the quiz", False),
    ("franklin", "Franklin Quizzes", "Read these books from a library, then take the quiz", False),
    ("popular", "More Popular Book Quizzes", "Read these books from a library, then take the quiz", False),
]
SHELF = {s[0]: s for s in SHELVES}

ELSEWHERE = ("This book is not in the app, because it is still under copyright. "
             "Read it or listen to it from your library, Bookshare, or a talking "
             "book library, and then take the quiz.")

PAGE_SIZE = 1400  # letters on a page


def _load(name):
    with open(os.path.join(LIB, name), encoding="utf-8") as fh:
        return json.load(fh)


class Library:
    def __init__(self):
        self.books = {}
        for b in _load("catalog.json"):
            b["inside"] = True
            # Like the reading program at school: longer books are worth more.
            b["points"] = max(0.5, round(b["words"] / 10000 * 2) / 2)
            self.books[b["id"]] = b
        with open(os.path.join(HERE, "quizzes", "shelf_books.json"), encoding="utf-8") as fh:
            for b in json.load(fh):
                b["inside"] = False
                self.books[b["id"]] = b
        self.quizzes = _load("quizzes.json")
        self._texts = {}

    def shelf(self, key):
        return [b for b in self.books.values() if b["shelf"] == key]

    def chapters(self, book_id):
        """[(title, [page, ...])], where a page is a list of paragraphs."""
        if book_id not in self._texts:
            data = _load(book_id + ".json")
            out = []
            for c in data["chapters"]:
                pages, cur, size = [], [], 0
                for p in c["p"]:
                    if cur and size + len(p) > PAGE_SIZE:
                        pages.append(cur)
                        cur, size = [], 0
                    cur.append(p)
                    size += len(p)
                if cur:
                    pages.append(cur)
                out.append((c["t"], pages))
            self._texts = {book_id: out}  # keep one book in memory
        return self._texts[book_id]

    def make_quiz(self, book_id):
        """The questions in a new order, with the answers mixed up.
        Each is [question, [choices], index of the right one]."""
        out = []
        for q, right, *wrong in self.quizzes[book_id]:
            choices = [right] + wrong
            random.shuffle(choices)
            out.append([q, choices, choices.index(right)])
        random.shuffle(out)
        return out


def points_text(points):
    p = ("%g" % points)
    return p + (" point" if points == 1 else " points")
