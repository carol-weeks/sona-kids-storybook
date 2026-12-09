# Sona Kids Storybook

A library of children's books to read and hear, with reading quizzes, for blind and
sighted children. For Linux (NixOS, GTK 3), Android and Windows.

## The library

Full books, to read on screen or hear aloud. All of these are in the public domain:

* **Classic books**: A Little Princess, The Adventures of Tom Sawyer, Adventures of
  Huckleberry Finn, The Secret Garden, Little Lord Fauntleroy, Alice's Adventures in
  Wonderland, Through the Looking-Glass, The Wonderful Wizard of Oz, Peter Pan, The Wind
  in the Willows, Black Beauty, Heidi, The Jungle Book, Just So Stories, Pinocchio,
  Treasure Island, Anne of Green Gables, Pollyanna, Rebecca of Sunnybrook Farm, The Story
  of Doctor Dolittle, The Railway Children, and Five Children and It.
* **Picture book stories**: The Velveteen Rabbit, The Tale of Peter Rabbit, and The Tale
  of Benjamin Bunny.
* **Grimm's Fairy Tales**: all 200 tales and the 10 children's legends, in Margaret
  Hunt's translation.
* **Aesop's Fables**: all 315 fables in George Fyler Townsend's translation.
* **Greek myths**: Nathaniel Hawthorne's A Wonder Book and Tanglewood Tales, and
  Charles Kingsley's The Heroes (Perseus, the Argonauts, and Theseus).
* **Poems and rhymes**: Robert Louis Stevenson's A Child's Garden of Verses, The Real
  Mother Goose, and Edward Lear's Nonsense Songs and Stories. Every poem keeps its lines.

Quizzes only: books by Dr. Seuss and Shel Silverstein, the Little Bear books, Franklin, and other popular
children's books are still under copyright, so their words cannot be in the app. Read or
hear them from a library, Bookshare, or a talking book library, and then take the quiz,
just like the reading program many of us had at school. The quiz questions and the short
descriptions were written for this app.

## Quizzes and reading points

Every book has a quiz: 675 quizzes and 1,809 questions. Each quiz is optional: on a book's page,
turn off "Have a quiz for this book" to read it without a quiz. The choice is saved
for each profile, and you can turn the quiz back on at any time. Each question has four answers and
one try, as at school. You pass with 60 percent. Each book is worth reading points, more
for longer books, and you earn them by how many answers you get right. The questions for
the best-known stories were written by hand; for the other fairy tales and fables they
are made from the story itself, such as its lesson, who is in it, and how it begins.

## Sign in and saved progress

Make a profile, with an optional password. Your place in every book, your quiz scores and
your points are saved after every page and every answer. Guests can read too, but nothing
is saved.

## Accessibility

* Works with the screen readers Linda and Orca on Linux, TalkBack on Android, and NVDA,
  JAWS and Narrator on Windows.
* **Voices**: the computer reads the books aloud, page after page and chapter after
  chapter, with a choice of voice and speed. The paragraph being read is lit up, for
  children who follow along. Or choose "My screen reader" and read with its own commands.
* Every message is shown on screen as well as spoken.
* Everything works from the keyboard. Escape goes back; Alt N and Alt P turn pages;
  Alt R reads aloud or stops; Alt 1 to Alt 4 answer a quiz question; F1 is help; F5
  repeats the last message.
* Large text to start with, and three high contrast color choices.

## Run or install on NixOS

```bash
nix-build && ./result/bin/sona-kids-storybook   # or, with flakes: nix run .
bash scripts/install.sh                            # install into your user profile
```

## Download for Android and Windows

Get these from the Releases page on GitHub:

* **Android 8 or newer**: `SonaKidsStorybook.apk`. It needs no internet and asks for no
  permissions.
* **Windows 10 and 11**: `SonaKidsStorybook-Setup.exe`. It is not signed, so Windows may
  warn you: choose More info, then Run anyway. `SonaKidsStorybook-Windows.zip` needs no
  installing: unpack it and start `SonaKidsStorybook.exe`.

To build them on NixOS:

```bash
cd mobile/android && nix-shell sdk.nix --run ./build.sh
nix-shell -p curl unzip zip nsis librsvg imagemagick python3 --run windows/build.sh
```

The Android app is signed with `mobile/android/release.keystore`, which is not in git.
Keep it safe: phones only accept updates signed with the same key.

## Making the library again

The books come from Project Gutenberg. Put the plain text files in a folder as
`<number>.txt` and run:

```bash
python3 -I tools/build_library.py FOLDER   # the books
python3 -I tools/check_quizzes.py          # check the questions against the books
python3 -I tools/build_quizzes.py          # the quizzes
```

## License

Sona Kids Storybook is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version. It comes with no
warranty. See the LICENSE file. The texts of the books are in the public domain.
