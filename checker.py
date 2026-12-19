"""GIU portal checker.

Signs in to portal.giu-uni.de with your own username and password (read from
environment variables, which GitHub fills in from the repo's secrets), reads
your student pages, and sends a push notification to your phone (via the ntfy
app) when something new shows up: grades, transcript, exam seats, schedule
changes, attendance warnings.

It only ever READS pages (HTTP GET). It never submits a form, so it can't
register, evaluate, pay or change anything on your account.
"""

import difflib
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests_ntlm import HttpNtlmAuth

BASE = "https://portal.giu-uni.de"
START = BASE + "/GIUb/EXTStudent/Home.aspx"
STATE_DIR = Path(__file__).parent / "state"
DUMP_DIR = Path(__file__).parent / "dump"

# Pages we follow from Home (matched on link address or link text).
WANTED = re.compile(r"schedule|grade|transcript|exam|seat|attend|home", re.I)
# Never open these, even though opening a page is read-only.
SKIP = re.compile(r"logout|logoff|signout|sign out|evaluat|regist|reserv|financ|pay|request|thesis|delete|cancel", re.I)
# Lines that change by themselves and mean nothing.
NOISE = re.compile(r"^(Issued |Last updated|Generated |Today|Now)\b|^\d{1,2}:\d{2}(:\d{2})?$", re.I)

MAX_PAGES = 25
TIMEOUT = 40


def env(name, required=True):
    value = os.environ.get(name, "").strip()
    if required and not value:
        sys.exit(f"Missing secret {name}. Add it under Settings > Secrets and variables > Actions.")
    return value


def page_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "head", "nav", "footer"]):
        tag.decompose()
    lines = []
    for line in soup.get_text("\n").splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line and not NOISE.search(line):
            lines.append(line)
    return lines


def links(html, url):
    soup = BeautifulSoup(html, "html.parser")
    found = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"]).split("#")[0]
        text = a.get_text(" ", strip=True)
        p = urlparse(href)
        if p.scheme != "https" or p.netloc != urlparse(BASE).netloc:
            continue
        if not p.path.lower().startswith("/giub/") or not p.path.lower().endswith(".aspx"):
            continue
        if SKIP.search(href) or SKIP.search(text):
            continue
        if WANTED.search(href) or WANTED.search(text):
            found.append((href, text))
    return found


def page_name(url, text_hint=""):
    path = urlparse(url).path.rsplit("/", 1)[-1].replace(".aspx", "")
    query = urlparse(url).query
    slug = re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_") or "page"
    if query:
        slug += "_" + hashlib.sha1(query.encode()).hexdigest()[:6]
    return slug


def kind(name):
    n = name.lower()
    if "grade" in n or "transcript" in n or "mark" in n:
        return "grades"
    if "exam" in n or "seat" in n:
        return "exams"
    if "schedule" in n:
        return "schedule"
    if "attend" in n:
        return "attendance"
    return "other"


def notify(title, body, priority="default", tags=""):
    topic = env("NTFY_TOPIC", required=False)
    if not topic:
        return  # notifications are optional
    server = os.environ.get("NTFY_SERVER", "").strip() or "https://ntfy.sh"
    headers = {"Title": title.encode("utf-8"), "Priority": priority}
    if tags:
        headers["Tags"] = tags
    r = requests.post(f"{server}/{topic}", data=body.encode("utf-8")[:3900], headers=headers, timeout=20)
    r.raise_for_status()


def crawl(session):
    seen, queue, pages = set(), [(START, "Home")], {}
    while queue and len(pages) < MAX_PAGES:
        url, hint = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        r = session.get(url, timeout=TIMEOUT, allow_redirects=True)
        if r.status_code == 401:
            if not pages:
                raise PermissionError("login")
            continue
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            continue
        name = page_name(url, hint)
        pages[name] = {"url": url, "title": hint, "html": r.text, "lines": page_text(r.text)}
        for link in links(r.text, url):
            if link[0] not in seen:
                queue.append(link)
    return pages


def main():
    user, password = env("GIU_USERNAME"), env("GIU_PASSWORD")
    dump = "--dump" in sys.argv

    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 (portal checker)"
    session.auth = HttpNtlmAuth(user, password)
    try:
        pages = crawl(session)
    except PermissionError:
        notify("GIU checker: sign-in failed",
               "The portal refused your username or password. If you changed your password, "
               "update the GIU_PASSWORD secret on GitHub.", priority="high", tags="warning")
        sys.exit("Sign-in failed (401).")
    except requests.RequestException as e:
        # Portal down or slow: try again next run, no notification spam.
        sys.exit(f"Portal not reachable this time: {type(e).__name__}")

    page_key = env("PAGE_KEY", required=False)
    if page_key:
        import build_site
        build_site.build(pages, page_key)

    STATE_DIR.mkdir(exist_ok=True)
    first_run = not any(STATE_DIR.glob("*.json"))
    changes = []

    for name, page in sorted(pages.items()):
        f = STATE_DIR / f"{name}.json"
        old = json.loads(f.read_text()) if f.exists() else None
        new_lines = page["lines"]
        f.write_text(json.dumps({"url": page["url"], "lines": new_lines}, ensure_ascii=False, indent=1))
        if dump:
            DUMP_DIR.mkdir(exist_ok=True)
            (DUMP_DIR / f"{name}.html").write_text(page["html"])
        if old is None or old["lines"] == new_lines:
            continue
        added = [l[2:] for l in difflib.ndiff(old["lines"], new_lines) if l.startswith("+ ")]
        if added:
            changes.append((name, page, added))

    print(f"Read {len(pages)} pages, {len(changes)} changed.")

    if first_run:
        names = ", ".join(sorted(pages)) or "none"
        notify("GIU checker is connected ✅",
               f"I can read {len(pages)} portal pages and will tell you when something new is posted.\n\nPages: {names}",
               tags="white_check_mark")
        return

    for name, page, added in changes:
        k = kind(name + " " + page["title"])
        if k == "attendance" and not any(re.search(r"warn", l, re.I) for l in added):
            continue  # ordinary attendance updates are not worth a ping
        if k == "other":
            continue
        title = {
            "grades": "New grade posted 🎓",
            "exams": "Exam info changed 📝",
            "schedule": "Your schedule changed 📅",
            "attendance": "Attendance warning ⚠️",
        }[k]
        body = "\n".join(added[:12]) + ("\n…" if len(added) > 12 else "")
        notify(title, body, priority="high" if k in ("grades", "attendance") else "default",
               tags={"grades": "mortar_board", "exams": "memo", "schedule": "calendar",
                     "attendance": "warning"}[k])


if __name__ == "__main__":
    main()
