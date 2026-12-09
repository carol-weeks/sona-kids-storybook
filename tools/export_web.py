#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sona Kids Education 2 contributors
"""Put the library into the Android and Windows app (mobile/www):
content.js has the shelves, books and quizzes; books/<id>.js has the words
of one book, loaded only when it is opened.

    python3 -I tools/export_web.py
"""

import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
from sona_kids_education_2 import __version__  # noqa: E402
from sona_kids_education_2.library import ELSEWHERE, LIB, PAGE_SIZE, SHELVES, Library  # noqa: E402

WWW = os.path.join(ROOT, "mobile", "www")


def main():
    lib = Library()
    books = []
    for b in lib.books.values():
        row = {k: b[k] for k in ("id", "title", "author", "shelf", "points") if k in b}
        if b["inside"]:
            row.update(parts=b["parts"], words=b["words"])
            if b.get("from"):
                row["from"] = b["from"]
        else:
            row["desc"] = b["desc"]
        books.append(row)
    content = {"version": __version__, "shelves": SHELVES, "elsewhere": ELSEWHERE,
               "pageSize": PAGE_SIZE, "books": books, "quizzes": lib.quizzes}
    with open(os.path.join(WWW, "content.js"), "w", encoding="utf-8") as fh:
        fh.write("// Made by tools/export_web.py. GPL-3.0-or-later; the books are in the public domain.\n")
        fh.write("const CONTENT = " + json.dumps(content, ensure_ascii=False, separators=(",", ":")) + ";\n")
    out = os.path.join(WWW, "books")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    n = 0
    for b in lib.books.values():
        if not b["inside"]:
            continue
        with open(os.path.join(LIB, b["id"] + ".json"), encoding="utf-8") as fh:
            data = json.load(fh)
        with open(os.path.join(out, b["id"] + ".js"), "w", encoding="utf-8") as fh:
            fh.write("bookLoaded(%s,%s);\n" % (json.dumps(b["id"]), json.dumps(
                data["chapters"], ensure_ascii=False, separators=(",", ":"))))
        n += 1
    print("content.js and %d books written" % n)


if __name__ == "__main__":
    main()
