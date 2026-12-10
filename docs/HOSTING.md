# Host the dashboard on Cloudflare

You can put the dashboard online for free, so you can use it from any device
and your progress follows you. A Cloudflare Worker serves the dashboard and
stores progress, plans, and journals in a D1 database. Cloudflare Access puts a
sign-in in front of it, so only the people you allow can open it.

Each person who signs in gets their own profile, kept under the email address
they sign in with. Nobody can see or change another person's progress, plan,
journal, or lab results.

Your lab code still runs on your computer. To show test results on the hosted
dashboard, run `python3 fde.py sync` after you test.

## What gets published

The Worker publishes only `dashboard/`, `curriculum/`, and
`docs/REFERENCES.md`. `.assetsignore` leaves out everything else, including
`labs/`, the reference solutions, and `progress/`.

Each person's profile holds their own copy of these files:

| Local file | Hosted copy |
| --- | --- |
| `progress/state.json` | Saved by the dashboard as you work. |
| `progress/plan.json` | Saved by the setup screen. |
| `progress/journal.md` | Saved by the journal on the **Progress** page, or by `python3 fde.py log`. |
| `progress/progress.json` | Sent by `python3 fde.py sync`. |

## Before you begin

- A Cloudflare account. The Workers, D1, and Zero Trust free plans cover this
  project. Zero Trust is free for up to 50 users.
- Node.js 18 or later, for the `npx wrangler` commands.

## Set it up

1. In the project folder, sign in to Cloudflare:

   ```sh
   npx wrangler login
   ```

1. Create the database:

   ```sh
   npx wrangler d1 create fde-progress
   ```

   Copy the `database_id` it prints into `wrangler.jsonc`, in place of
   `REPLACE_WITH_YOUR_DATABASE_ID`. The Worker creates its table on first use.

1. Deploy:

   ```sh
   npx wrangler deploy
   ```

   It prints your address, for example
   `https://fde-dashboard.yourname.workers.dev`. Until you finish the next
   step, the dashboard loads but can't save, and every request for your
   progress returns `503`. That's deliberate: the Worker refuses to store
   anything until a sign-in protects it.

1. Turn on Cloudflare Access for the address:

   1. In the Cloudflare dashboard, go to **Workers & Pages**, select
      **fde-dashboard**, then **Settings**.
   1. Under **Domains & Routes**, find the `workers.dev` row and turn on
      **Cloudflare Access**. If Cloudflare asks you to set up Zero Trust,
      choose a team name and the **Free** plan.
   1. Select **Manage Cloudflare Access**. Make sure the application's policy
      allows only your email address, for now. To add other people later, see
      [Add people](#add-people).

1. Copy two values into the `vars` section of `wrangler.jsonc`:

   `ACCESS_TEAM_DOMAIN`
   : Your team domain, for example `yourteam.cloudflareaccess.com`. It's in
     Zero Trust under **Settings** > **Team name and domain**.

   `ACCESS_AUD`
   : The **Application Audience (AUD) Tag** on your Access application's
     **Overview** tab.

   Keep these in `wrangler.jsonc` rather than the Cloudflare dashboard, because
   each `wrangler deploy` replaces values set in the dashboard.

1. Deploy again:

   ```sh
   npx wrangler deploy
   ```

1. Open your address. Access asks for your email address and sends you a code.
   After you sign in, the dashboard opens and starts saving.

The Worker checks the Access sign-in itself, as well as Access checking it in
front. If you later add a custom domain and forget to protect it, the Worker
still refuses to read or write your progress there.

## Add people

1. In Zero Trust, open your Access application and edit its policy.
1. Add each person's email address to the **Include** rule. The Zero Trust
   Free plan allows up to 50 people.
1. Send them your address. They sign in with a code sent to their email, and
   start with an empty profile and the setup screen.

To remove someone, take their address out of the policy. Their profile stays in
the database, but nobody can reach it.

Each profile's browser copy is also kept apart, so people can share a
computer. Each person signs out from **Settings** with **Sign out**.

## Move your existing progress

The hosted dashboard starts empty, apart from what your browser already holds.

- **Checklists, quizzes, notes, and exams:** open the hosted dashboard in the
  browser you've been using. The browser's copy is newer, so the dashboard
  sends it up. From another browser, use **Settings** > **Export** locally,
  then **Import** on the hosted dashboard.
- **Your plan:** open the setup screen on the hosted dashboard and save it.
- **Lab results:** run `python3 fde.py sync`. Set it up as described in the
  next section.

## Connect the command line

`fde.py` can't sign in with a browser, so it uses an Access service token.

1. In Zero Trust, go to **Access** > **Service credentials** >
   **Service Tokens**, and create a token. Copy the **Client ID** and
   **Client Secret**. Cloudflare shows the secret only once.
1. Open your Access application, and add a policy with the action
   **Service Auth** that includes that service token.
1. A service token isn't a person, so link it to your profile. In
   `wrangler.jsonc`, add its client ID and your email address to
   `SERVICE_TOKENS`, then run `npx wrangler deploy`:

   ```jsonc
   "SERVICE_TOKENS": { "your-client-id.access": "you@example.com" }
   ```

   The client ID isn't secret, so it's safe in `wrangler.jsonc`. Each person
   who uses `fde.py sync` needs their own service token and their own line.
1. Add these to your shell profile, such as `~/.zshrc`, with your own values:

   ```sh
   export FDE_SITE="https://fde-dashboard.yourname.workers.dev"
   export FDE_ACCESS_CLIENT_ID="your-client-id.access"
   export FDE_ACCESS_CLIENT_SECRET="your-client-secret"
   ```

   Don't commit them. Anyone with the token can read and change your profile.

1. Run:

   ```sh
   python3 fde.py sync
   ```

`sync` does the following:

- Sends `progress/progress.json`, your lab results, to the hosted dashboard.
- Copies the hosted progress to `progress/state.json` if it's newer, so the day
  locks in `fde.py` match the dashboard.
- Copies the hosted plan to `progress/plan.json`.
- Copies the hosted journal to `progress/journal.md`. If your local journal has
  entries the hosted one lacks, `sync` leaves it alone and saves the hosted
  copy as `progress/journal.hosted.md` instead.

While `FDE_SITE` is set, `python3 fde.py log` adds entries to the hosted
journal. To go back to working only on your computer, unset `FDE_SITE`.

## Update the hosted dashboard

After you change the dashboard or the curriculum, for example after
`git pull`, run `npx wrangler deploy`. Open dashboards show **Reload now**
within about 15 seconds.

## Run it on your computer

To try the Worker without deploying it:

1. Create `.dev.vars` in the project folder, containing:

   ```sh
   ALLOW_LOCAL_DEV=1
   ```

1. Run `npx wrangler dev` and open `http://localhost:8787`.

Without a sign-in, everything goes to a profile called `dev@localhost`. To try
another profile, add `DEV_USER=someone@example.com` to `.dev.vars` and restart.

`ALLOW_LOCAL_DEV` skips the sign-in only on `localhost`, so it can't open the
deployed site, even if it's set there by mistake. Wrangler stores the local
database in `.wrangler/`, which Git ignores.

## Free plan limits

The dashboard checks for changes every 15 seconds while its tab is visible,
and not at all while it's hidden. Each check uses three Worker requests, well
within the free plan's 100,000 requests a day. The dashboard's own files don't
count toward that limit.
