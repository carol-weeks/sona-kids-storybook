#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sona Kids Storybook contributors
"""Turn public domain books from Project Gutenberg into the app's library.

    python3 -I tools/build_library.py RAW_FOLDER

RAW_FOLDER holds the plain text files, named <number>.txt, from
https://www.gutenberg.org/cache/epub/<number>/pg<number>.txt
The Project Gutenberg header, footer and name are removed; the texts are in
the public domain in the United States. Writes sona_kids_storybook/library.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sona_kids_storybook", "library")

CHAP = r"^(?:chapter|chap\.)\s+([ivxlc]+|\d+|the last)\b\.?\s*(?P<t>.*)$"

# id: (title, author, shelf, how to find the chapters)
#   ("chapter",)          lines that start with "Chapter <number>"
#   ("toc", start, end)   the titles listed between two lines of the contents
#   ("regex", pattern)    lines that match; group t is the title, if any
#   ("whole",)            one story
BOOKS = {
    "146": ("A Little Princess", "Frances Hodgson Burnett", "classics",
            ("toc", r"^CONTENTS$", r"^A Little Princess$")),
    "74": ("The Adventures of Tom Sawyer", "Mark Twain", "classics",
           ("chapter",)),
    "76": ("Adventures of Huckleberry Finn", "Mark Twain", "classics",
           ("chapter",)),
    "113": ("The Secret Garden", "Frances Hodgson Burnett", "classics",
            ("chapter",)),
    "479": ("Little Lord Fauntleroy", "Frances Hodgson Burnett", "classics",
            ("regex", r"^(?P<n>[IVX]+)$")),
    "11": ("Alice's Adventures in Wonderland", "Lewis Carroll", "classics",
           ("chapter",)),
    "12": ("Through the Looking-Glass", "Lewis Carroll", "classics",
           ("chapter",)),
    "55": ("The Wonderful Wizard of Oz", "L. Frank Baum", "classics",
           ("chapter",)),
    "16": ("Peter Pan", "J. M. Barrie", "classics", ("chapter",)),
    "289": ("The Wind in the Willows", "Kenneth Grahame", "classics",
            ("toc", r"^Contents$", r"^THE RIVER BANK$", True)),
    "271": ("Black Beauty", "Anna Sewell", "classics",
            ("toc", r"^Contents$", r"^01 My Early Home$", True)),
    "1448": ("Heidi", "Johanna Spyri", "classics", ("chapter",)),
    "236": ("The Jungle Book", "Rudyard Kipling", "classics",
            ("toc", r"^Contents$", r"^Mowgli’s Brothers$", True)),
    "2781": ("Just So Stories", "Rudyard Kipling", "classics",
             ("toc", r"^TABLE OF CONTENTS:$", r"^HOW THE WHALE GOT HIS THROAT$", True)),
    "500": ("The Adventures of Pinocchio", "Carlo Collodi", "classics",
            ("chapter",)),
    "120": ("Treasure Island", "Robert Louis Stevenson", "classics",
            ("regex", r"^(?P<n>[IVXL]+)$", True)),
    "45": ("Anne of Green Gables", "L. M. Montgomery", "classics",
           ("chapter",)),
    "1450": ("Pollyanna", "Eleanor H. Porter", "classics", ("chapter",)),
    "498": ("Rebecca of Sunnybrook Farm", "Kate Douglas Wiggin", "classics",
            ("toc", r"^CONTENTS$", r"^REBECCA OF SUNNYBROOK FARM$")),
    "501": ("The Story of Doctor Dolittle", "Hugh Lofting", "classics",
            ("regex", r"^_?THE (?P<n>[A-Z]+) CHAPTER_?$", True)),
    "1874": ("The Railway Children", "E. Nesbit", "classics", ("chapter",)),
    "778": ("Five Children and It", "E. Nesbit", "classics", ("chapter",)),
    "11757": ("The Velveteen Rabbit", "Margery Williams", "picture",
              ("whole", "There was once")),
    "14838": ("The Tale of Peter Rabbit", "Beatrix Potter", "picture",
              ("whole", "Once upon a time")),
    "14407": ("The Tale of Benjamin Bunny", "Beatrix Potter", "picture",
              ("whole", "One morning")),
}

# Collections: every story becomes its own book on a shelf.
GRIMM = ("5314", "Grimm's Fairy Tales", "The Brothers Grimm", "grimm")
AESOP = ("21", "Aesop's Fables", "Aesop", "aesop")
MYTHS = {
    "32242": ("A Wonder Book", "Nathaniel Hawthorne",
              ["The Gorgon's Head", "The Golden Touch",
               "The Paradise of Children", "The Three Golden Apples",
               "The Miraculous Pitcher", "The Chimaera"],
              ["Tanglewood Porch", "Shadow Brook", "Tanglewood Play-Room",
               "Tanglewood Fireside", "The Hill-Side", "Bald-Summit"]),
    "976": ("Tanglewood Tales", "Nathaniel Hawthorne",
            ["The Minotaur", "The Pygmies", "The Dragon's Teeth",
             "Circe's Palace", "The Pomegranate Seeds", "The Golden Fleece"],
            ["The Wayside"]),
}
HEROES = ("677", "The Heroes", "Charles Kingsley")
POEMS = [
    ("136", "A Child's Garden of Verses", "Robert Louis Stevenson", r"^Contents$", r"^\s{20,}Bed in Summer\s*$"),
    ("10607", "The Real Mother Goose", "Mother Goose", r"^A LIST OF THE RHYMES$", r"^LITTLE BO-PEEP\s*$"),
]


def norm(s):
    s = s.lower().replace("’", "'").replace("_", "")
    s = re.sub(r"(\s*\.){2,}.*$", "", s)        # dot leaders and page numbers
    s = re.sub(r"\s+\d+\s*$", "", s)
    s = re.sub(r"^(chapter|story|chap\.)\s+", "", s)
    s = re.sub(r"^([ivxlc]+|\d+)\b[.\s:—-]*", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def body(path):
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read().replace("\r", "")
    start = re.search(r"^\*\*\* ?START OF.*$", text, re.M).end()
    end = re.search(r"^\*\*\* ?END OF", text, re.M).start()
    text = text[start:end]
    # Pictures cannot be shown; their captions are dropped too.
    text = re.sub(r"\[(Illustration|Picture)[^\]]*\]", "", text, flags=re.S)
    return text.split("\n")


def paragraphs(lines, poem=False):
    out, cur = [], []
    for line in lines + [""]:
        if line.strip():
            cur.append(line.strip())
        elif cur:
            if poem:  # a verse keeps its lines
                p = "\n".join(re.sub(r"\s+", " ", c.replace("_", "")) for c in cur).strip()
            else:
                p = " ".join(cur)
                p = re.sub(r"\s+", " ", p.replace("_", "")).strip()
            p = p.replace("--", "—")
            # A big first letter was a picture: "HERE was once" is "There was once".
            p = re.sub(r"^HERE was once", "There was once", p)
            # Aesop: "A FATHER had" and "The HARES harangued": capitals for one word.
            p = re.sub(r"^((?:A|An|The|All the)\s+)([A-Z][A-Z]+)\b",
                       lambda m: m.group(1) + m.group(2)[0] + m.group(2)[1:].lower(), p)
            # "ONCE upon a time" and "MRS. Rachel": only the first word in capitals.
            p = re.sub(r"^([“\"']?)([A-Z]{2,}\.?)(?= [a-zA-Z])",
                       lambda m: m.group(1) + m.group(2)[0] + m.group(2)[1:].lower()
                       if m.group(2).rstrip(".") not in ("I", "OK") else m.group(0), p)
            if p and not re.fullmatch(r"[*\s.]+|(?i:the end\.?)|"
                                      r"(?i:(chapter|part|story)\s+[ivxlc\d]+\.?)", p):
                out.append(p)
            cur = []
    return out


def nice(title):
    """Book titles are often in capitals; make them easy to read."""
    title = title.strip(" ._")
    if title.isupper():
        small = {"a", "an", "the", "and", "of", "in", "on", "to", "at", "for",
                 "with", "by", "from", "or", "is", "his", "her"}
        words = title.lower().split()
        title = " ".join(w if i and w in small else w[:1].upper() + w[1:]
                         for i, w in enumerate(words))
    return title


def toc_titles(lines, start, stop):
    a = next(i for i, l in enumerate(lines) if re.search(start, l.strip()))
    # The end of the contents is the first line of the book, which has no indent.
    b = next(i for i, l in enumerate(lines) if i > a and re.search(stop, l))
    out = []
    for line in lines[a + 1:b]:
        t = line.strip()
        if not t or re.fullmatch(r"(?i)(chapter|page|chapter\s+page)", t) or re.match(r"(?i)part\b", t):
            continue
        t = re.sub(r"(\s*\.){2,}.*$", "", t)
        t = re.sub(r"\s{2,}\d+$", "", t)
        t = re.sub(r"^\s*(chapter\s+)?([ivxlc]+|\d+)[.\s]+", "", t, flags=re.I)
        out.append(t.strip())
    return out, b


def split_by_titles(lines, titles, start_at):
    """Find each title, in order, as a line of its own."""
    found, i = [], start_at
    for t in titles:
        key = norm(t)
        for j in range(i, len(lines)):
            if key and norm(lines[j]) == key:
                found.append((j, t))
                i = j + 1
                break
        else:
            print("   not found:", t)
    return found


def split_by_regex(lines, pattern, title_next=False):
    rx = re.compile(pattern, re.I)
    found = []
    for j, line in enumerate(lines):
        m = rx.match(line.strip())
        if not m:
            continue
        t = (m.groupdict().get("t") or "").strip()
        if not t and title_next:
            k = j + 1
            while k < len(lines) and not lines[k].strip():
                k += 1
            if k < len(lines) and len(lines[k].strip()) < 70 and (
                    k + 1 >= len(lines) or not lines[k + 1].strip()):
                t = lines[k].strip()
                lines[k] = ""
        # The contents list the same numbers first; keep the chapters themselves.
        n = (m.groups() or [None])[0]
        if n is not None:
            found = [f for f in found if f[2] != n.upper()]
        found.append((j, t, n.upper() if n else None))
    return [(j, t) for j, t, _n in found]


def chapters_from(lines, found, drop_short=200, poem=False):
    out, n = [], 0
    for k, (j, t) in enumerate(found):
        stop = found[k + 1][0] if k + 1 < len(found) else len(lines)
        paras = paragraphs(lines[j + 1:stop], poem)
        if sum(map(len, paras)) < drop_short:
            continue  # a line of the contents, not a chapter
        n += 1
        out.append({"t": nice(t) or "Chapter %d" % n, "p": paras})
    return out


def number_titles(chapters):
    for n, c in enumerate(chapters, 1):
        if not c["t"].lower().startswith(("chapter", "part")):
            c["t"] = "Chapter %d: %s" % (n, c["t"])
    return chapters


def write(book):
    with open(os.path.join(OUT, book["id"] + ".json"), "w", encoding="utf-8") as fh:
        json.dump(book, fh, ensure_ascii=False, separators=(",", ":"))
    words = sum(len(p.split()) for c in book["chapters"] for p in c["p"])
    book_row = {k: book[k] for k in ("id", "title", "author", "shelf", "poem") if k in book}
    book_row.update(parts=len(book["chapters"]), words=words)
    return book_row


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("’", "").replace("'", "")).strip("-")


def main(raw):
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".json"):
            os.remove(os.path.join(OUT, f))
    catalog = []
    for gid, (title, author, shelf, how) in BOOKS.items():
        lines = body(os.path.join(raw, gid + ".txt"))
        if how[0] == "whole":
            m = next(i for i, l in enumerate(lines) if norm(l) == norm(title)
                     or norm(l) == norm(title.replace("The Tale of ", "")))
            stop = next((i for i, l in enumerate(lines) if i > m and
                         l.strip().upper() == "THE END"), len(lines))
            paras = paragraphs(lines[m + 1:stop])
            paras = paras[next(i for i, p in enumerate(paras) if p.startswith(how[1])):]
            chapters = [{"t": title, "p": paras}]
        elif how[0] == "chapter":
            chapters = number_titles(chapters_from(
                lines, split_by_regex(lines, CHAP, True)))
        elif how[0] == "regex":
            chapters = number_titles(chapters_from(
                lines, split_by_regex(lines, how[1], len(how) > 2)))
        else:
            titles, b = toc_titles(lines, how[1], how[2])
            chapters = chapters_from(lines, split_by_titles(lines, titles, b - 1 if len(how) > 3 else b))
            if len(how) <= 3:
                chapters = number_titles(chapters)
        catalog.append(write({"id": slug(title), "title": title, "author": author,
                              "shelf": shelf, "chapters": chapters}))
        print("%-40s %3d parts, first: %s | last: %s" % (
            title, len(chapters), chapters[0]["t"][:40], chapters[-1]["t"][:40]))

    # Grimm: every tale is numbered, "1 The Frog-King, or Iron Henry".
    gid, name, author, shelf = GRIMM
    lines = body(os.path.join(raw, gid + ".txt"))
    toc, b = toc_titles(lines, r"^CONTENTS$", r"^1 The Frog-King")
    found = split_by_regex(lines[b - 1:], r"^(?P<n>(?:Legend )?\d+) (?P<t>[A-Z].{2,70})$")
    found = [(j + b - 1, t) for j, t in found]
    tales = chapters_from(lines, found, 300)
    for t in tales:
        catalog.append(write({"id": "grimm-" + slug(t["t"]), "title": t["t"],
                              "author": author, "shelf": shelf, "chapters": [t]}))
    print("Grimm: %d tales (contents lists %d)" % (len(tales), len(toc)))

    gid, name, author, shelf = AESOP
    lines = body(os.path.join(raw, gid + ".txt"))
    titles, b = toc_titles(lines, r"^CONTENTS$", r"^PREFACE$")
    titles = [t for t in titles if t not in ("PREFACE", "LIFE OF AESOP", "AESOP’S FABLES")]
    start = next(i for i, l in enumerate(lines) if i > b + 5 and l.strip() == "AESOP’S FABLES")
    fables = chapters_from(lines, split_by_titles(lines, titles, start), 60)
    seen = set()
    for t in fables:
        k = slug(t["t"])
        while k in seen:
            k += "-2"
        seen.add(k)
        catalog.append(write({"id": "aesop-" + k, "title": t["t"], "author": author,
                              "shelf": shelf, "chapters": [t]}))
    print("Aesop: %d fables (contents lists %d)" % (len(fables), len(titles)))

    for gid, (book, author, myths, others) in MYTHS.items():
        lines = body(os.path.join(raw, gid + ".txt"))
        found = split_by_titles(lines, [], 0)
        keys = {norm(t): t for t in myths + others}
        # "TANGLEWOOD PORCH. INTRODUCTORY TO THE GORGON'S HEAD" starts a
        # talk between the stories, not the story itself.
        found = []
        for j, l in enumerate(lines):
            if not l.strip().isupper():
                continue
            k = norm(l)
            hit = keys.get(k) or next((t for t in others if k.startswith(norm(t))), None)
            if hit:
                found.append((j, hit))
        best = {}
        for c in chapters_from(lines, found, 2000):
            if c["t"] in myths and len(json.dumps(c)) > len(json.dumps(best.get(c["t"], {}))):
                best[c["t"]] = c
        for c in best.values():
            if True:
                catalog.append(write({"id": "myth-" + slug(c["t"]), "title": c["t"],
                                      "author": author, "shelf": "myths",
                                      "from": book, "chapters": [c]}))
                print("myth", c["t"], sum(map(len, c["p"])))

    gid, book, author = HEROES
    lines = body(os.path.join(raw, gid + ".txt"))
    stories = split_by_regex(lines, r"^STORY [IVX]+\.—(?P<t>.+)$")
    for k, (j, t) in enumerate(stories):
        stop = stories[k + 1][0] if k + 1 < len(stories) else len(lines)
        part = lines[j:stop]
        chapters = chapters_from(part, split_by_regex(part, r"^PART [IVX]+\.?\s*(?P<t>.*)$"))
        catalog.append(write({"id": "myth-" + slug(t), "title": nice(t.title() if t.isupper() else t),
                              "author": author, "shelf": "myths", "from": book,
                              "chapters": chapters}))
        print("hero", t, len(chapters))

    # Poems: every poem or rhyme is a chapter, and keeps its lines.
    for gid, title, author, start, stop in POEMS:
        lines = body(os.path.join(raw, gid + ".txt"))
        titles, b = toc_titles(lines, start, stop)
        found = split_by_titles(lines, titles, b - 1)
        chapters = [c for c in chapters_from(lines, found, 40, True) if c["p"]]
        for c in chapters:
            c["t"] = nice(c["t"])
        catalog.append(write({"id": slug(title), "title": title, "author": author,
                              "shelf": "poems", "poem": True, "chapters": chapters}))
        print("%-40s %3d poems" % (title, len(chapters)))
    # Edward Lear: his songs have titles in capitals, such as "THE JUMBLIES."
    lines = body(os.path.join(raw, "13650.txt"))
    first = next(i for i, l in enumerate(lines) if l.strip() == "THE OWL AND THE PUSSY-CAT.")
    found = [(j, l.strip().rstrip(".")) for j, l in enumerate(lines)
             if j >= first and re.fullmatch(r"[A-Z][A-Z' ,-]{5,60}\.", l.strip())]
    chapters = [c for c in chapters_from(lines, found, 300, True)
                if not re.search(r"(?i)alphabet|botany|illustrat|contents|nonsense (songs|pictures|book)|index", c["t"])]
    for c in chapters:
        c["t"] = nice(c["t"])
    catalog.append(write({"id": "nonsense-songs", "title": "Nonsense Songs and Stories",
                          "author": "Edward Lear", "shelf": "poems", "poem": True, "chapters": chapters}))
    print("Edward Lear: %d songs and stories: %s" % (len(chapters), [c["t"] for c in chapters][:40]))

    with open(os.path.join(OUT, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, indent=0)
    print(len(catalog), "books")


if __name__ == "__main__":
    main(sys.argv[1])
