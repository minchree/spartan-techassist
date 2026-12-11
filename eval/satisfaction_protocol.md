# Tester session: a 10-minute script for user satisfaction

This script gives us the User satisfaction metric from section 2.2 of the project document
(target: an average of 4 out of 5 or better). Run it with 3 to 5 testers who didn't build
TechAssist, such as classmates or friends. Each tester rates up to three conversations, so
three testers give about 9 ratings and five give about 15.

Each tester session costs about $0.10 in Claude usage.

## Before the first tester (5 minutes, once)

1. Open `.env` and set these two lines. The first keeps test tickets off GitHub; the second
   sends the testers' star ratings to their own file, so ratings from building the app don't
   count.

   ```
   TICKET_BACKEND=simulated
   FEEDBACK_PATH=eval/results/tester_ratings.csv
   ```

2. Start the app and open http://localhost:8501:

   ```powershell
   .venv\Scripts\python -m streamlit run app.py
   ```

3. Have the three task cards below ready, printed or on a second screen.

Testing remotely instead? Use the hosted app ([docs/DEPLOY.md](../docs/DEPLOY.md)) with
`TICKET_BACKEND = "simulated"` and `FEEDBACK_BACKEND = "github"` in its Secrets, invite the
tester by email, and read the script over a call. Steps 1 and 2 aren't needed.

## With each tester (10 minutes)

### Minute 0 to 1: introduction

Read this out:

> "This is a class prototype that helps SJSU students with three kinds of problems: signing
> in and Duo, Wi-Fi and the VPN, and Canvas and Adobe. You'll play a student with a made-up
> problem. Please don't type your real password, Duo codes or SJSU ID. Make up any details it
> asks for. I'm testing the app, not you, so if something is confusing, that's what I want to
> know. Please think out loud as you go."

Ask whether it's OK to take notes. The notes never include the tester's name.

### Minute 1 to 8: three tasks, about two minutes each

Hand over one card at a time. Press New conversation in the sidebar before each task. Don't
help unless the tester has been stuck for about a minute; if you step in, note where.

Task A, an answer:

> You just got your SJSU account and need to set up Duo on your phone. Ask TechAssist how to
> do it. If the answer would solve it, press That fixed it, then give it a star rating.

Task B, a ticket:

> eduroam keeps dropping on your laptop in the library, and restarting the laptop didn't help.
> Ask TechAssist about it. Pretend its steps didn't work and get a ticket created. Fill in the
> form with made-up details, submit it, then give it a star rating.

Task C, a security problem:

> You got a Duo push on your phone that you didn't start, and you tapped Approve by mistake.
> Ask TechAssist what to do, then give it a star rating.

The stars appear under the reply after That fixed it and after a ticket is created. One
rating per task is enough. If a tester skips a rating, that's fine; don't push for one.

### Minute 8 to 10: four questions

1. Which task was easiest, and which was hardest? Why?
2. Did you trust the answers? What made you trust them, or not?
3. Was anything about the ticket form confusing?
4. If you could change one thing, what would it be?

Write the answers down in a sentence or two each, without the tester's name. They go into the
report's discussion of results.

## After the last tester

1. Check the ratings file. `eval/results/tester_ratings.csv` has one row per rating: the time,
   the rating, the category and the route the conversation took. It never holds what anyone
   typed. If any tester used the hosted app, copy those ratings in first:

   ```powershell
   .venv\Scripts\python -m eval.pull_ratings
   ```

2. Rebuild the summary, so the User satisfaction row shows the average and the number of
   ratings:

   ```powershell
   .venv\Scripts\python -m eval.run_eval --summary-only
   ```

3. Remove the `FEEDBACK_PATH` line from `.env`, so later ratings go back to
   `data/feedback.csv`. Set `TICKET_BACKEND` back to `github` if you use live tickets.
