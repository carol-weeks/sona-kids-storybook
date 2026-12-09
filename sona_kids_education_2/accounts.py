# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Kids Education 2 contributors
"""Local learner profiles.

Each learner has a folder with their own settings and progress. An optional
password protects a profile on a shared computer. The password is stored only as a salted
PBKDF2 hash; it is a convenience lock for classrooms and families, not strong
security, and nothing ever leaves this computer.
"""

import hashlib
import hmac
import os
import re
import secrets

from .common import data_dir, load_json, save_json

MAX_NAME = 30
MIN_PIN = 4


def _hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"),
                               bytes.fromhex(salt), 200_000).hex()


class UserStore:
    def __init__(self):
        self.root = os.path.join(data_dir(), "users")
        os.makedirs(self.root, exist_ok=True)
        self.index_path = os.path.join(self.root, "users.json")
        self.index = load_json(self.index_path, {"users": [], "last": None})

    # -- queries ------------------------------------------------------------
    @property
    def users(self):
        return self.index["users"]

    @property
    def last_user(self):
        name = self.index.get("last")
        return name if self.find(name) else None

    def find(self, name):
        if not name:
            return None
        for user in self.users:
            if user["name"].lower() == name.strip().lower():
                return user
        return None

    def has_pin(self, name):
        user = self.find(name)
        return bool(user and user.get("hash"))

    def user_dir(self, name):
        user = self.find(name)
        return os.path.join(self.root, user["slug"]) if user else None

    # -- changes ------------------------------------------------------------
    def validate_new(self, name, pin, pin_again):
        """Return an error message, or None if the profile can be created."""
        name = name.strip()
        if not name:
            return "Please type a name for the profile."
        if len(name) > MAX_NAME:
            return "Please use a name of %d letters or fewer." % MAX_NAME
        if not re.search(r"\w", name):
            return "The name must contain at least one letter or number."
        if self.find(name):
            return "A profile named %s already exists." % name
        if pin or pin_again:
            if pin != pin_again:
                return "The two passwords do not match. Please try again."
            if len(pin) < MIN_PIN:
                return "A password needs at least %d characters." % MIN_PIN
        return None

    def create(self, name, pin=""):
        name = name.strip()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "user"
        taken = {u["slug"] for u in self.users}
        base, n = slug, 2
        while slug in taken:
            slug = "%s-%d" % (base, n)
            n += 1
        user = {"name": name, "slug": slug}
        if pin:
            salt = secrets.token_hex(16)
            user["salt"] = salt
            user["hash"] = _hash_pin(pin, salt)
        folder = os.path.join(self.root, slug)
        os.makedirs(folder, exist_ok=True)
        self.users.append(user)
        self.index["last"] = name
        self._save()
        return folder

    def verify(self, name, pin):
        user = self.find(name)
        if not user:
            return False
        if not user.get("hash"):
            return True
        return hmac.compare_digest(_hash_pin(pin, user["salt"]), user["hash"])

    def remember(self, name):
        user = self.find(name)
        self.index["last"] = user["name"] if user else None
        self._save()

    def _save(self):
        save_json(self.index_path, self.index)
