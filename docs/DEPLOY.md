# Put TechAssist online with Streamlit Community Cloud

This gives the app a permanent link that teammates and testers can open from any browser.
Hosting is free. Each conversation uses Claude from your Claude Console account, about
2 to 3 cents each in the evaluation, the same as running it on your laptop.

You need about 20 minutes and three accounts you already have or can create for free:
GitHub (minchree), the Claude Console, and Streamlit Community Cloud. Every step below
happens in your own browser. Nobody else needs your passwords or keys.

## What runs where

| | On your laptop | On Streamlit Community Cloud |
|---|---|---|
| Claude credentials | `ant auth login` profile | An API key in the app's Secrets |
| Knowledge base | `data/chroma`, built once with `ingest build` | Built on the first start from `data/raw` (about a minute) |
| Tickets | `TICKET_BACKEND` in `.env` | `TICKET_BACKEND` in Secrets. Simulated tickets are lost when the app restarts |
| Star ratings | `FEEDBACK_PATH` in `.env` | Comments on one GitHub issue, "TechAssist tester ratings", in the private tickets repo (`FEEDBACK_BACKEND=github`) |
| Code updates | Edit and rerun | Push to `main` on GitHub; the app updates within a minute |

## 1. Create a Claude API key with a spending limit

The hosted app can't use your `ant auth login` sign-in, which lives only on your laptop. It
needs an API key.

1. Open the Claude Console at https://platform.claude.com and sign in with the account you
   used for `ant auth login`.
2. Make a workspace just for the hosted app, so it gets its own spending limit: open
   https://platform.claude.com/settings/workspaces/new and name it `techassist-cloud`.
3. Set its limit: open https://platform.claude.com/spending/spend-limits. Under
   Workspace limits, pick `techassist-cloud`, click Set limit next to Monthly spend limit,
   and enter a small amount such as $10. When the app reaches it, Claude stops answering
   until the next month or until you raise it. The page may ask for an email address for
   alerts first.
4. Create the key: open https://platform.claude.com/keys/api-keys, click Create key (if it
   first offers other ways to connect, click Continue with an API key), and choose:
   - Name: `techassist-streamlit`
   - Expires: a custom date after the end of the semester (you can't change it later)
   - Linked account: your own name
   - Scope: the `techassist-cloud` workspace
5. The Console shows the key only once. Leave that tab open and do sections 2 and 3 in a
   new tab, then copy the key when section 3 asks for it. Don't paste it into a chat, a
   document, or a file in the repository. If you lose it, delete it and create another.

Check Billing (https://platform.claude.com/spending/billing) too: with auto-reload off,
the account can't spend more than the credits already in it.

## 2. Sign in to Streamlit Community Cloud with GitHub

1. Go to https://share.streamlit.io and click Continue to sign-in.
2. Click Continue with GitHub and sign in as `minchree`.
3. GitHub asks you to authorize the "Streamlit Community Cloud" app. Read what it asks for,
   then approve it. Streamlit then asks for permission to see your repositories; the
   TechAssist code repo is public, so the public-repository permission is enough.
4. Fill in your account details and accept Streamlit's terms.

## 3. Deploy the app

1. In your Streamlit workspace, click Create app (upper right), then "Yup, I have an app".
2. Fill in:
   - Repository: `minchree/spartan-techassist`
   - Branch: `main`
   - Main file path: `app.py`
   - App URL: pick a short subdomain, for example `spartan-techassist`
3. Click Advanced settings.
   - Python version: 3.12
   - Secrets: paste the block below, then replace the two placeholders with the Claude key
     from step 1 and the GitHub token from your `.env` (the `GITHUB_TOKEN` line, which only
     reaches the private tickets repo). Keep the quotes.

   ```toml
   ANTHROPIC_API_KEY = "paste-the-claude-key-here"
   TICKET_BACKEND = "simulated"
   FEEDBACK_BACKEND = "github"
   GITHUB_TOKEN = "paste-the-github-token-here"
   GITHUB_TICKETS_REPO = "minchree/spartan-techassist-tickets"
   ```

   Streamlit turns each of these lines into an environment variable, the same names the app
   reads from `.env` on your laptop. `TICKET_BACKEND = "simulated"` keeps test tickets off
   GitHub. Change it to `"github"` only if you want testers' tickets to become real issues.
4. Click Save, then Deploy. The first start installs the packages (about 5 minutes) and then
   builds the knowledge base while the page says "Getting TechAssist ready" (about a minute).
5. When the welcome screen appears, ask one of the example questions. The sidebar should show
   no yellow warnings, Ticket backend Simulated, and the model.

## 4. Make the app private and invite your team

The code repo is public, so the app starts public: anyone who finds the link could use it and
spend your Claude credit. Switch it to private before sharing the link.

1. In your Streamlit workspace, click the ⋮ menu next to the app, then Settings.
2. Open Sharing. Under "Who can view this app", choose "Only specific people can view this
   app". Save.
3. Open the app and click Share (upper right). Enter a teammate's email and click Invite.
   Repeat for each person. Each one gets an email with the link. They sign in with Google, or
   with a one-time emailed link if their email isn't a Google account.
4. To remove someone later, open Share again and click the X next to their name.

Streamlit allows one private app per account at a time.

## 5. Changing the app later

- Edit the code on your laptop, run the tests, commit and push to `main`. The hosted app picks
  up the change within about a minute. A change to `requirements.txt` reinstalls everything,
  which takes a few minutes.
- To change a setting or rotate a key: app Settings, then Secrets. Edit, save, and the app
  restarts with the new values.
- After 12 hours without visitors the app goes to sleep. The next visitor clicks "Yes, get
  this app back up!" and waits while it starts; if the server was replaced, it rebuilds the
  knowledge base too, which adds about a minute.

## 6. Tester ratings from the hosted app

With `FEEDBACK_BACKEND = "github"`, every star rating is also saved as a comment on the issue
"TechAssist tester ratings" in the private tickets repo. The comment holds the rating, the
category, the route and the time, never anything the tester typed. To bring the ratings into
the evaluation, run these on your laptop:

```powershell
.venv\Scripts\python -m eval.pull_ratings
```

```powershell
.venv\Scripts\python -m eval.run_eval --summary-only
```

The first copies new ratings into `eval/results/tester_ratings.csv` (running it twice adds
nothing twice). The second rebuilds the User satisfaction row in `eval/results/summary.md`.

Only ratings from the tester sessions in `eval/satisfaction_protocol.md` belong in that
number. If teammates rate conversations while trying the app, set `FEEDBACK_BACKEND` to
`"file"` in Secrets until the real sessions, or delete their comments on the issue before
you pull.

## 7. Taking it down

In your Streamlit workspace, click the ⋮ menu next to the app, then Delete, and type the
confirmation it asks for. Then delete the `techassist-streamlit` key on the Console's API keys
page, so it can't be used again.

## If something goes wrong

| What you see | What to do |
|---|---|
| Yellow warning "No Anthropic credentials found" | The `ANTHROPIC_API_KEY` line is missing or misspelled in Secrets |
| Answers fail with a spend-limit message in the logs | The workspace reached its monthly limit; raise it on the spend limits page |
| "Knowledge base not ready" in the logs, or every question gets "no SJSU source confirms this" | Click Manage app (lower right of the app) to read the logs, then choose Reboot from the ⋮ menu next to the app in your workspace |
| A Chroma error about `sqlite3` in the logs | Tell the team; Chroma needs SQLite 3.35 or newer, and the fix is to add `pysqlite3-binary` |
| "This app has gone over its resource limits" | Reboot the app. Community Cloud gives each app up to about 2.7 GB of memory |
