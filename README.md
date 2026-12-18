# GIU Portal Buddy

Checks portal.giu-uni.de every 30 minutes and pings your iPhone when:

- a new grade (quiz, assignment, midterm, final) is posted
- your transcript changes
- exam seats or exam dates are posted or change
- your schedule changes
- you get an attendance warning

It only reads pages. It never submits anything on your account.

**Keep this repo private.** It stores what it reads from your portal in `state/`.

## Setup (5 minutes)

1. **Get the ntfy app** on your iPhone (free, App Store: "ntfy").
   Tap **+** and subscribe to a topic name that nobody could guess, e.g.
   `giu-` followed by ~20 random letters and digits. Anyone who knows the
   name can read the messages, so treat it like a password.
2. **Add 3 secrets** in this repo: Settings → Secrets and variables → Actions → New repository secret
   - `GIU_USERNAME`: your portal username
   - `GIU_PASSWORD`: your portal password
   - `NTFY_TOPIC`: the topic name from step 1
3. **Run it once**: Actions tab → "Check GIU portal" → Run workflow.
   You should get a "GIU checker is connected ✅" notification. From then on it
   runs by itself.

If you change your portal password, update the `GIU_PASSWORD` secret.

## Stop it

Actions tab → "Check GIU portal" → ⋯ → Disable workflow.
