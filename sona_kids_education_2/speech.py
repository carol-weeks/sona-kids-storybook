# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Kids Education 2 contributors
"""Built-in speech output using speech-dispatcher or espeak-ng.

Screen readers share speech-dispatcher with us, so we must only ever cancel
our own speech. ("spd-say -C" cancels everyone's, which silences the reader.)
"""

import os
import shutil
import socket
import subprocess
import threading


ROLES = {"n": ((), None, 0, 0)}


class Refused(OSError):
    """speech-dispatcher said no to a command."""


def list_voices():
    """English voices on this computer, as ("module|name", words to show)."""
    out = []
    try:
        conn = _Dispatcher()
        conn.sock.settimeout(5)
    except OSError:
        return out
    try:
        for module in conn.command("LIST OUTPUT_MODULES"):
            try:
                conn.command("SET SELF OUTPUT_MODULE " + module)
                found = [v for v in conn.voices()
                         if v[1].lower().startswith("en")]
            except Refused:
                continue
            if len(found) > 30:  # eSpeak has thousands; keep the plain ones
                found = [v for v in found if "+" not in v[0]
                         and v[1].lower() in ("en", "en-us", "en-gb")]
            out += [("%s|%s" % (module, v[0]), "%s, %s" % (
                nice_name(v[0]), module)) for v in found]
    except OSError:
        pass
    conn.close()
    return out


def nice_name(name):
    for old, new in (("enus-", ""), ("female", "woman "), ("male", "man "),
                     ("elderly-", "older ")):
        name = name.replace(old, new)
    name = name.strip()
    return name[:1].upper() + name[1:]


class _Teller(threading.Thread):
    """Reads a story, changing voice for each character. Every piece has its
    own connection, so nothing of one voice is left over in the next, and
    nobody else's speech is ever changed."""

    def __init__(self, pieces, voice, rate, on_piece, delay, on_done=None):
        super().__init__(daemon=True)
        self.pieces = pieces
        self.voice = voice
        self.rate = rate
        self.on_piece = on_piece
        self.delay = delay
        self.halt = threading.Event()
        self.on_done = on_done

    def run(self):
        if self.halt.wait(self.delay):
            return
        for number, (who, words) in enumerate(self.pieces):
            if self.on_piece:
                self.on_piece(number)
            for _attempt in range(3):
                try:
                    ended = self.speak(who, words)
                except OSError:
                    return
                if self.halt.is_set():
                    return
                if ended:
                    break
                # Another program, such as the screen reader, talked over it.
                if self.halt.wait(1.0):
                    return
            else:
                return  # it keeps being stopped, so be quiet
        if self.on_done and not self.halt.is_set():
            self.on_done()

    def speak(self, who, words):
        """Say one piece. True if it was heard to the end."""
        names, kind, pitch, rate = ROLES[who]
        conn = _Dispatcher(self.voice)
        try:
            if who != "n":
                have = [v[0] for v in conn.voices()]
                match = next((v for n in names for v in have
                              if n in v.lower()), None)
                try:
                    conn.command("SET SELF SYNTHESIS_VOICE " + match
                                 if match else "SET SELF VOICE_TYPE " + kind)
                except Refused:
                    pass
                conn.command("SET SELF PITCH %d" % pitch)
            for event in ("END", "CANCEL"):
                conn.command("SET SELF NOTIFICATION %s ON" % event)
            conn.speak(words, max(-100, min(100, self.rate + rate)))
            return self.wait(conn)
        finally:
            conn.close()

    def wait(self, conn):
        conn.sock.settimeout(0.2)
        data, quiet = conn.early, 0
        conn.reader.close()
        while quiet < 900:  # three minutes is too long for one piece
            for line in data.split(b"\n"):
                if line.startswith(b"702 "):
                    return True
                if line.startswith(b"703 "):
                    return False
            if self.halt.is_set():
                conn.sock.sendall(b"CANCEL SELF\r\n")
                try:
                    conn.sock.recv(4096)  # until it has been heard
                except OSError:
                    pass
                return False
            try:
                more = conn.sock.recv(4096)
            except socket.timeout:
                quiet += 1
                continue
            if not more:
                raise OSError("speech-dispatcher closed the connection")
            data += more
        return True


class _Dispatcher:
    """A very small speech-dispatcher (SSIP) client with its own connection."""

    def __init__(self, voice=""):
        path = os.environ.get("SPEECHD_ADDRESS", "")
        if path.startswith("unix_socket:"):
            path = path.split(":", 1)[1]
        else:
            path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""),
                                "speech-dispatcher", "speechd.sock")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.sock.settimeout(1.0)
            self.sock.connect(path)
            self.reader = self.sock.makefile("rb")
            self.command("SET SELF CLIENT_NAME user:sona-kids-education-2:main")
            if voice:
                module, name = voice.split("|", 1)
                try:
                    self.command("SET SELF OUTPUT_MODULE " + module)
                    self.command("SET SELF SYNTHESIS_VOICE " + name)
                except Refused:
                    pass  # a voice that is no longer installed
        except OSError:
            self.sock.close()
            raise

    def command(self, text):
        """Send a command, and return the lines of the answer."""
        self.sock.sendall(text.encode("utf-8", "replace") + b"\r\n")
        answer = []
        while True:
            line = self.reader.readline()
            if not line:
                raise OSError("speech-dispatcher closed the connection")
            if line[3:4] != b"-":
                if not line.startswith(b"2"):
                    raise Refused(line.decode("utf-8", "replace").strip())
                return answer
            answer.append(line[4:].decode("utf-8", "replace").strip())

    def voices(self):
        """Voices for the current output module, as (name, language)."""
        return [tuple(v.split("\t")[:2])
                for v in self.command("LIST SYNTHESIS_VOICES") if "\t" in v]

    def speak(self, text, rate):
        self.command("SET SELF RATE %d" % rate)
        self.command("SPEAK")
        lines = [("." + s) if s.startswith(".") else s
                 for s in text.splitlines()]
        self.command("\r\n".join(lines) + "\r\n.")

    def char(self, char, rate):
        self.command("SET SELF RATE %d" % rate)
        self.command("CHAR %s" % ("space" if char == " " else char))

    def cancel(self):
        self.command("CANCEL SELF")

    def close(self):
        self.sock.close()

    @property
    def early(self):
        """Whatever has been received but not yet read."""
        self.sock.settimeout(0)
        try:
            return self.reader.peek()
        except OSError:
            return b""
        finally:
            self.sock.settimeout(0.2)


class Speaker:
    """Speaks text aloud. Falls back silently when no speech engine exists."""

    def __init__(self):
        self.enabled = True
        self.rate = 0  # -100 (slow) .. 100 (fast)
        self.voice = ""  # "module|name", or "" for the computer's own choice
        self._teller = None
        if os.environ.get("SONA_EDUCATION_SILENT"):
            self._engine = "test" if os.environ["SONA_EDUCATION_SILENT"] == "pretend" else None
        elif shutil.which("spd-say"):
            self._engine = "spd"
        elif shutil.which("espeak-ng"):
            self._engine = "espeak"
        else:
            self._engine = None
        self._proc = None
        self._conn = None

    @property
    def available(self):
        return self._engine is not None

    def _drop(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _dispatch(self, method, *args):
        """Call the dispatcher, reconnecting once. True when it worked."""
        for _attempt in range(2):
            try:
                if self._conn is None:
                    self._conn = _Dispatcher(self.voice)
                getattr(self._conn, method)(*args)
                return True
            except OSError:
                self._drop()
        return False

    def say(self, text, interrupt=True, force=False):
        """Speak text. `force` speaks even if spoken feedback is switched off
        (used when the learner explicitly presses a "Read aloud" button)."""
        if not text or not self._engine or not (self.enabled or force):
            return
        if self._engine == "test":
            self.said = text  # the tests pretend to have a voice
            return
        if interrupt:
            self.stop()
        try:
            if self._engine == "spd":
                if not self._dispatch("speak", text, int(self.rate)):
                    # Starts speech-dispatcher if it is not running yet.
                    subprocess.Popen(
                        ["spd-say", "-r", str(int(self.rate)), "--", text],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                self._proc = subprocess.Popen(
                    ["espeak-ng", "-s", str(175 + int(self.rate)), "--", text],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def set_voice(self, voice):
        self.stop()
        self.voice = voice
        self._drop()

    def tell_story(self, pieces, on_piece=None, delay=0, on_done=None):
        """Read (who, words) pieces aloud, each in its own voice. on_piece is
        told the number of each piece as it starts, from another thread."""
        if not self._engine:
            return
        if self._engine == "test":
            self.story = pieces
            return
        if self._engine != "spd" or not self._dispatch("cancel"):
            self.say(" ".join(p[1] for p in pieces), force=True)
            return
        self.stop()
        self._teller = _Teller(pieces, self.voice, int(self.rate), on_piece,
                               delay, on_done)
        self._teller.start()

    def finish(self):
        """Stop, and wait a moment until a story really has stopped."""
        teller = self._teller
        self.stop()
        if teller is not None:
            teller.join(0.6)

    def stop(self):
        """Stop only what this program is saying."""
        if self._teller is not None:
            self._teller.halt.set()
            self._teller = None
        if self._conn is not None:
            try:
                self._conn.cancel()
            except OSError:
                self._drop()
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
