# Roadmap

Planned improvements, in order. Start a new session for each item, and point it
at this file, `README.md`, and `docs/design/DESIGN.md`.

## This week

1. Check the setup screen, the Nunito font, and the select menus in Chrome at
   phone, laptop, and wide-screen sizes. Fix what looks off.
2. Save browser progress (checklists, quiz answers, notes, scenarios, and mock
   exams) to `progress/state.json` through the local server, as the study plan
   already is.
3. Add a GitHub Actions workflow that runs `python3 fde.py verify` on every push.

## Progression and top bar

1. Lock days you haven't qualified for. Day N opens when day N-1 is complete:
   its lab tests pass (if it has a lab) and every quiz question is answered.
   Locked days show their title and Brief tab only, with a lock and the reason.
   A week's scenarios open with its review day, once that week's labs are
   complete, and the mock exam unlocks after day 7. Enforce this in `fde.py`
   too, so `watch` and `test` mention it.
2. Remove the search field. With locked days, it mostly finds content you can't
   open yet, and 21 days fit in the curriculum view.
3. Replace the bell with a status chip in the top bar, such as "On track" or
   "2 days behind", that opens the alerts list. It shows the same information
   without an unread dot to clear.

## End of week 1

1. Add a bookmarks page.
2. When you fall behind, offer to rebuild the plan from today.
3. Keep the mock exam timer and answers when the page reloads.
4. Update only the changed part of the page when you tick a box, so focus and
   scroll position stay put.
5. Fix the items on your friction list.

## Before week 3

1. Add a Codespaces configuration that starts `python3 fde.py` on open.
2. Add about $10 of API credit and run the live lab tests with `FDE_LIVE=1`.

## Multi-user hosting on a VPS or NAS

Goal: several learners, each with a private, isolated workspace, reachable only
by invited people.

Approach: one container per user, behind private network access. Rebuilding as
a multi-user web app with accounts, a database, and a code sandbox is a later
option, and only worth it if this becomes a product for people outside your own
circle.

1. Add a `Dockerfile` with Python, the repository, `fde.py`, and code-server,
   which is VS Code in the browser.
2. Add a `docker-compose.yml` template for one user's workspace, with its own
   copy of the repository and its own `progress/` folder.
3. Add a script that creates a user: it copies the repository, then starts that
   user's container.
4. Let `fde.py serve` listen beyond `127.0.0.1` inside a container. This is safe
   only behind the proxy and sign-in.
5. Put Caddy or Traefik in front for HTTPS, with a per-user address.
6. Restrict access with Tailscale, so nothing is public, or with Authentik or
   Authelia if users need to sign in from the internet.
7. Set memory limits of about 0.5–1 GB per active user, and stop idle containers.

Requires item 2 of "This week", so each user's progress lives in their own
`progress/` folder.

## After the program

1. Convert the font to WOFF2 to cut it from about 277 KB to about 60 KB.
2. Add dark mode and keyboard shortcuts.
3. Review accessibility with a screen reader.
4. Add an optional TypeScript track for the tool-use and MCP labs.
