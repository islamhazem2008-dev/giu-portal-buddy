"""Turns the portal pages into your website's data, encrypted with PAGE_KEY.

The website is public (GitHub Pages), but data.json is AES-encrypted: without
your passphrase it is random bytes. The page decrypts it in your browser.
"""

import base64
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SITE = Path(__file__).parent / "site"
DAYS = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
JS_DAY = {"Sunday": 0, "Monday": 1, "Tuesday": 2, "Wednesday": 3, "Thursday": 4, "Friday": 5, "Saturday": 6}
MONTHS = "January February March April May June July August September October November December".split()


def course(name):
    """'GIU-Cairo.X 3rd - INCS104 Data Structures - Winter 2026' -> 'Data Structures'"""
    parts = [p.strip() for p in name.split(" - ")]
    if len(parts) > 1 and parts[0].startswith("GIU"):
        parts = parts[1:]
    if len(parts) > 1 and re.search(r"(Winter|Spring|Summer)\s+\d{4}", parts[-1]):
        parts = parts[:-1]
    name = " - ".join(parts)
    name = re.sub(r"^[A-Z]{2,5}\d{3}[A-Z]?\s+", "", name)   # leading code
    name = re.sub(r"\s+[A-Z]{2,5}\d{3}[A-Z]?$", "", name)   # trailing code
    return name.strip()


def page(pages, key):
    for name, p in pages.items():
        if name.lower().startswith(key.lower()):
            return p["lines"]
    return []


def parse_schedule(lines):
    periods = []
    for i, l in enumerate(lines):
        m = re.fullmatch(r"(\d{1,2}:\d{2})-(\d{1,2}:\d{2})", l)
        if m:
            periods.append(m.groups())
    classes, i = [], 0
    while i < len(lines):
        if lines[i] in DAYS and periods:
            day, i, slot = lines[i], i + 1, 0
            while slot < len(periods) and i < len(lines) and lines[i] not in DAYS:
                if lines[i] == "Free":
                    i += 1
                else:
                    n, r, g, k = (lines[i:i + 4] + ["", "", "", ""])[:4]
                    s, e = periods[slot]
                    classes.append({"day": JS_DAY[day], "s": s, "e": e, "n": n, "r": r, "g": g, "k": k})
                    i += 4
                slot += 1
        else:
            i += 1
    return classes


def to24(t):
    return datetime.strptime(t, "%I:%M:%S %p").strftime("%H:%M")


def parse_exams(lines):
    if "Exam Type" not in lines:
        return []
    rest, exams = lines[lines.index("Exam Type") + 1:], []
    for j in range(0, len(rest) - 7, 8):
        c, _, d, s, e, hall, seat, kind = rest[j:j + 8]
        m = re.fullmatch(r"(\d{1,2}) - (\w+) - (\d{4})", d)
        if not m or m.group(2) not in MONTHS:
            continue
        iso = f"{m.group(3)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}"
        exams.append({"d": iso, "n": course(c), "t": to24(s), "te": to24(e),
                      "r": f"Hall {hall} · seat {seat}", "x": kind})
    return sorted(exams, key=lambda x: (x["d"], x["t"]))


def parse_midterms(lines):
    if "Percentage" not in lines:
        return []
    rest, out = lines[lines.index("Percentage") + 1:], []
    for j in range(0, len(rest) - 1, 2):
        try:
            out.append([course(rest[j]), round(float(rest[j + 1]), 2)])
        except ValueError:
            break
    return sorted(out, key=lambda x: -x[1])


def parse_warnings(lines):
    return [l for l in lines if re.search(r"warning|drop", l, re.I) and not l.startswith(("Level ", "Please"))]


def encrypt(obj, passphrase):
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000).derive(passphrase.encode())
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def build(pages, passphrase):
    data = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "classes": parse_schedule(page(pages, "GroupSchedule")),
        "exams": parse_exams(page(pages, "ViewExamSeat")),
        "midterms": parse_midterms(page(pages, "CheckGrade_m")),
        "warnings": parse_warnings(page(pages, "ClassAttendance")),
    }
    SITE.mkdir(exist_ok=True)
    (SITE / "data.json").write_text(json.dumps(encrypt(data, passphrase)))
    return data
