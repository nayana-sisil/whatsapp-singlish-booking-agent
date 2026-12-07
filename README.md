---
title: Katha AI WhatsApp Receptionist
emoji: 💬
colorFrom: green
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

<!-- The block above is configuration for Hugging Face Spaces. Leave it at the very top of this file. -->

# Katha AI - WhatsApp AI Receptionist for Sri Lankan Businesses

This guide explains the whole project in plain language: what it does, how to run it, how every part works, how to change it, and how to put it online for free. No previous experience with AI or web development is assumed.

## Contents

1. [What this project is](#1-what-this-project-is)
2. [What you can do with it](#2-what-you-can-do-with-it)
3. [Run it on your computer](#3-run-it-on-your-computer)
4. [A tour of the website](#4-a-tour-of-the-website)
5. [How it works behind the scenes](#5-how-it-works-behind-the-scenes)
6. [The five tools the AI can use](#6-the-five-tools-the-ai-can-use)
7. [Every file and folder explained](#7-every-file-and-folder-explained)
8. [The settings file (.env)](#8-the-settings-file-env)
9. [Where data is stored](#9-where-data-is-stored)
10. [Common changes, step by step](#10-common-changes-step-by-step)
11. [Put it online for free](#11-put-it-online-for-free)
12. [Connect a real Google Calendar](#12-connect-a-real-google-calendar)
13. [Connect real WhatsApp](#13-connect-real-whatsapp)
14. [Safety features](#14-safety-features)
15. [Limits to know about](#15-limits-to-know-about)
16. [Troubleshooting](#16-troubleshooting)
17. [Glossary](#17-glossary)

---

## 1. What this project is

Think of a receptionist at a dental clinic. Customers message on WhatsApp asking "how much is cleaning?", "what time do you open?", or "can I come tomorrow morning?". The receptionist answers, checks the appointment book, and writes the booking in.

This project is a computer program that does that receptionist's job, 24 hours a day:

- It **reads messages** in English, Sinhala, or **Singlish** (Sinhala typed with English letters, like *"heta udeta appointment ekak ganna puluwanda?"*).
- It **replies in the same style** the customer used.
- It **answers questions** (prices, opening hours, parking, doctors) using information you give it.
- It **checks free time slots** and **books, moves, or cancels appointments** in a calendar.

The "brain" is an **AI model** (Google's Gemini, or Anthropic's Claude). The rest of the project is the code that connects that brain to WhatsApp, a calendar, a website, and your business information.

The sample business is a made-up clinic, **Smile Colombo Dental & Aesthetic Clinic**. You can change it to any clinic, salon, or service centre from the admin page.

## 2. What you can do with it

The project has three parts. Each works on its own:

| Part | Address | Who uses it | Needs |
|---|---|---|---|
| **Website with live demo** | `/` | Potential customers (business owners) | Only an AI key |
| **Admin dashboard** | `/admin` | You | `ADMIN_PASSWORD` |
| **Real WhatsApp connection** | `/webhook` | Real customers of a real business | Meta WhatsApp Business account |

Today, with your Google AI key, the first two work fully. The demo uses a built-in **demo calendar** (a small database file), so no Google Calendar or WhatsApp account is needed to show the product to people.

## 3. Run it on your computer

All commands below are for **Windows PowerShell** (the terminal in VS Code). Run them inside the project folder `whatsapp-singlish-booking-agent`.

### First time only

These steps are already done on your computer. They are here in case you set the project up on another machine.

```powershell
# 1. Create a private Python environment for this project (a ".venv" folder)
python -m venv .venv

# 2. Install the libraries the project needs (listed in requirements.txt)
.venv\Scripts\python -m pip install -r requirements.txt

# 3. Create your settings file from the example, then open .env and fill in GOOGLE_API_KEY and ADMIN_PASSWORD
copy .env.example .env
```

### Every time you want to start it

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

When you see `Application startup complete`, open:

- **http://localhost:8000** - the website and demo chat
- **http://localhost:8000/admin** - the dashboard (use the password from `.env`)

`--reload` makes the server restart by itself whenever a code file changes. Changes to `.env` are picked up only on restart: press **Ctrl + C** in the terminal to stop the server, then run the command again.

The first line printed after start-up tells you which mode is active, for example:

```
Calendar: Demo calendar | WhatsApp webhook: disabled | LLM: google
```

### To stop it

Press **Ctrl + C** in the terminal where it runs.

## 4. A tour of the website

### The landing page (`/`)

This is the sales page for business owners. From top to bottom:

1. **Headline and pitch** - "Never Miss a Patient or Customer on WhatsApp Again".
2. **Phone-shaped WhatsApp simulator** - a chat window that talks to the **real AI**, the same one that would answer on WhatsApp. Visitors can type anything or tap a **"Tap to try"** suggestion such as *"dental cleaning ganan kohomada?"*.
3. **Small badges under AI replies** - they show what the AI did behind the scenes, for example *"📅 Checked Demo calendar"* or *"✅ Booked slot"*. They prove to the visitor that the AI really checks the calendar instead of making up times.
4. **"↺ New chat"** (top of the phone) - starts a fresh conversation. The AI forgets the earlier chat.
5. **How it works** - four cards explaining the product.
6. **Pricing in LKR** - three sample price plans. These prices are placeholders; change them to your real prices (see [section 10](#10-common-changes-step-by-step)).
7. **"Connect your business" buttons** - open a form where a business owner leaves their business name, phone number, and industry. These are your **leads** (potential customers). They appear in the admin dashboard.

The chat in the browser is saved in that browser, so a visitor who refreshes the page still sees the conversation.

### The admin dashboard (`/admin`)

Sign in with `ADMIN_PASSWORD`. The browser remembers it until you close the tab or click **Sign out**. There are three tabs:

**📅 Bookings** - every upcoming appointment: date and time, customer name, service, phone, and confirmation ID. "Source" tells you whether the bookings come from the **Demo calendar** or **Google Calendar**. Bookings made in the website demo show a phone like `web-demo-c0ddc8dd`, because website visitors have no phone number.

**🧲 Leads** - business owners who filled in "Connect your business". Clicking a phone number opens a WhatsApp chat with them.

**📖 Business info** - everything the AI knows, in five sub-tabs:

| Sub-tab | What you edit | Effect |
|---|---|---|
| Business | Name, phone, address, map link, ... | The name appears in the simulator header and in the AI's instructions |
| Hours & booking | Open/close time for each weekday, slot length, minimum notice, closed dates, opening-hours text | Controls which time slots the AI may offer |
| Services & prices | Service name, LKR price, length in minutes, notes | What the AI quotes and how long each booking is |
| FAQs | Question and answer pairs | Extra answers the AI can give |
| Advanced JSON | The whole information file as text | For sections without a form (staff, parking, payments, policies) |

Click **Save changes**. The AI uses the new information from the **very next message**. If something is wrong (for example, closing time before opening time), a red message explains what to fix and nothing is saved.

## 5. How it works behind the scenes

### The big picture

```
 Website visitor                      Real WhatsApp customer
       │                                        │
       │ types in the simulator                 │ sends a WhatsApp message
       ▼                                        ▼
 POST /api/chat                         Meta (WhatsApp's company)
       │                                        │ forwards it to POST /webhook
       └──────────────┬─────────────────────────┘
                      ▼
            ┌───────────────────┐
            │   The AI agent    │◄──── business_knowledge.json (prices, hours, FAQs)
            │ (Gemini + tools)  │◄───► Calendar (demo database or Google Calendar)
            │                   │◄───► Memory (remembers each conversation)
            └─────────┬─────────┘
                      ▼
          reply goes back to the website or to WhatsApp
```

Both the website and WhatsApp use the **same AI agent**. What visitors see in the demo is exactly how it behaves on WhatsApp.

### The journey of one message

Here is a real conversation from testing this project, step by step.

**The customer writes:** *"heta udeta appointment ekak daganna puluwanda? scaling ekata"* (Can I get an appointment tomorrow morning? For scaling.)

1. **The message arrives** at the server (from the simulator through `/api/chat`, or from WhatsApp through `/webhook`).
2. **The server loads the conversation memory** for this customer, so the AI knows what was said before.
3. **The server sends the AI three things:**
   - the **instructions** (the "system prompt" in `app/prompts.py`): who it is, how to speak Singlish, booking rules, formatting rules;
   - the **conversation so far**;
   - the **list of tools** it may use (explained in the next section).
4. **The AI thinks:** "heta means tomorrow, but I don't know today's date. I must ask." It replies with a **tool request**, not a message: *"run `get_current_datetime`"*.
5. **The server runs that tool** and gives the AI the answer: *"Today is Sunday 6 December 2026. Tomorrow (heta) is Monday 2026-12-07."*
6. **The AI asks for a second tool:** *"run `check_calendar_availability` for 2026-12-07"*.
7. **The server checks the calendar** and returns the free slots: 9.00, 9.30, 10.00, 10.30, ...
8. **The AI now writes the reply** in Singlish:

   > Ow puluwan 😊 Heta (*Monday 7 Dec*) udeta free slots tikak meka:
   > - *9.00 AM*
   > - *9.30 AM*
   > - *10.00 AM*
   >
   > Mewa atharin welawak kamathida? Oyage namath poddak kiyanna puluwanda?

9. **The server saves the conversation** to memory and sends the reply back. On the website it also sends the badges *"Checked today's date"* and *"Checked Demo calendar"*.

**The customer writes:** *"mage nama Nimal. 10.00 AM hari"*. The AI now has the name, the service, and the time, so it calls `book_appointment`. The server **checks the slot again** (in case someone else took it a second ago), saves the booking, and the AI replies with the confirmation ID.

This loop of *AI asks for a tool → server runs it → AI reads the result* can repeat several times for one message. That loop is what makes it an **"agent"**: it decides by itself which steps to take.

### Why the AI never makes up times

The instructions in `app/prompts.py` forbid it, and the AI has no way to know the calendar except through the tools. If the calendar cannot be reached, the tool returns *"CALENDAR_ERROR"* and the instructions tell the AI to apologise and confirm nothing.

## 6. The five tools the AI can use

A **tool** is a small piece of code the AI is allowed to ask the server to run. All five live in `app/tools.py`.

| Tool | What it does | Example of when the AI uses it |
|---|---|---|
| `get_current_datetime` | Returns today's date, day, and time in Sri Lanka, plus what "heta" (tomorrow) and "anidda" (day after) mean | Customer says "heta", "Friday", "ada hawasa" |
| `search_business_faq` | Searches `business_knowledge.json` for matching information | "ganan kohomada?", "parking thiyenawada?" |
| `check_calendar_availability` | Lists the free slots on a date, for a service of a given length | Before offering any time |
| `book_appointment` | Re-checks the slot, then saves the booking and returns a confirmation ID | After the customer gave name, service, and time |
| `cancel_or_reschedule_appointment` | Finds this customer's upcoming booking and cancels it or moves it | "mage appointment eka cancel karanna" |

### How free slots are calculated

For a requested day, `check_calendar_availability` follows these rules from the business info:

1. If the day is in **closed dates** (for example a Poya day) or the weekday is marked **Closed**, there are no slots.
2. Otherwise it lists start times from opening to closing time, every **slot length** minutes (30 by default: 9.00, 9.30, 10.00, ...).
3. It removes any start time that would **overlap an existing booking**. A 60-minute service needs a full free hour.
4. It removes times that are **too soon** (less than the **minimum notice**, 60 minutes by default).

If a slot was taken in the meantime, the AI receives the **three closest free slots** (searching up to 7 days ahead) and offers those instead.

### Confirmation IDs

Every booking gets an 8-character ID like `9D23555C`. Customers can quote it when they want to cancel or move a specific booking.

## 7. Every file and folder explained

```
whatsapp-singlish-booking-agent/
├── app/                        ← the Python server code
│   ├── main.py                 ← web addresses (routes), webhook, admin API
│   ├── agent.py                ← the AI agent and its tool loop
│   ├── tools.py                ← the five tools
│   ├── prompts.py              ← the AI's instructions (personality and rules)
│   ├── calendar_service.py     ← reads and writes bookings (demo or Google)
│   ├── whatsapp_client.py      ← sends messages back to WhatsApp
│   ├── config.py               ← reads settings from .env
│   └── __init__.py             ← empty; marks "app" as a Python package
├── templates/                  ← web pages (HTML)
│   ├── index.html              ← landing page + simulator + lead form
│   └── admin.html              ← admin dashboard
├── static/
│   └── app.js                  ← the interactive behaviour of both pages
├── business_knowledge.json     ← all business information the AI knows
├── requirements.txt            ← list of Python libraries to install
├── .env                        ← YOUR settings and secret keys (never share)
├── .env.example                ← template for .env, safe to share
├── Dockerfile                  ← recipe to package the app for cloud hosting
├── render.yaml                 ← one-click setup for Render.com
├── .gitignore / .dockerignore  ← files to keep out of GitHub / the package
├── app.sqlite                  ← created on start: leads + demo bookings
├── checkpoints.sqlite          ← created on start: conversation memory
└── .venv/                      ← installed libraries (created by you, not shared)
```

### What each code file does, in detail

**`app/main.py`** - the front door. It defines every web address:

| Address | Method | What it does | Password? |
|---|---|---|---|
| `/` | GET | Shows the landing page | No |
| `/admin` | GET | Shows the admin page | Sign-in on the page |
| `/health` | GET | Answers `{"status":"ok"}`; used by uptime monitors | No |
| `/api/chat` | POST | Sends a simulator message to the AI, returns reply + badges | No (rate-limited) |
| `/api/leads` | POST | Saves a "Connect your business" form | No (rate-limited) |
| `/api/leads` | GET | Lists leads | Yes |
| `/api/knowledge` | GET / POST | Reads / saves the business information | Yes |
| `/api/bookings` | GET | Lists upcoming bookings | Yes |
| `/webhook` | GET | Meta checks that the webhook is yours | Verify token |
| `/webhook` | POST | Receives real WhatsApp messages | Meta signature |

It also checks that saved business information is valid (all seven weekdays present, opening before closing, at least one service, and so on).

**`app/agent.py`** - builds the agent with **LangGraph**, a library for AI workflows. The workflow has two steps that repeat: "ask the AI" and "run the tools it asked for", until the AI writes a normal reply. It also picks the AI provider: Gemini when `LLM_PROVIDER=google`, Claude when `LLM_PROVIDER=anthropic`.

**`app/tools.py`** - the five tools from [section 6](#6-the-five-tools-the-ai-can-use). Each tool returns plain text with a keyword at the start (`BOOKED`, `SLOT_TAKEN`, `CANCELLED`, `CALENDAR_ERROR`, ...). The instructions tell the AI how to react to each keyword, and the website turns them into badges.

**`app/prompts.py`** - the AI's job description, written in plain English. It covers language mirroring (English, Singlish, Sinhala), a small Singlish dictionary (heta, anidda, ganan, puluwanda, ...), the booking rules, WhatsApp formatting, and example conversations. **Edit this file to change the AI's tone or rules.**

**`app/calendar_service.py`** - the appointment book. It has two modes and picks one automatically:
- **Demo calendar**: bookings are stored in the `demo_appointments` table inside `app.sqlite`. Used when Google Calendar settings are empty.
- **Google Calendar**: bookings are real calendar events. Used when `GOOGLE_CREDENTIALS_JSON` and `GOOGLE_CALENDAR_ID` are set.

The rest of the code works the same way in both modes.

**`app/whatsapp_client.py`** - sends a reply to a WhatsApp number and marks incoming messages as "read" (blue ticks), through Meta's Graph API.

**`app/config.py`** - reads `.env` and loads `business_knowledge.json` when the server starts. It also saves the business information when you click Save in the admin page.

**`templates/index.html` and `templates/admin.html`** - the page layouts. They use:
- **Tailwind CSS** for styling (the long `class="..."` lists such as `rounded-full bg-emerald-600`), loaded from the internet, so there is nothing to build;
- **Alpine.js** for interactivity (the `x-data`, `x-show`, `@click` attributes), also loaded from the internet;
- **Jinja2** placeholders like `{{ brand }}`, which the server fills in before sending the page.

**`static/app.js`** - the logic behind the pages: sending chat messages, showing the typing dots, formatting `*bold*` text like WhatsApp does, the lead form, and everything in the admin dashboard.

**`business_knowledge.json`** - the clinic's information in JSON format (a structured text format). Sections: `business`, `booking` (rules for slots), `opening_hours`, `services`, `staff`, `location_and_parking`, `payments`, `faqs`, `policies`. You can add new sections; the AI searches all of them.

## 8. The settings file (.env)

`.env` holds your settings and secret keys. It is **never uploaded to GitHub** (`.gitignore` blocks it). After changing it, restart the server.

| Setting | Meaning | Your current value |
|---|---|---|
| `LLM_PROVIDER` | Which AI to use: `google` (Gemini) or `anthropic` (Claude) | `google` |
| `GOOGLE_API_KEY` | Your Gemini key from [Google AI Studio](https://aistudio.google.com/apikey) | set |
| `GEMINI_MODEL` | Which Gemini model | `gemini-3.5-flash-lite` |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` / `ANTHROPIC_EFFORT` | Only used when `LLM_PROVIDER=anthropic` | empty |
| `ADMIN_PASSWORD` | Password for `/admin`. Empty = admin disabled | set. **Use a long password before going online** |
| `BRAND_NAME` | Product name shown on the website | `Katha AI` |
| `GOOGLE_CREDENTIALS_JSON` | Google Calendar service account key. Empty = demo calendar | empty |
| `GOOGLE_CALENDAR_ID` | Which Google Calendar to use | empty |
| `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` | Real WhatsApp connection. All four are needed | empty |
| `GRAPH_API_VERSION` | Version of Meta's API | `v23.0` |
| `TIMEZONE` | Time zone for all bookings | `Asia/Colombo` |
| `CHECKPOINT_DB_PATH`, `APP_DB_PATH`, `KNOWLEDGE_BASE_PATH` | File names for storage | defaults |

## 9. Where data is stored

| What | Where | Removed when |
|---|---|---|
| Business information (prices, hours, FAQs) | `business_knowledge.json` | Never, unless you edit it. On free hosting, admin edits reset on restart (see [section 15](#15-limits-to-know-about)) |
| Leads | `app.sqlite`, table `leads` | You delete the file |
| Demo bookings | `app.sqlite`, table `demo_appointments` | You delete the file |
| Real bookings | Your Google Calendar | You delete them in Google Calendar |
| Conversation memory | `checkpoints.sqlite` | You delete the file |
| Simulator chat shown in a visitor's browser | That browser's storage | Visitor clicks **New chat** |

To **reset everything** (all leads, demo bookings, and conversations): stop the server, delete `app.sqlite` and `checkpoints.sqlite`, and start again. Both files are recreated empty.

The `.sqlite` files are **SQLite databases**: a whole database in one file, with no database server needed. To look inside one, use a free tool like [DB Browser for SQLite](https://sqlitebrowser.org/).

## 10. Common changes, step by step

### Change prices, services, or opening hours

Use `/admin` → **📖 Business info** → edit → **Save changes**. No restart needed.

### Turn the demo into a salon (or any other business)

1. In `/admin` → Business info:
   - **Business**: change the name, phone, address, and type.
   - **Services & prices**: remove the dental services and add yours (for example *Haircut - LKR 2,000 - 30 min*).
   - **Hours & booking**: set your hours.
   - **FAQs**: replace with your own.
   - **Advanced JSON**: update or remove `staff`, `payments`, `policies`, `location_and_parking`.
2. In `app/prompts.py`, the example conversations mention dental services. Replace them with salon examples so the AI's style matches.
3. In `static/app.js`, the `quickPrompts` list holds the "Tap to try" suggestions. Change them to salon questions.
4. In `templates/index.html`, the simulator avatar is 🦷. Search for it and replace it (for example with 💇).

### Change the landing page text or pricing plans

Open `templates/index.html`. Pricing is in the section that starts with `<!-- Pricing -->`. Change the text between the tags and save; refresh the browser to see it.

### Change the brand name

Set `BRAND_NAME=YourName` in `.env` and restart. Also update the `title:` line at the very top of this README if you deploy to Hugging Face.

### Change how the AI speaks or behaves

Edit `app/prompts.py`. It is plain English. Examples:
- To always show a summary and wait for "yes" before booking, strengthen rule 4 under "Booking rules".
- To make replies shorter, change "Keep replies short: 1-6 lines".
- To teach new Singlish words, add them under "Common Singlish words".

Save the file; with `--reload` the server restarts by itself.

### Switch to Claude instead of Gemini

In `.env`: set `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY=...` (from [console.anthropic.com](https://console.anthropic.com)), then restart. Claude is paid; Gemini has a free tier.

### Add Poya days and holidays

`/admin` → **Hours & booking** → **Closed dates** → pick a date → **+ Add date** → **Save changes**. Add the full year's Poya days once a year.

## 11. Put it online for free

> **Important: free hosting forgets data.** Render's and Hugging Face's free plans have no permanent storage. When the app restarts, redeploys, or (on Render) goes to sleep, it loses leads, demo bookings, conversation memory, and edits made in `/admin`. So:
> - check `/admin` → Leads regularly and copy new leads somewhere safe;
> - to keep business-information changes permanently, copy the text from **Advanced JSON** into `business_knowledge.json` on your computer and push it to GitHub (step 1 below).

### Step 1: Put the code on GitHub

GitHub stores your code online; both free hosts deploy from it.

1. Create a free account at [github.com](https://github.com).
2. Click **New repository**, name it `whatsapp-singlish-booking-agent`, leave "Add a README" **unticked**, and create it.
3. In the project folder, run:

   ```powershell
   git init
   git add .
   git commit -m "WhatsApp Singlish booking agent"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/whatsapp-singlish-booking-agent.git
   git push -u origin main
   ```

Your `.env`, `.venv`, and `.sqlite` files are **not** uploaded; `.gitignore` excludes them. Your keys stay on your computer.

To upload later changes:

```powershell
git add .
git commit -m "Describe what you changed"
git push
```

### Step 2, option A: Render.com

1. Sign in at [render.com](https://render.com) with your GitHub account.
2. Click **New** → **Blueprint** → choose your repository. Render reads `render.yaml`, which already sets the free plan, Docker, the Singapore region (closest to Sri Lanka), and the health check.
3. Render asks for the secret values. Fill in:
   - `GOOGLE_API_KEY` - your Gemini key
   - `ADMIN_PASSWORD` - a **long, new password**
   - leave the Google Calendar and WhatsApp values empty
4. Click **Apply**. The first build takes about 5 minutes. Your public address looks like `https://whatsapp-singlish-booking-agent-xxxx.onrender.com`.

**Keep it awake:** free Render apps sleep after 15 minutes without visitors, and the next visitor waits about a minute. To prevent this, create a free monitor at [uptimerobot.com](https://uptimerobot.com): type **HTTP(s)**, address `https://YOUR-APP.onrender.com/health`, interval **5 minutes**. The `/health` address does not use the AI, so it costs nothing.

To change a setting later: open the service on Render → **Environment** → edit → save. It redeploys automatically.

### Step 2, option B: Hugging Face Spaces

1. Create a free account at [huggingface.co](https://huggingface.co) → **New Space**.
2. Choose a name, **SDK: Docker**, template **Blank**, hardware **CPU basic (free)**, visibility **Public**.
3. In the Space, open **Settings** → **Variables and secrets**:
   - **New secret**: `GOOGLE_API_KEY` and `ADMIN_PASSWORD`
   - **New variable**: `LLM_PROVIDER` with value `google`
4. Create a token: your profile → **Settings** → **Access Tokens** → **New token** with **Write** access.
5. Push the code:

   ```powershell
   git remote add space https://huggingface.co/spaces/YOUR-USERNAME/YOUR-SPACE-NAME
   git push space main
   ```

   Username: your Hugging Face name. Password: the token.
6. The Space builds and starts. Your address is `https://YOUR-USERNAME-YOUR-SPACE-NAME.hf.space`.

Free Spaces sleep after 48 hours without visitors and wake up on the next visit.

### What the Dockerfile does

Both hosts run the app inside a **Docker container**: a sealed box with Python and everything the app needs. The `Dockerfile` is the recipe: start from a small Python 3.11 image, install `requirements.txt`, copy the code, and start the server on the port the host gives (`PORT`, or 7860 on Hugging Face).

## 12. Connect a real Google Calendar

Do this when a real business wants bookings in their own Google Calendar.

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. **APIs & Services** → **Library** → search **Google Calendar API** → **Enable**.
3. **IAM & Admin** → **Service Accounts** → **Create service account**. Give it any name; no roles are needed. A service account is a "robot" Google user that the app logs in as.
4. Open the new account → **Keys** → **Add key** → **Create new key** → **JSON**. A `.json` file downloads. Keep it secret.
5. Copy the service account's email address (it ends in `iam.gserviceaccount.com`).
6. In [Google Calendar](https://calendar.google.com/), open the calendar's **Settings and sharing**:
   - **Share with specific people** → add the service account email → permission **Make changes to events**;
   - set **Time zone** to *(GMT+05:30) Colombo*;
   - under **Integrate calendar**, copy the **Calendar ID**.
7. Set the two settings:
   - `GOOGLE_CALENDAR_ID` = the Calendar ID;
   - `GOOGLE_CREDENTIALS_JSON` = on your computer, the path to the file (put it in the project folder as `service_account.json` and write `GOOGLE_CREDENTIALS_JSON=service_account.json`); on Render or Hugging Face, paste the **entire content** of the JSON file as a secret.
8. Restart. The start-up line now says `Calendar: Google Calendar`.

Staff can block time (lunch, leave) by adding events directly in Google Calendar; the AI never books over them. Events marked as **Free** do not block time.

## 13. Connect real WhatsApp

Do this when a business wants real customers answered on their WhatsApp number. The app must be online first (section 11), because Meta needs a public `https://` address to send messages to.

1. Go to [developers.facebook.com](https://developers.facebook.com/) → **My Apps** → **Create App** → type **Business** → add the **WhatsApp** product.
2. On **WhatsApp** → **API Setup**:
   - copy **Phone number ID** → `WHATSAPP_PHONE_NUMBER_ID`;
   - copy the **access token** → `WHATSAPP_ACCESS_TOKEN`. The test token expires after 24 hours; for real use, create a permanent one under **Business Settings** → **System users** with the `whatsapp_business_messaging` permission;
   - add your own phone number as a test recipient.
3. **App settings** → **Basic** → copy **App secret** → `WHATSAPP_APP_SECRET`.
4. Invent a long random text → `WHATSAPP_VERIFY_TOKEN`.
5. Add all four settings to Render / Hugging Face (or `.env`) and restart.
6. **WhatsApp** → **Configuration** → **Webhook** → **Edit**:
   - Callback URL: `https://YOUR-PUBLIC-ADDRESS/webhook`
   - Verify token: the text from step 4
   - click **Verify and save**, then subscribe to the **messages** field.
7. Send a WhatsApp message to the business number from your phone. The reply should arrive within seconds.

To test WhatsApp from your own computer without deploying, use [ngrok](https://ngrok.com/): run `ngrok http 8000` and use the `https://...ngrok-free.app` address it prints as the callback URL.

## 14. Safety features

| Protection | What it prevents |
|---|---|
| **Customer identity comes from the server, not the AI** | A customer cannot cancel someone else's booking by typing another phone number. WhatsApp bookings are tied to the sender's number; website bookings to the browser session. |
| **Slot re-check at booking time** | Two customers booking the same slot at the same moment. The second gets the closest free alternatives. |
| **Meta signature check** on `/webhook` | Fake messages sent by someone pretending to be WhatsApp. |
| **Duplicate filter** | Meta sometimes sends the same message twice; the AI answers only once. Delivery and read notifications are ignored. |
| **One message at a time per conversation** | Two quick messages from one customer getting mixed up. |
| **Rate limits** | A visitor using up your free AI quota: max 20 chat messages per 10 minutes, and 5 lead forms per hour, per visitor. |
| **Admin password** on all admin data | Strangers reading leads or changing your prices. |
| **Business-info validation** | Saving broken information that would make the AI fail (for example closing time before opening time). |
| **Friendly fallbacks** | If the AI or calendar is down, the customer gets a polite message instead of silence. |

## 15. Limits to know about

- **Free hosting forgets data** on restart (see the warning in [section 11](#11-put-it-online-for-free)). Moving storage to a free hosted database (such as Neon or Turso) would fix this; it is not built yet.
- **Run only one copy of the server.** The duplicate filter, rate limits, and conversation locks live in the server's memory. Free hosting runs one copy, so this is fine there.
- **One calendar = one chair or room.** The app cannot book two customers at the same time. A clinic with several doctors working in parallel needs one calendar per doctor, which needs code changes.
- **The Gemini free tier has daily limits.** Check your usage in [Google AI Studio](https://aistudio.google.com). When the limit is reached, the simulator shows "The assistant is unavailable right now".
- **AI models get retired.** If you see "model not found", change `GEMINI_MODEL` to the model named in the error message (see the next section).
- **Text only.** Voice notes and images get a polite "please type your question" reply.
- **The AI can make mistakes.** Test new prompts and business information in the simulator before showing a client.

## 16. Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| `GoogleModelNotFoundError ... no longer available` | Google retired that Gemini model | Put the model name from the error message in `GEMINI_MODEL` in `.env` and restart |
| `[Errno 10048] ... only one usage of each socket address` | The server is already running (maybe in another terminal) | Use the running one, or stop it with Ctrl + C first |
| `ModuleNotFoundError: No module named ...` | Command run without the project's Python | Start with `.venv\Scripts\python -m uvicorn app.main:app --reload` |
| `Could not import module "app.main"` or `FileNotFoundError: ... business_knowledge.json` | Command run from the wrong folder | `cd` into `whatsapp-singlish-booking-agent` first |
| Site opens, but every chat says "The assistant is unavailable" and the terminal mentions an API key | `.env` missing, or `GOOGLE_API_KEY` empty | Copy `.env.example` to `.env`, fill in the key, restart |
| Simulator: "The assistant is unavailable right now" | AI error: wrong key, quota used up, or model retired | Read the error in the server terminal |
| Simulator: "Demo limit reached" | Rate limit (20 messages per 10 minutes) | Wait 10 minutes |
| Admin: "Wrong password." | Password differs from `ADMIN_PASSWORD` | Check `.env`; restart after changing it |
| Admin: "Set ADMIN_PASSWORD to enable the admin panel." | `ADMIN_PASSWORD` is empty | Set it in `.env` or the host's settings and restart |
| Admin: red message after Save | Invalid information (it names the field) | Fix that field and save again |
| Admin Bookings: "Could not read Google Calendar." | Calendar not shared with the service account, or wrong Calendar ID | Repeat [section 12](#12-connect-a-real-google-calendar), step 6 |
| AI offers no slots for a day | Day is closed, a closed date, fully booked, or all times are within the minimum notice | Check **Hours & booking** in admin |
| Website looks unstyled | No internet: Tailwind and Alpine load from the internet | Check your connection |
| WhatsApp messages get no reply | Webhook not verified, not subscribed to **messages**, or one of the four settings missing | The start-up line must say `WhatsApp webhook: enabled`; check Meta's webhook page |
| Render site takes ~1 minute to open | The free app was asleep | Set up UptimeRobot ([section 11](#11-put-it-online-for-free)) |

## 17. Glossary

| Word | Meaning |
|---|---|
| **AI model / LLM** | "Large Language Model": the AI that reads and writes text (Gemini, Claude) |
| **Agent** | An AI that decides by itself which tools to use, step by step, to finish a task |
| **Tool** | A function the AI may ask the server to run, such as checking the calendar |
| **System prompt** | The written instructions given to the AI before every conversation (`app/prompts.py`) |
| **LangGraph / LangChain** | Python libraries for building AI agents and connecting them to AI providers |
| **Checkpoint / memory** | The saved history of each conversation, so the AI remembers earlier messages |
| **API** | A set of web addresses that programs (not people) call to exchange data |
| **API key** | A secret password that lets this app use an AI service; keep it private |
| **Endpoint / route** | One web address the server answers, such as `/api/chat` |
| **Webhook** | A web address that another service (Meta) calls to deliver events, such as new WhatsApp messages |
| **FastAPI** | The Python library that runs the web server |
| **Uvicorn** | The program that starts the FastAPI server |
| **JSON** | A simple text format for structured data, used by `business_knowledge.json` |
| **SQLite** | A small database stored in one file (`app.sqlite`, `checkpoints.sqlite`) |
| **Environment variables / .env** | Settings given to the app from outside the code, mostly secrets |
| **Docker / container** | A packaged box with the app and everything it needs, so it runs the same anywhere |
| **Service account** | A Google "robot" account the app uses to access a calendar |
| **Rate limit** | A cap on how many requests one visitor can make in a time window |
| **Lead** | A potential customer who left their contact details |
| **Singlish** | Sinhala written with English letters, often mixed with English words |
