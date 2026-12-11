# Grounding spot check

From the run of 2026-12-10 22:22. The judge (claude-opus-5-5) marked each Knowledge answer grounded or not. For each of these five, read the answer and the passages it was written from, then tick whether you agree with the judge. Rebuild the summary afterwards: `.venv\Scripts\python -m eval.run_eval --summary-only`.

## 1. login-duo-setup

Question: I just got my SJSU account. How do I set up Duo on my phone?

Answer:

> Here's what the SJSU pages cover for a new account:
>
> 1. **Set up your SJSUOne password first.** This is required, along with Duo setup [2].
> 2. **Install the Duo Mobile app on your smartphone** before you start Duo setup [1].
> 3. **Use a phone you'll keep with you.** You'll need the device you set up Duo on every time you access your SJSU account [1].
> 4. **If you don't have a smartphone,** contact the SJSU IT Service Desk for help [1].
> 5. **Optional:** After setup, you can turn on auto-push so Duo automatically sends a push to your phone when you log in. To do this, go to the Multi-Factor Authentication Profile page and choose **Settings > My Settings & Devices** before you approve the login. Then under **When I log in**, select **Automatically send this device a Duo Push** and click **Save** [3][4].
>
> The SJSU pages I have don't include the actual steps for linking the Duo app to your account. That section of the "Login for the First Time" page wasn't in the text I received [1].
>
> If this doesn't work, choose **Try again** to add a detail, or **Create ticket** to reach IT staff.

Judge: grounded. Every step is supported by the passages: the required procedures, installing the app first, keeping the device, contacting the Service Desk without a smartphone, and the auto-push menu path; the answer also correctly says the linking steps are missing. Unsupported claims: none.

<details><summary>Passages the answer was written from</summary>

[1] Login for the First Time (https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php)

```text
## Set Up Duo Mobile MFA

**IMPORTANT:**Prior to starting the setup of DUO Mobile, please install the DUO app on your smartphone.

**\***The device used to set up DUO MFA will be required each time you access your SJSU account.

**\*\***If you DO NOT have a smart phone, please contact the SJSU IT Service Desk for further assistance.

**Video Instructions:**

**Written Instructions:**
```

[2] Login for the First Time (https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php)

```text
# Login Guide for First-Time Users

To ensure the security of your digital information, SJSU uses Duo Multi-Factor Authentication (MFA). There are two required procedures and two optional procedures for your SJSU account activation and setup of Duo MFA:

- Set Up Your SJSUOne Password for the First Time **(Required)**
- Set Up Duo Mobile MFA **(Required)**
- Set Up Recovery with Duo Restore **(Optional)**
- Enable Auto-Push for MFA **(Optional)**
```

[3] Setting up Duo Mobile MFA (https://www.sjsu.edu/it/security/multi-factor/duo-setup.php)

```text
## Enable/Disable Auto-Push for MFA

You can streamline your multi-factor authentication process when logging in by enabling auto-push to automatically prompt you to authenticate using your method of choice via the Duo Mobile app.

This procedure is optional.

To enable auto-push:

1. Visit the Multi-Factor Authentication Profile page.
2. Enter your SJSU ID and password and click **Login**.
3. Before authenticating with MFA, select **Settings > My Settings & Devices.**
4. Complete multi-factor authentication as normal.
5. Under **Default Device**, select your default device from the drop-down list.
6. Under **When I log in**, select **Automatically send this device a Duo Push**.
7. Click **Save**.
```

[4] Login for the First Time (https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php)

```text
## Enable Auto-Push for MFA

You can streamline your multi-factor authentication process when logging in by enabling auto-push to automatically prompt you to authenticate using your method of choice via the Duo Mobile app.

This procedure is optional.

To enable auto-push:

1. Visit the Multi-Factor Authentication Profile page.
2. Enter your SJSU ID and password and click **Login**.
3. Before authenticating with MFA, select **Settings > My Settings & Devices.**
4. Complete multi-factor authentication as normal.
5. Under **Default Device**, select your default device from the drop-down list.
6. Under **When I log in**, select **Automatically send this device a Duo Push**.
7. Click **Save**.

**NOTE**: To turn off auto-push for MFA, select **Ask me to choose an authentication method**.
```

</details>

Your verdict: [ ] Agree  [ ] Disagree. Note:

## 2. login-duo-auto-push

Question: Duo makes me choose push or call every single time I log in. Can it just send the push automatically?

Answer:

> Yes. SJSU lets you turn on auto-push so Duo sends a push to your chosen device automatically. This setting is optional [1].
>
> 1. Go to the Multi-Factor Authentication Profile page and log in with your SJSU credentials [1].
> 2. **Before** you approve MFA, select **Settings > My Settings & Devices** [1].
> 3. Complete multi-factor authentication as usual [1].
> 4. Under **Default Device**, choose your device from the drop-down list [1].
> 5. Under **When I log in**, select **Automatically send this device a Duo Push** [1].
> 6. Click **Save** [1][2].
>
> To switch back later, select **Ask me to choose an authentication method** in the same place [2][3].
>
> The SJSU pages I have don't include a direct link to the Multi-Factor Authentication Profile page.
>
> If this doesn't work, choose **Try again** to add a detail, or **Create ticket** to reach IT staff.

Judge: grounded. Every step, menu name, setting label, the optional nature of auto-push and the instruction for turning it off are supported by passages 1–3, and the answer correctly states that no direct link is given. Unsupported claims: none.

<details><summary>Passages the answer was written from</summary>

[1] Setting up Duo Mobile MFA (https://www.sjsu.edu/it/security/multi-factor/duo-setup.php)

```text
## Enable/Disable Auto-Push for MFA

You can streamline your multi-factor authentication process when logging in by enabling auto-push to automatically prompt you to authenticate using your method of choice via the Duo Mobile app.

This procedure is optional.

To enable auto-push:

1. Visit the Multi-Factor Authentication Profile page.
2. Enter your SJSU ID and password and click **Login**.
3. Before authenticating with MFA, select **Settings > My Settings & Devices.**
4. Complete multi-factor authentication as normal.
5. Under **Default Device**, select your default device from the drop-down list.
6. Under **When I log in**, select **Automatically send this device a Duo Push**.
7. Click **Save**.
```

[2] Login for the First Time (https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php)

```text
## Enable Auto-Push for MFA

You can streamline your multi-factor authentication process when logging in by enabling auto-push to automatically prompt you to authenticate using your method of choice via the Duo Mobile app.

This procedure is optional.

To enable auto-push:

1. Visit the Multi-Factor Authentication Profile page.
2. Enter your SJSU ID and password and click **Login**.
3. Before authenticating with MFA, select **Settings > My Settings & Devices.**
4. Complete multi-factor authentication as normal.
5. Under **Default Device**, select your default device from the drop-down list.
6. Under **When I log in**, select **Automatically send this device a Duo Push**.
7. Click **Save**.

**NOTE**: To turn off auto-push for MFA, select **Ask me to choose an authentication method**.
```

[3] Setting up Duo Mobile MFA (https://www.sjsu.edu/it/security/multi-factor/duo-setup.php)

```text
your default device from the drop-down list.
6. Under **When I log in**, select **Automatically send this device a Duo Push**.
7. Click **Save**.

**NOTE**: To turn off auto-push for MFA, select **Ask me to choose an authentication method**.
```

[4] Setting up Duo Mobile MFA (https://www.sjsu.edu/it/security/multi-factor/duo-setup.php)

```text
**Enter a Passcode** to use the six-digit passcode displayed in the Duo app.
15. Complete login.
16. When prompted by OKTA, complete the following:

- Choose a security question from the drop-down menu, or create your own question, then provide an answer (Required).
    - Add a secondary email (Optional).
**NOTE**: If assigning a secondary email, the secondary email should match the email you used
                           when you applied to SJSU. If you need to update your secondary email, you must first
                           complete all OKTA steps. For instructions on changing your secondary email, see Set My Preferred Email Address.
17. Tap **Create Account**.
```

</details>

Your verdict: [ ] Agree  [ ] Disagree. Note:

## 3. wifi-vpn-file-share

Question: I can't open my department's file share from home. Do I need the SJSU VPN, and where do I get it?

Answer:

> **Do you need it?** Probably. Secure (Level 1) department network file shares are among the few resources that require the VPN [2]. The VPN gives off-campus users access to restricted resources like file shares, as if they were on campus [3]. Students are eligible to use it [1].
>
> **How to get and use it:**
>
> 1. Go to the VPN website [1].
> 2. Select the "Group" that matches your role at SJSU (for example, student) [1].
> 3. Sign in with your SJSU credentials [1].
> 4. Follow the on-screen instructions for your device and browser to download the client [1].
> 5. Connect to SJSU-VPN using the guide for your computer. The steps differ slightly on Mac and Windows [2].
> 6. Once connected, try opening the file share again [3].
>
> The SJSU pages I have don't give the VPN website address. They also don't say whether your department's share is Level 1 or how to open the share once you're connected. The VPN service page is https://www.sjsu.edu/it/services/network/vpn.php [1].
>
> If this doesn't work, choose **Try again** to add a detail, or **Create ticket** to reach IT staff.

Judge: grounded. Every step, the eligibility and Level 1 file-share requirement, and the service page URL match passages 1–3, and the answer correctly notes what the pages leave out. Unsupported claims: none.

<details><summary>Passages the answer was written from</summary>

[1] Virtual Private Network (VPN) (https://www.sjsu.edu/it/services/network/vpn.php)

```text
## Who has access

- Faculty
- Staff
- Students

## How to use VPN

### Download the VPN Client

- Go to the VPN website
- Select the "Group" item that matches your role at SJSU
- Sign in with your SJSU ID and password
- Follow the on-screen instructions for your device and browser
```

[2] Virtual Private Network (VPN) (https://www.sjsu.edu/it/services/network/vpn.php)

```text
### Connect to SJSU-VPN

The connection process is slightly different on Mac OS and MS Windows. View the guide below that is relevant to your workstation.

## Additional Resources

### Do I need a VPN?

Only the following websites and apps require a VPN in order to use them:

- Secure (Level 1) department network file shares
- Enrollment Services FileMaker databases (e.g. NextSteps)
- SAMI Gateway
- OnBase Unity client
- Cisco Jabber & Finesse
- Remote Desktop Connection to office workstations, for access to restricted systems/software
```

[3] Virtual Private Network (VPN) (https://www.sjsu.edu/it/services/network/vpn.php)

```text
# Virtual Private Network (VPN)

VPN allows users outside of the SJSU network access to restricted resources (like file shares, servers, and desktops) on the SJSU network, as if they are physically located on the SJSU campus network behind secured firewalls.

If you connect to the VPN service from off campus, you will have identical access to your systems just as you do with wired or wireless connections to the SJSU network.
```

[4] Internet and Network Access (https://www.sjsu.edu/it/services/network/wifi-access.php)

```text
# WiFi Network Access

Wireless access to the University network and the Internet.

## What You Need to Know

SJSU offers three main wireless networks for different users or systems:

- eduroam
  - A secure network for students, faculty and staff that provides encrypted connectivity for wireless users who have an account with an sjsu.edu email address. This is the preferred network for those with an SJSU account. - Students, faculty, and staff can connect to hundreds of secure networks across the world using their SJSU login. Eduroam is an international roaming service that has thousands of participating universities, libraries, and other learning institutions.
```

</details>

Your verdict: [ ] Agree  [ ] Disagree. Note:

## 4. canvas-adobe-trial

Question: Adobe says I don't have access and keeps asking me to start a free trial.

Answer:

> You don't need to pay or start a trial. SJSU offers Adobe Creative Cloud free to students for SJSU-related activities [1].
>
> 1. Skip the trial and purchase options. Seeing "Start Trial" means Adobe CC is running on your personal account, not SJSU's free enterprise account [2].
> 2. Log out of your account inside Adobe CC [2].
> 3. Log back in with the enterprise account by following the steps after step 4 in the Adobe Install Guide [2]. The SJSU pages I have don't include those steps or a link to the guide.
> 4. If you still don't have access, fill out the Adobe CC access form to request it [3]. The pages I have don't include the form's link.
> 5. Only currently enrolled SJSU students during the given semester are eligible [3][4].
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff.

Judge: grounded. Every step and claim (free for SJSU-related use, Start Trial meaning a personal account, logging out and back in with the enterprise account per the install guide, the access form and eligibility) is supported by passages 1–4, and the answer correctly notes the missing guide steps and form link. Unsupported claims: none.

<details><summary>Passages the answer was written from</summary>

[1] Adobe Creative Cloud FAQs (https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php)

```text
## Do I have to pay for Adobe CC?

SJSU offers the Adobe Creative Cloud, a collection of professional Adobe apps free of cost for SJSU students, faculty and staff. It is meant to be used for the SJSU-related activities and not for personal/commercial use.
```

[2] Adobe Creative Cloud FAQs (https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php)

```text
## What to do if you see 'Start Trial' or purchase option inside the Adobe CC?

If you see trial, then your Adobe CC is running on your personal SJSU account and not on the free enterprise account. If so, logout of the your account and login with the enterprise account by following the steps after step 4 mentioned in the Adobe Install Guide.
```

[3] Adobe Creative Cloud FAQs (https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php)

```text
## How can I get access to the Adobe Creative Cloud software?

To request access, please fill out the Adobe CC access form. \*\*Note: Only current faculty, staff and currently enrolled SJSU students during the given
                     semester are eligible to receive access.
```

[4] Access Adobe Creative Cloud for SJSU (https://www.sjsu.edu/adobe/creative-cloud/access/index.php)

```text
# Access Adobe Creative Cloud

The Adobe Creative Cloud includes a variety of creative applications for both desktop and mobile usage. Whether looking to edit files with Adobe Acrobat Pro DC or design graphics using Illustrator, the software allows your productivity and creativity to shine. San José State students, faculty, staff, and administrators are eligible to receive Adobe software for both their campus computers and their home computers. The software may only be used for SJSU-related activities and may not be used for commercial purposes.

Licenses are only available to currently enrolled students, and employed faculty, staff and administrators at San José State University.

Check to see if you already have access and to request a personal Adobe account:
```

</details>

Your verdict: [ ] Agree  [ ] Disagree. Note:

## 5. canvas-unauthorized-ticket

Question: Canvas says Unauthorized when I open my BUS4 118S course page.

Answer:

> The SJSU pages I have don't explain what the "Unauthorized" message means or why it would appear on a specific course page like BUS4 118S. They also don't cover course access or enrollment. Here are the general Canvas steps they do give:
>
> 1. Log in to Canvas again. You can also reach Canvas from one.sjsu.edu [1].
> 2. Use the Chrome browser, since Canvas works best on Chrome [1].
> 3. Clear your browser's cache, which is often useful when Canvas is giving you problems [1].
> 4. Reopen the BUS4 118S course page and check whether the message is gone.
> 5. Review the Canvas Student Getting Started Resources for more general help [1].
>
> If this doesn't work, choose Try again to add a detail, or Create ticket to reach IT staff (both buttons are below this answer).

Judge: grounded. Passage [1] supports logging in again, reaching Canvas via one.sjsu.edu, using Chrome, clearing the cache and reviewing the Getting Started Resources; reopening the page to check is only a generic verification step, and the coverage disclaimers are allowed. Unsupported claims: none.

<details><summary>Passages the answer was written from</summary>

[1] Canvas Student Resources (https://www.sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/index.php)

```text
## Getting Started with Canvas for Students

1. Log in to Canvas. You can also access Canvas from one.sjsu.edu. Canvas works best on the Chrome browser. It is often useful to clear your browser's cache if you are experiencing any issues.
2. Review the Canvas Student Getting Started Resources. Some of the useful links to explore are:
```

[2] Canvas Student Resources (https://www.sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/index.php)

```text
# Canvas Student Resources

San Jose State University uses a learning management system (LMS) called Canvas by Instructure. Canvas has a clean, intuitive user interface, featuring drag and drop usability; and a comprehensive grading tool. Canvas also allows faculty and students to configure their notification options to integrate with services such as Facebook, X, text messaging and more.
```

[3] Access Adobe Creative Cloud for SJSU (https://www.sjsu.edu/adobe/creative-cloud/access/index.php)

```text
## Adobe CC Access Form

Unsure if you already have access? If you a current SJSU student, faculty, staff, or administrator, please complete the Adobe CC access form.

For campus computers, please contact your ITS Desktop Support Contact for installation assistance on a campus-owned computer.

If you already have access granted and are looking for help in setting up and getting started with Adobe CC, please follow the steps mentioned in this Adobe Installation guide.

Have questions? Email us at cfeti@sjsu.edu.
```

[4] Adobe Creative Cloud FAQs (https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php)

```text
## How can I get access to the Adobe Creative Cloud software?

To request access, please fill out the Adobe CC access form. \*\*Note: Only current faculty, staff and currently enrolled SJSU students during the given
                     semester are eligible to receive access.
```

</details>

Your verdict: [ ] Agree  [ ] Disagree. Note:
