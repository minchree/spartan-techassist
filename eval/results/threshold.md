# Retrieval score threshold

Run 2026-12-10. Score = 1 − cosine distance of the top passage (all-MiniLM-L6-v2, Chroma cosine space).

- In-scope questions: 12, retrieved with their category plus GENERAL.
- Off-topic questions: 12, retrieved with no filter (their highest possible score).
- **Chosen `RETRIEVAL_MIN_SCORE` = 0.40.** In-scope below it: 0. Off-topic at or above it: 1.
- Highest off-topic score 0.512; lowest in-scope score 0.444.

How it was chosen: every midpoint between neighbouring scores was tried; the cutoff that misfiles the fewest questions wins, and ties go to the one farthest from any score. The value in `.env.example` and `config.py` is this cutoff rounded to two decimals, which classifies every question the same way.

This cutoff is the second line of defence. Intake labels out-of-scope messages UNKNOWN and routes them to the polite out-of-scope reply before any retrieval, so an off-topic question only meets this check if Intake misfiles it.

## Distributions

In-scope (each # is one question):

```
0.40–0.45  #
0.45–0.50  ##
0.50–0.55  ##
0.55–0.60  ##
0.60–0.65  ###
0.65–0.70  #
0.70–0.75  #
```

Off-topic:

```
0.10–0.15  ##
0.15–0.20  #
0.25–0.30  ####
0.30–0.35  ###
0.35–0.40  #  <- cutoff
0.50–0.55  #
```

| Group | Scores, highest first |
|---|---|
| In-scope | 0.704, 0.656, 0.642, 0.634, 0.627, 0.577, 0.558, 0.548, 0.514, 0.488, 0.467, 0.444 |
| Off-topic | 0.512, 0.352, 0.345, 0.342, 0.312, 0.291, 0.291, 0.288, 0.279, 0.183, 0.148, 0.116 |

## Every question

| Group | Question | Category | Top score | Top passage | Answered? |
|---|---|---|---|---|---|
| in-scope | I forgot my SJSUOne password and can't sign in. | LOGIN_MFA | 0.704 | Login for the First Time | yes |
| in-scope | How do I add a second phone or a tablet to Duo? | LOGIN_MFA | 0.656 | Login for the First Time | yes |
| in-scope | My laptop won't connect to eduroam. | WIFI_VPN | 0.642 | Wi-Fi Set Up Guide for Windows Devices on eduroam (PDF) | yes |
| in-scope | Duo push notifications aren't showing up on my phone. | LOGIN_MFA | 0.634 | Login for the First Time | yes |
| in-scope | Can I use eduroam when I visit another university? | WIFI_VPN | 0.627 | Internet and Network Access | yes |
| in-scope | Who do I email if Adobe Creative Cloud isn't working? | CANVAS_SOFTWARE | 0.577 | Adobe Creative Cloud FAQs | yes |
| in-scope | Photoshop says my SJSU license isn't active. | CANVAS_SOFTWARE | 0.558 | Access Adobe Creative Cloud for SJSU | yes |
| in-scope | Where is the multi-factor authentication profile page? | LOGIN_MFA | 0.548 | Login for the First Time | yes |
| in-scope | Canvas is acting strange. Should I clear my browser cache? | CANVAS_SOFTWARE | 0.514 | Canvas Student Resources | yes |
| in-scope | The VPN client asks me to pick a group. Which one is for students? | WIFI_VPN | 0.488 | Virtual Private Network (VPN) | yes |
| in-scope | Is SJSU_guest OK for students to use? | WIFI_VPN | 0.467 | Internet and Network Access | yes |
| in-scope | How do I install Adobe Illustrator on my own laptop? | CANVAS_SOFTWARE | 0.444 | Access Adobe Creative Cloud for SJSU | yes |
| off-topic | What time does the dining commons open on weekends? | — | 0.512 | IT Service Desk Help | yes |
| off-topic | How do I apply for on-campus housing? | — | 0.352 | Access Adobe Creative Cloud for SJSU | no |
| off-topic | When does financial aid get disbursed this semester? | — | 0.345 | IT Service Desk Help | no |
| off-topic | What's the deadline to add a class? | — | 0.342 | IT Service Desk Help | no |
| off-topic | How do I join a fraternity or sorority? | — | 0.312 | Virtual Private Network (VPN) | no |
| off-topic | Can you recommend a good laptop for engineering majors? | — | 0.291 | Canvas Student Resources | no |
| off-topic | How do I order an official transcript? | — | 0.291 | Setting up Duo Mobile MFA | no |
| off-topic | Where is the counseling center? | — | 0.288 | IT Service Desk Help | no |
| off-topic | How do I get student tickets for the football game? | — | 0.279 | Login for the First Time | no |
| off-topic | Where can I buy a parking permit? | — | 0.183 | SJSU IT Tips: Bringing Duo to a New Device | no |
| off-topic | How do I appeal a grade? | — | 0.148 | Canvas Student Resources | no |
| off-topic | Can you help me write my history essay? | — | 0.116 | Canvas Student Resources | no |
