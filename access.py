"""Who may see what: the teacher PIN and one PIN for the parent of every student.

The PINs are never saved as they are. We save a "hash" of each one in pins.json,
so nobody can read a PIN by opening the file.
After 5 wrong tries the door is locked for one minute.
"""
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

PIN_FILE = "pins.json"
TRIES = 5
WAIT = 60  # seconds


def load():
    try:
        return json.loads(Path(PIN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(pins):
    Path(PIN_FILE).write_text(json.dumps(pins, ensure_ascii=False, indent=2), encoding="utf-8")


def parent(name):
    """The key of the parent of one student."""
    return "parent:" + name


def valid(pin):
    return isinstance(pin, str) and len(pin) == 4 and all(c in "0123456789" for c in pin)


def scramble(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 100_000).hex()


class Doors:
    """Checks the PINs and counts the wrong tries."""

    def __init__(self):
        self.wrong = {}  # key -> how many wrong tries
        self.locked = {}  # key -> when it opens again

    def has(self, key):
        return key in load()

    def set(self, key, pin):
        if not valid(pin):
            return False
        pins = load()
        salt = os.urandom(16).hex()
        pins[key] = {"salt": salt, "hash": scramble(pin, salt)}
        save(pins)
        self.wrong.pop(key, None)
        self.locked.pop(key, None)
        return True

    def remove(self, key):
        pins = load()
        if pins.pop(key, None) is not None:
            save(pins)
        self.wrong.pop(key, None)
        self.locked.pop(key, None)

    def check(self, key, pin, now=None):
        """Return (True, 0) if the PIN is right, else (False, seconds to wait)."""
        now = time.monotonic() if now is None else now
        left = self.locked.get(key, 0) - now
        if left > 0:
            return False, int(left) + 1
        saved = load().get(key)
        if saved and valid(pin) and hmac.compare_digest(scramble(pin, saved["salt"]), saved["hash"]):
            self.wrong.pop(key, None)
            return True, 0
        self.wrong[key] = self.wrong.get(key, 0) + 1
        if self.wrong[key] >= TRIES:
            self.wrong.pop(key)
            self.locked[key] = now + WAIT
            return False, WAIT
        return False, 0
