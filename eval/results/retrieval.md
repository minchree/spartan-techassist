# Retrieval eval

Run 2026-12-10 on 19 questions from `eval/retrieval_cases.yaml`, each retrieved with the category Intake would assign (that category plus GENERAL pages), k = 3.

| Metric | Result | Target |
|---|---|---|
| hit@1 | 89% | |
| hit@3 | 95% | ≥ 80% (meets) |

## Every question

| # | Question | Category | Hit@1 | Hit@3 | Top passage (score) |
|---|---|---|---|---|---|
| 1 | I'm getting a new iPhone. How do I move Duo over to it? | LOGIN_MFA | no | yes | Login for the First Time (0.61) |
| 2 | How do I install and enroll Duo Mobile for my SJSU account? | LOGIN_MFA | yes | yes | Setting up Duo Mobile MFA (0.84) |
| 3 | It's my first time logging in. How do I set my SJSUOne password? | LOGIN_MFA | yes | yes | Login for the First Time (0.70) |
| 4 | Can Duo send the push automatically so I don't have to pick an option every time? | LOGIN_MFA | yes | yes | Setting up Duo Mobile MFA (0.56) |
| 5 | How do I back up Duo so I don't lose it if my phone breaks? | LOGIN_MFA | yes | yes | Setting up Duo Mobile MFA (0.60) |
| 6 | I'm a new student and need to verify my identity before choosing a password. What are the steps? | LOGIN_MFA | yes | yes | Login for the First Time (0.61) |
| 7 | I need my Duo device changed. Do I have to go to the service desk in person? | LOGIN_MFA | no | no | SJSU IT Tips: Bringing Duo to a New Device (0.64) |
| 8 | How do I connect my Windows laptop to eduroam? | WIFI_VPN | yes | yes | Wi-Fi Set Up Guide for Windows Devices on eduroam (PDF) (0.74) |
| 9 | Which Wi-Fi network should students use on campus? | WIFI_VPN | yes | yes | Internet and Network Access (0.60) |
| 10 | My PlayStation can't join the campus Wi-Fi. How do I register it? | WIFI_VPN | yes | yes | Internet and Network Access (0.51) |
| 11 | Do I need the VPN to reach a department file share from home? | WIFI_VPN | yes | yes | Virtual Private Network (VPN) (0.49) |
| 12 | Where do I download the SJSU VPN client? | WIFI_VPN | yes | yes | Virtual Private Network (VPN) (0.65) |
| 13 | Should I sign in to eduroam with my Tower ID or my email address? | WIFI_VPN | yes | yes | Internet and Network Access (0.56) |
| 14 | Is Adobe Creative Cloud free for students? | CANVAS_SOFTWARE | yes | yes | Adobe Creative Cloud FAQs (0.76) |
| 15 | Adobe keeps telling me to start a free trial. What should I do? | CANVAS_SOFTWARE | yes | yes | Adobe Creative Cloud FAQs (0.73) |
| 16 | How do I request access to Adobe Creative Cloud? | CANVAS_SOFTWARE | yes | yes | Adobe Creative Cloud FAQs (0.78) |
| 17 | Canvas pages aren't loading right. Which browser works best? | CANVAS_SOFTWARE | yes | yes | Canvas Student Resources (0.58) |
| 18 | Where do I log in to Canvas as a student? | CANVAS_SOFTWARE | yes | yes | Canvas Student Resources (0.78) |
| 19 | What hours is the IT Service Desk phone line open? | — | yes | yes | IT Service Desk Help (0.49) |

## Misses

- **I need my Duo device changed. Do I have to go to the service desk in person?** expected sjsu.edu/it/services/support/it-service-desk/index.php; got blogs.sjsu.edu/informationtechnology/2023/03/30/sjsu-it-tips-bringing-duo-to-a-new-device/ (0.64); sjsu.edu/it/services/support/it-service-desk/first-time-login.php (0.61); sjsu.edu/it/services/support/it-service-desk/first-time-login.php (0.49)
  - Why: The "in person or video visit with photo ID" rule is only on the IT Service Desk page, whose chunk is mostly opening-hours tables. The blog post about moving Duo to a new device ranks first instead; it also sends the student to the Service Desk for a Duo reset. In the app this message routes to Escalation anyway (new phone, can't approve Duo), which gives the identity-verification steps.
