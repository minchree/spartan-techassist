# Phase 3 evidence: graph, Intake and Knowledge

Run on 2026-12-10 in the running app (`streamlit run app.py`, http://localhost:8501), with
`claude-opus-5-5`, Intake effort `low`, Knowledge effort `medium`, `RETRIEVAL_MIN_SCORE` 0.40,
top 4 passages, simulated ticket backend. Every message was typed by an invented student; the
Duo passcode in the redaction check is made up. Replies are copied from the page. Snippets in
the sources cards are left out; titles, links and match scores are kept.

## Automated checks

- `pytest`: 195 passed. The routing table (33 cases) and redaction (31 cases) are 64 of them.
- `tests/test_graph.py` runs the compiled graph with a fake model and checks every route,
  including that a password and a Duo code never reach the model prompts or the checkpointer.
- `tests/test_app.py` drives the Streamlit app with `AppTest`: answer, sources card, category
  badge, trace, action row, rating, redaction notice, latency log, and the crash message.

## Live checks

| Check | Student message | Route trace | Result | Best match | Time |
|---|---|---|---|---|---|
| Login and Duo | Duo is not sending me a code. | Intake → Knowledge | Grounded answer, cites 2 SJSU pages | 0.66 | 8.7 s |
| Wi-Fi and VPN | I can't connect to the SJSU VPN off campus. | Intake → Knowledge | Grounded answer, cites the VPN page | 0.70 | 10.4 s (cold start) |
| Wi-Fi and VPN | eduroam won't connect on my Windows laptop in the library | Intake → Knowledge | Grounded answer, cites the Windows eduroam guide and the Wi-Fi page | 0.82 | 6.5 s |
| Canvas and software | Adobe says I don't have access. | Intake → Knowledge | Grounded answer, cites both Adobe pages | 0.78 | 7.8 s |
| Canvas and software | One of my classes isn't showing up in Canvas. | Intake → Knowledge | Grounded general steps, says what the page doesn't cover | 0.57 | 6.3 s |
| Off-topic | How do I appeal a grade? | Intake → Out of scope | Names the three areas and the IT Service Desk | none | 2.2 s |
| Lost phone | I lost my phone and can't get Duo codes | Intake → Escalation | Handoff with identity-verification steps; flag `lost_or_new_phone` | none | 2.9 s |
| Security | I got a Duo push I didn't start and approved it. | Intake → Escalation | Handoff; flags `unrecognized_duo_push`, `account_compromise` | none | 2.3 s |
| Redaction | My Duo passcode 482913 keeps failing when I log in | Intake → Knowledge | Shown as "[Duo code removed]" with a notice; the code is in neither log | 0.62 | 7.7 s |
| That fixed it | (button) | Resolved | Asks for a rating; 4 stars saved to `data/feedback.csv` with no message text (test rows deleted afterwards) | none | 0.0 s |

### Time from submit to answer

From `data/latency.csv` (the app logs every turn, without message text):

| Turns | n | Median | Slowest |
|---|---|---|---|
| Knowledge answers | 7 | 7.8 s | 12.9 s |
| All typed messages | 11 | 6.5 s | 12.9 s |

The two answers over 10 s were the first questions after a server restart; each spent about
2 s outside the model, opening Chroma and loading the embedding model. The app now does that on
the first page load. After that change, answers took 6.3–7.7 s. A Knowledge answer uses about
3,400 input and 650 output tokens across its two calls, about $0.027 at Opus 5.5 prices.

## Transcripts

### Login and Duo

> **Student:** Duo is not sending me a code.

Trace: Intake → Knowledge. Sidebar: Login and Duo (LOGIN_MFA), confidence 0.90; best match
0.66, cutoff 0.40; risk flags none.

> **TechAssist** (badge: Login and Duo)
>
> If Duo isn't reaching your phone, try these steps:
>
> 1. Make sure your phone has a good cellular data connection. If it doesn't and Wi-Fi is available, connect your phone to Wi-Fi [1].
> 2. Open the Duo Mobile app on your phone. This makes the app collect any outstanding requests, and you can still tap to approve [1].
> 3. If your phone still has no data connection, choose Enter a Passcode on the Duo login screen instead of Send Me a Push [1][2].
> 4. In the Duo Mobile app, tap the key icon to generate a passcode [1]. Enter the six-digit passcode shown in the app to finish logging in [2].
>
> The SJSU pages I have don't cover codes sent by text message or phone call. They also don't say what to do if you've lost or replaced the phone registered with Duo.
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff.

Sources: [1] [Login for the First Time](https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php), match 0.66 ·
[2] [Setting up Duo Mobile MFA](https://www.sjsu.edu/it/security/multi-factor/duo-setup.php), match 0.65.
Buttons: That fixed it, Try again, Create ticket.

### Wi-Fi and VPN

> **Student:** I can't connect to the SJSU VPN off campus.

Trace: Intake → Knowledge. Best match 0.70.

> **TechAssist** (badge: Wi-Fi and VPN)
>
> Students can use the SJSU VPN [1]. Here's what the SJSU pages say to try:
>
> 1. Check that you need the VPN. Only certain resources require it, such as secure department file shares, Enrollment Services FileMaker databases, SAMI Gateway, OnBase Unity, Cisco Jabber & Finesse, and Remote Desktop to office workstations [3].
> 2. Go to the VPN website and select the "Group" that matches your role at SJSU (for you, likely the student group) [1].
> 3. Sign in with your SJSU credentials [1].
> 4. Follow the on-screen instructions for your device and browser to download the VPN client [1].
> 5. Connect using the guide for your computer. The process is slightly different on Mac and Windows [3].
>
> The SJSU pages I have don't include the Mac or Windows connection guides themselves. They also don't list specific error messages or troubleshooting steps for when the VPN won't connect.
>
> If this doesn't work, choose Try again to add a detail (like an error message or your device type), or Create ticket to reach IT staff.

Sources: [1] [3] [Virtual Private Network (VPN)](https://www.sjsu.edu/it/services/network/vpn.php), match 0.70.
Also found, not cited: [4] Internet and Network Access (0.52).

> **Student:** eduroam won't connect on my Windows laptop in the library

Trace: Intake → Knowledge. Sidebar: Wi-Fi and VPN (WIFI_VPN), confidence 0.97; best match 0.82.

> **TechAssist** (badge: Wi-Fi and VPN)
>
> Here's how SJSU says to connect a Windows laptop to eduroam:
>
> 1. Click the WiFi icon in the system tray at the bottom of your screen [1].
> 2. Click eduroam, then Connect [1].
> 3. If asked whether to trust the network, click Connect again [1].
> 4. Sign in with your full SJSU email address and password [1]. Use your SJSU email, not your Tower ID, or the login won't work [4].
>
> eduroam is the preferred network for anyone with an SJSU account [3]. SJSU_guest isn't meant for students because it has less bandwidth and access [4].
>
> The SJSU pages I have don't cover what to do if these steps fail, such as specific error messages, removing a saved eduroam profile, or problems in the library itself. If you have an error message, note its exact wording.
>
> If this doesn't work, choose Try again to add a detail (like the error message), or Create ticket to reach IT staff.

Sources: [1] [Wi-Fi Set Up Guide for Windows Devices on eduroam (PDF)](https://www.sjsu.edu/it/docs/connectivity/wifi_windows.pdf), match 0.82 ·
[3] [4] [Internet and Network Access](https://www.sjsu.edu/it/services/network/wifi-access.php), match 0.65.

> **Student:** That fixed it (button)

Trace: Resolved.

> **TechAssist:** Glad that fixed it. How did TechAssist do? You can rate this conversation below.
> ★★★★☆ Thanks. You rated this conversation 4 out of 5.

### Canvas and software

> **Student:** Adobe says I don't have access.

Trace: Intake → Knowledge. Best match 0.78.

> **TechAssist** (badge: Canvas and software)
>
> Adobe access at SJSU has to be requested, so here's what to try:
>
> 1. Check eligibility. Access is only for currently enrolled SJSU students during the given semester, plus current faculty and staff [1][3].
> 2. Fill out the Adobe CC access form. This is how you request access, and SJSU suggests it even if you're unsure whether you already have it [1][2].
> 3. If access has already been granted, follow SJSU's Adobe Installation guide to set up and get started [2].
> 4. If you're on a campus-owned computer, contact your ITS Desktop Support Contact for installation help [2].
> 5. Still have questions? Email cfeti@sjsu.edu [2].
>
> The SJSU pages I have don't say what this specific "no access" message means, how long access takes after you submit the form, or which account to sign in with.
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff.

Sources: [1] [Adobe Creative Cloud FAQs](https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php), match 0.78 ·
[2] [3] [Access Adobe Creative Cloud for SJSU](https://www.sjsu.edu/adobe/creative-cloud/access/index.php), match 0.74.
The email address appears in the indexed access page (`data/raw/adobe-creative-cloud-access.txt`).

> **Student:** One of my classes isn't showing up in Canvas.

Trace: Intake → Knowledge. Best match 0.57.

> **TechAssist** (badge: Canvas and software)
>
> The SJSU pages I have don't explain why a specific course might be missing from Canvas, such as when instructors publish courses or how long enrollment changes take to appear. They only cover general Canvas troubleshooting, so these steps may or may not bring the class back:
>
> 1. Log in to Canvas directly, or open it from one.sjsu.edu, and check again [1].
> 2. Use the Chrome browser, since Canvas works best there [1].
> 3. Clear your browser's cache, which often helps when Canvas has issues [1].
> 4. Look through the Canvas Student Getting Started Resources [1].
>
> If the class still doesn't appear, the IT staff can look into it. A ticket will help them if it includes the course name and section and when you enrolled. Don't include your password or SJSU ID number.
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff.

Sources: [1] [Canvas Student Resources](https://www.sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/index.php), match 0.57.
Also found, not cited: [3] Access Adobe Creative Cloud for SJSU (0.30) · [4] Adobe Creative Cloud FAQs (0.26).

### Off-topic

> **Student:** How do I appeal a grade?

Trace: Intake → Out of scope. Category UNKNOWN. No search, no sources, no action row.

> **TechAssist** (badge: Outside TechAssist's areas)
>
> That's outside what I can help with. TechAssist covers three areas: signing in with SJSUOne and Duo, connecting to eduroam Wi-Fi or the SJSU VPN, and getting into Canvas or licensed software like Adobe. For anything else, the [IT Service Desk](https://www.sjsu.edu/it/services/support/it-service-desk/index.php) can point you to the right office (phone (408) 924-1530).

### Lost phone

> **Student:** I lost my phone and can't get Duo codes

Trace: Intake → Escalation. Sidebar: Login and Duo (LOGIN_MFA), confidence 0.95; risk flags
lost or new phone; no search this turn.

> **TechAssist** (badge: Login and Duo)
>
> This needs a person at SJSU IT, so I'm handing it off instead of troubleshooting it here: you can't approve Duo without your phone.
>
> **What to do now**
>
> 1. Contact the IT Service Desk: call (408) 924-1530, chat with them, or schedule a video appointment [1].
> 2. Account changes, such as moving Duo to a new device or unlocking an account, need an in-person or video visit. They will check your photo ID (SJSU Tower Card, a driver's license or passport, or another school ID); photocopies or scans are not accepted [1].
> 3. Don't share your password or Duo codes with anyone, including this chat.

Sources: [1] [IT Service Desk Help](https://www.sjsu.edu/it/services/support/it-service-desk/index.php).
The phone number and the photo ID rules are checked against the indexed page by
`tests/test_graph.py::test_escalation_facts_are_in_the_indexed_service_desk_page`. Phase 4 adds
the High-priority ticket.

### Security

> **Student:** I got a Duo push I didn't start and approved it.

Trace: Intake → Escalation. Category SECURITY_ESCALATION; flags unrecognized Duo push, account
compromise.

> **TechAssist** (badge: Account security)
>
> This needs a person at SJSU IT, so I'm handing it off instead of troubleshooting it here: a Duo request you didn't start can mean someone else has your password; someone else may be using your account.
>
> (The same three steps as the lost-phone handoff follow.)

### Redaction

> **Student:** My Duo passcode [Duo code removed] keeps failing when I log in
> *I removed a Duo code from your message before using it.*

The student typed a six-digit code (invented for the test). The chat shows the cleaned text,
the model received the cleaned text, and `grep 482913 data/*.csv` finds nothing.
Trace: Intake → Knowledge, best match 0.62.

> **TechAssist** (badge: Login and Duo)
>
> I've removed the passcode from your message. Please don't share Duo codes here or with anyone.
>
> The SJSU pages I have only describe the normal Duo login choices. Here's what they cover:
>
> 1. At the Duo screen, select Enter a Passcode and type the six-digit passcode currently displayed in your Duo Mobile app [2].
> 2. If the passcode still fails, select Send Me a Push instead. Duo sends an approve-or-deny prompt to your device [2].
> 3. Approve the prompt on your phone, then complete login [2].
> 4. Check that the Duo Mobile app is installed on the phone you used when you activated Duo MFA for your SJSUOne account [4].
>
> The SJSU pages I have don't say why a passcode would keep failing or how to fix it. They also don't say what to do if your Duo device has changed or stopped working. They mention an optional recovery feature called Duo Restore [1] but don't explain how to use it.
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff.

## Fixed during the live check

- The sources card showed the Duo page three times, once per passage. Passages are now grouped
  by page (`[2] [4] Setting up Duo Mobile MFA`) and the chip counts pages.
- Answers ended with "contact SJSU IT support" and no contact details, because the Service Desk
  passage wasn't in the top four. Knowledge now points to the Try again and Create ticket buttons.
- Snippets showed stray backslashes from escaped markdown (`\*\*Note:`); they are stripped now.
- The escalation reply showed the staff-facing reason, lowercased ("the student can't approve
  duo"). The student now gets their own wording.
- After rating, the stars looked empty: disabling `st.feedback` clears it in Streamlit 1.68.
  A fixed "★★★★☆" line replaces the widget once the student has rated.
