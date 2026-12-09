#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sona Kids Education 2 contributors
"""Make sona_kids_education_2/library/quizzes.json from the question files
in sona_kids_education_2/quizzes. Fables and tales without written questions
get questions made from their own words: the lesson of a fable, who and what
is in the story, and how it begins. Wrong answers are always words that are
not in the story at all, so there is only one right answer.

    python3 -I tools/build_quizzes.py
"""

import json
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "..", "sona_kids_education_2")
LIB = os.path.join(PKG, "library")

WHO = """fox wolf lion ass donkey dog cat mouse mice hare tortoise crow eagle bear
frog goat sheep lamb horse ox bull cow pig boar deer stag monkey snake serpent
cock hen goose duck swan raven owl hawk dove lark sparrow wren stork crane bat
ant grasshopper bee fly gnat flea camel elephant fish crab oyster dolphin
king queen prince princess miller tailor soldier huntsman fisherman shepherd
farmer peasant witch giant dwarf devil fairy fiddler woodcutter shoemaker
merchant traveller beggar boy girl woman man thief cook smith father mother son
daughter brother sister wife husband jackdaw hart mole whale lark kite ape mule
weasel peacock nightingale swallow thrush mosquito lizard spider tiger panther
leopard beetle hedgehog squirrel rabbit sow cuckoo magpie heron vulture""".split()
THINGS = """gold silver apple apples ring key bread cake milk water well tree forest
castle tower mountain river sea ship boat sword crown shoes cloak table bird
egg eggs stone stones fire candle bed box chest coat feather flowers rose
cheese meat wine honey nuts pear grapes cart wheel bag sack pot spindle
mirror lamp horn drum pipe""".split()


def words_in(text):
    return re.findall(r"[a-z]+", text.lower())


def present(word, words, text):
    return word in words or (" " in word and word in text)


def pick_absent(pool, words, text, rng, n=3, avoid=()):
    out = [w for w in pool if not present(w, words, text) and w not in avoid
           and w + "s" not in words and w.rstrip("s") not in words]
    rng.shuffle(out)
    return out[:n]


def a(word):
    return ("An " if word[0] in "aeiou" else "A ") + word


def opening(paras):
    first = re.split(r"(?<=[.!?;:])\s", paras[0])[0]
    w = first.split()
    return " ".join(w[:9]).rstrip(",;:")


def made_up(book, text, paras, others, rng, kind):
    words, out = words_in(text), []
    title_words = words_in(book["title"])
    # Who is in it: from the title first, or the one named most often.
    who = [w for w in WHO if present(w, title_words, book["title"].lower())] or \
        sorted((w for w in WHO if present(w, words, text)), key=lambda w: -words.count(w))
    if who:
        wrong = pick_absent(WHO, words, text, rng)
        if len(wrong) == 3:
            out.append(["Who is in this %s?" % kind, a(who[0])] + [a(w) for w in wrong])
    things = sorted((w for w in THINGS if present(w, words, text)), key=lambda w: -words.count(w))
    if things:
        wrong = pick_absent(THINGS, words, text, rng)
        if len(wrong) == 3:
            out.append(["Which of these is in the %s?" % kind, things[0].capitalize()] +
                       [w.capitalize() for w in wrong])
    return out


def main():
    catalog = json.load(open(os.path.join(LIB, "catalog.json"), encoding="utf-8"))
    written = {}
    for f in sorted(os.listdir(os.path.join(PKG, "quizzes"))):
        if not f.endswith(".txt"):
            continue
        book = None
        for line in open(os.path.join(PKG, "quizzes", f), encoding="utf-8"):
            line = line.strip()
            if re.fullmatch(r"# [a-z0-9-]+", line):
                book = line[2:]
                written.setdefault(book, [])
            elif line and not line.startswith("#"):
                written[book].append([p.strip() for p in line.split("|")])

    texts = {}
    for b in catalog:
        d = json.load(open(os.path.join(LIB, b["id"] + ".json"), encoding="utf-8"))
        texts[b["id"]] = [p for c in d["chapters"] for p in c["p"]]

    # The lesson of a fable is its last short line, after the story.
    morals = {}
    for b in catalog:
        if b["shelf"] == "aesop":
            p = texts[b["id"]]
            if len(p) >= 2 and len(p[-1]) < 170 and not re.search(r"[“\"']", p[-1]):
                morals[b["id"]] = p[-1]

    quizzes, made = {}, 0
    for b in catalog:
        if b["id"] in written:
            quizzes[b["id"]] = written[b["id"]]
            continue
        if b["shelf"] not in ("grimm", "aesop"):
            continue
        rng = random.Random(b["id"])
        paras = texts[b["id"]]
        text = " ".join(paras).lower()
        kind = "fable" if b["shelf"] == "aesop" else "story"
        qs = []
        if b["id"] in morals:
            wrong = [m for k, m in morals.items() if k != b["id"]]
            rng.shuffle(wrong)
            qs.append(["What is the lesson of this fable?", morals[b["id"]]] + wrong[:3])
        qs += made_up(b, text, paras, catalog, rng, kind)
        if b["shelf"] == "grimm" or len(qs) < 2:
            start = opening(paras)
            pool = [opening(texts[o["id"]]) for o in catalog
                    if o["shelf"] == b["shelf"] and o["id"] != b["id"]]
            pool = [p for p in pool if p.split()[:4] != start.split()[:4]]
            rng.shuffle(pool)
            if len(pool) >= 3:
                qs.append(["How does this %s begin?" % kind, start] + pool[:3])
        qs = qs[:3]
        if qs:
            quizzes[b["id"]] = qs
            made += 1
    # Books that are not in the library: read them somewhere else, then answer.
    for b in json.load(open(os.path.join(PKG, "quizzes", "shelf_books.json"), encoding="utf-8")):
        if b["id"] in written:
            quizzes[b["id"]] = written[b["id"]]
    missing = [b["id"] for b in catalog if len(quizzes.get(b["id"], [])) < 2]
    with open(os.path.join(LIB, "quizzes.json"), "w", encoding="utf-8") as fh:
        json.dump(quizzes, fh, ensure_ascii=False, separators=(",", ":"))
    print("%d quizzes, %d made from the stories, %d questions; no quiz: %s" % (
        len(quizzes), made, sum(map(len, quizzes.values())), missing[:10]))


if __name__ == "__main__":
    main()
