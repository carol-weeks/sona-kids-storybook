#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the quizzes: every book exists, every question has 4 choices, and for
books in the library, each right answer has a word that is in the book."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "..", "sona_kids_education_2")
STOP = set("a an the of and in on to with his her their its from for was is are he she they it at by be as that this what who out into over one two three".split())

def load(path):
    book, out = None, {}
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line or (line.startswith("#") and not re.fullmatch(r"# [a-z0-9-]+", line)):
            continue
        if re.fullmatch(r"# [a-z0-9-]+", line):
            book = line[2:].strip(); out.setdefault(book, []); continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 5 or not all(parts) or len(set(parts[1:])) != 4:
            sys.exit("%s:%d: needs a question and four different answers" % (path, n))
        out[book].append(parts)
    return out

def main():
    lib = os.path.join(PKG, "library")
    cat = {b["id"]: b for b in json.load(open(os.path.join(lib, "catalog.json")))}
    others = {b["id"] for b in json.load(open(os.path.join(PKG, "quizzes", "shelf_books.json")))} if os.path.exists(os.path.join(PKG, "quizzes", "shelf_books.json")) else set()
    bad = 0
    for f in sorted(os.listdir(os.path.join(PKG, "quizzes"))):
        if not f.endswith(".txt"):
            continue
        for book, qs in load(os.path.join(PKG, "quizzes", f)).items():
            if book not in cat and book not in others:
                print("unknown book", book, f); bad += 1; continue
            if book not in cat:
                continue
            d = json.load(open(os.path.join(lib, book + ".json")))
            text = " ".join(p for c in d["chapters"] for p in c["p"]).lower().replace("’", "'")
            for q in qs:
                words = [w for w in re.findall(r"[a-z'][a-z'-]+", q[1].lower()) if w not in STOP and len(w) > 2]
                # The start of a word is enough: "burst" for "bursts".
                if words and not any(w[:5] in text for w in words):
                    print("check:", book, "|", q[0], "->", q[1]); bad += 1
    print("problems:", bad)
main()
