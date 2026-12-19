# GIU Portal Buddy

Checks portal.giu-uni.de every 30 minutes and pings your iPhone when:

- a new grade (quiz, assignment, midterm, final) is posted
- your transcript changes
- exam seats or exam dates are posted or change
- your schedule changes
- you get an attendance warning

It only reads pages. It never submits anything on your account.

It also builds your **"What's next" website** (GitHub Pages) every 15 minutes:
next class/exam with room and seat, today's classes, upcoming exams, midterm results.
The site is public but its data is encrypted with your `PAGE_KEY`; only your
passphrase opens it. Nothing private is stored in this repo.

## Setup (5 minutes)

1. **Get the ntfy app** on your iPhone (free, App Store: "ntfy").
   Tap **+** and subscribe to a topic name that nobody could guess, e.g.
   `giu-` followed by ~20 random letters and digits. Anyone who knows the
   name can read the messages, so treat it like a password.
2. **Add the secrets** in this repo: Settings → Secrets and variables → Actions → New repository secret
   - `GIU_USERNAME`: your portal username
   - `GIU_PASSWORD`: your portal password
   - `PAGE_KEY`: a passphrase you make up, to unlock your website
   - `NTFY_TOPIC`: the topic name from step 1 (optional)
3. **Turn on the website**: Settings → Pages → Source: **GitHub Actions**.
4. **Run it once**: Actions tab → "Check GIU portal" → Run workflow.
   You should get a "GIU checker is connected ✅" notification. From then on it
   runs by itself. Your site is at `https://<your-username>.github.io/giu-portal-buddy/`:
   open it in Safari, enter your passphrase once, then Share → Add to Home Screen.

If you change your portal password, update the `GIU_PASSWORD` secret.

## Stop it

Actions tab → "Check GIU portal" → ⋯ → Disable workflow.
