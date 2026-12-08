# Climbing Gym

An Android-first app for climbing gyms, written in Python with [Flet](https://flet.dev) 1.x.
The gym has three walls (Front, Middle, Back), each split into numbered sections, and each
section into named subsections (e.g. Back 1 is S-Curve and The Point). Sections and
subsections have their own photos; a climb lists the subsections it crosses.

What the app does:

- Browse walls, sections and climbs, with photos, filters and a search across the gym
  (sort by grade, location or rating).
- Log climbs (flash, send or repeat) with your own grade and a 1-5 rating, and see
  everyone's logs, the average grade and the average rating on each climb.
- Comment on climbs.
- A profile with your picture, hardest send and send history, and a leaderboard ranked by
  hardest send. Whoever is #1 gets a special ring around their picture, worked out
  automatically (ties share it).
- Add friends by name and see each friend's hardest send and when they last climbed.
- Accounts with roles: members, plus employees and admins who manage climbs and
  sections and moderate logs and comments.

See [docs/architecture.md](docs/architecture.md) for how the app is structured and
[CONTRIBUTING.md](CONTRIBUTING.md) for how to add a feature.

## Setup (Windows)

Requires Python 3.11+ (the team standard is 3.12) and Git.

```powershell
git clone https://github.com/Brycensd/CS498_project.git
cd CS498_project
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install --group dev
pre-commit install
```

`--group dev` needs pip 25.1 or newer, which the upgrade step provides. It installs Flet
with its CLI, desktop and web runners, plus pytest, ruff and pre-commit.

In VS Code, pick `.venv\Scripts\python.exe` as the interpreter (Ctrl+Shift+P →
"Python: Select Interpreter").

## Run

```powershell
flet run                 # desktop window
flet run --web           # in a browser
flet run -d -r           # desktop, hot reload on file changes
flet run --android -d -r # on a phone running the Flet app (scan the QR code)
```

`-d -r` reloads the app whenever any file under `src/` is saved; without it only
`main.py` is watched.

To try the in-memory app as another role, set `DEMO_ROLE` to `guest`, `member`, `employee`
or `admin` before running, or add a `DEMO_ROLE=...` line to `src/.env`. It changes the demo
user's role for that run only; `guest` runs with nobody signed in. On Supabase it is
ignored: your role is your account's (see Accounts below).

```powershell
$env:DEMO_ROLE = "employee"; flet run   # PowerShell; clear with Remove-Item Env:DEMO_ROLE
DEMO_ROLE=employee flet run             # bash / zsh
```

## Database (Supabase)

Without configuration the app runs on seeded in-memory data that resets every launch. To use
the team's Supabase database instead, copy `src/.env.example` to `src/.env` and fill in the
project URL and the **anon / publishable** key (Supabase dashboard: Project Settings -> API).
The log then says `Using Supabase at ...`. `src/.env` is git-ignored; never commit keys, and
never use the `service_role` key in the app.

`flet build apk` packages `src/.env` into the APK, so the phone app uses the same database.
Build without that file and the APK runs on the in-memory seed.

To set up a new Supabase project, run `supabase/migrations/*.sql` and then
`supabase/seed.sql` in its SQL editor.

An existing project needs each new migration run in the SQL editor, then `supabase/seed.sql`
again (it skips rows that already exist). Note that `20261206000000_walls.sql` replaces the
old numbered sections, which deletes their placeholder climbs and every ascent and comment
on them.

`supabase/seed.sql` is generated from the in-memory seed in `src/core/memory_repo.py`:
after changing that, run `python supabase/generate_seed.py` (a test fails until you do).

### Accounts

On Supabase, people sign in with an app account (email and password), made with
**Sign in → Create account** on the home page; nobody needs a Supabase account. New
accounts are members. Without signing in you are a guest and can only browse.

- Email confirmation: turn off **Confirm email** under Authentication → Sign In / Providers
  in the dashboard, or new accounts must click an emailed link first (the free plan only
  sends a few such emails an hour).
- Make someone an employee or admin: Table Editor → `app_users`, find their row (the
  `display_name` they chose) and change `role`. They see the change after signing in again.
- The sign-in is saved on the device (`~/.climbing-gym/session.json` on a computer), so
  the app remembers you until you sign out from your profile.

What each role may do (the database enforces it, not just the app):

- Guests (not signed in) can only browse.
- Members log climbs, comment, edit their own profile (including uploading a picture)
  and add friends, and can delete
  their own logs and comments. Your friends list is private to you.
- Employees and admins can also add, edit and archive climbs, change section photos and
  subsection names and photos (the Manage tab), and delete anyone's logs and comments.

See `supabase/migrations/20261205000000_accounts.sql`,
`20261206000000_staff_climb_writes.sql`, `20261208000000_staff_section_edits.sql` and
`20261210000000_moderation_and_ratings.sql`. Profile pictures go in a public Storage
bucket, `avatars`, where each user can only write their own folder
(`20261213000000_avatar_uploads.sql`). The seeded climbers (Daniel Woods and the
others) have no accounts; they stay as sample data for the leaderboard.

## Test and lint

```powershell
pytest
ruff check .
ruff format .
```

CI runs the same checks on every pull request.

## Build the Android APK

```powershell
flet build apk
```

The first build downloads Flutter, a JDK and the Android SDK (several GB) and takes a
while; later builds are much faster. The APK is written to `build/apk/`. Install it on a
phone with USB debugging enabled using `adb install build/apk/<name>.apk`, or copy the
file to the phone.

APK builds are slow, so day-to-day development uses `flet run`; build the APK occasionally
(or have one person own it) to catch Android-only issues early.

## Project layout

```
src/main.py          entry point
src/core/            framework (reviewed changes only)
src/features/        one folder per feature; copy _template/ to start
src/assets/          icon and wall photos
tests/               pytest suite
```
