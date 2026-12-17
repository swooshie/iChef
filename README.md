# iChef :)

iChef is a planned voice assistant that answers "What should I cook today?"
Each morning it suggests breakfast, lunch and dinner based on your routine,
recent meals, leftovers and groceries that need using soon.

## How it should work

1. Read new itemized Walmart receipts from a personal Gmail account and
   Weee! receipts from a school Gmail account. For shared orders, use the
   receipt name as a clue and ask which items belong to you.
2. Plan meals for today or tomorrow using confirmed groceries. Keep
   quantities and freshness estimates editable.
3. Tell iChef what you cooked. It shows a preview and speaks the main question.
   Check the amounts before confirming a pantry update.

> You: I made paneer bhurji.
>
> iChef: Did you use 200 g of paneer, one onion and one tomato?
>
> You: Two tomatoes. Everything else is right.

## Project status

Phase 8 adds daily planning and optional iPhone reminders.

## Daily briefing

Open Daily briefing to see today's meals or tomorrow's breakfast. The
evening view highlights advance prep. Tap a dish for its steps. Picking
a suggestion in chat ("I'm going to make the butter toast") saves the
choice for that date without logging a meal or deducting ingredients.
If a key ingredient runs out, the live briefing only shows available options.

Confirmed cooking history helps rank dishes by time of day. A clear cue
such as "I'm working from home tomorrow" stores a dated category locally.
Repeated weekday cues from the prior eight weeks inform estimates. Explicit
plans take priority. iChef does not access your work calendar.

Run `./briefings.ps1` once in PowerShell to register daily Windows tasks
for 6 AM and 8 PM local time. Keep Windows signed in and the PC awake
and online. After a missed start, tasks skip alerts three hours or more late.
The app builds each briefing when opened, even without alerts.

On iOS 16.4 or later, open iChef from the Home Screen, select Daily briefing,
tap Enable iPhone alerts and allow notifications. The alert is generic.
Apple handles delivery. Only the morning/evening indicator is in the
encrypted payload. The subscription and signing key stay in ignored local
storage. Turn off alerts in the same panel to remove the device.

## Private iPhone access

Keep the PC awake, signed in and online with Ollama running. Both devices
use the same local kitchen. There is no offline copy on the phone.

1. Install [Tailscale](https://tailscale.com/download) on Windows and iPhone.
   Connect both with the same personal account.
2. From the project directory in PowerShell, stop any manual iChef server.
   Run `./startup.ps1` once, then `Start-ScheduledTask -TaskName 'iChef - Kitchen'`.
   This starts iChef in the background at each Windows sign-in. For a
   manual start instead, run `./.venv/Scripts/python.exe -m ichef.server`.
3. Run `./mobile.ps1`. Follow any [Serve](https://tailscale.com/docs/features/tailscale-serve)
   HTTPS approval prompt. The certificate hostname can appear in public
   certificate logs. The app stays private. Use the URL printed by the script.
4. In Safari on iPhone, open that HTTPS link. Use Share, Add to Home Screen,
   Open as Web App and Add. Allow microphone access when prompted. Keep
   the app in the foreground for hands-free mode. Test with Wi-Fi off.

Only proxy the guarded loopback port 8016 using Tailscale Serve. Never
publish the desktop port 8015 or use Funnel. Serve supplies the identity
header. The mobile listener checks it against the account in the ignored
`data/tailscale.json` and only routes chat, kitchen, voice, briefings and push setup.
All personal devices signed into that account can use chat, including
pantry updates. Keep the Windows account and local machine trusted.

To stop the private HTTPS mapping created here, run
`tailscale serve --https=443 off`. To stop the scheduled kitchen and disable
future launches, run `Stop-ScheduledTask -TaskName 'iChef - Kitchen'` and
`Disable-ScheduledTask -TaskName 'iChef - Kitchen'`.

## Web kitchen

Use Kitchen chat to switch between voice and text in one conversation.
Tap the steaming bowl or the microphone beside Send to talk. The page
shows when speech is being transcribed, when iChef is thinking and when
audio is being prepared. Choose Light, Dark or System under Appearance in the sidebar.
The browser remembers your choice and respects system reduced motion settings.
Enter sends a message and Shift+Enter starts a new line. Log a meal
prefills a draft. New chat clears the conversation while keeping kitchen
records. The sidebar lets you search pantry items, saved recipes and
cooking history. Opening these read-only views pauses microphone capture.
Returning to chat resumes hands-free mode if it was enabled.
On small screens, use the menu button to reveal the sidebar.

## Talk to iChef

After installing the dependencies below, download the local speech models
once and start the local server from the repository root.

```powershell
.\.venv\Scripts\python.exe -m ichef.voice.models
.\.venv\Scripts\python.exe -m uvicorn ichef.app:app --host 127.0.0.1 --port 8015
```

Open [Kitchen chat](http://127.0.0.1:8015/voice/) in Edge or Chrome.

- Tap the microphone to start and tap again to finish. Allow microphone
  access when prompted. You can also type.
- Enable Hands-free and say "Hey Chef, what should I cook?"
  Say the wake phrase once per session. Follow-ups work after a pause,
  a typed message or a trip to Pantry. Nearby speech can also be accepted
  as a request until you stop, hide the tab or start a new conversation.
  Longer turns are transcribed in parts and sent as one message after a
  pause. Say "yes" to confirm only after checking a meal preview.
- Say "Bye Chef" or "stop listening" to end the conversation and release
  the mic. The transcript stays visible until New chat.
- Stop, switching tabs or hiding the window releases the microphone.
  Return to the tab and enable Hands-free again. Speak replies controls
  playback. New conversation clears the visible history.

Hands-free mode sends speech segments, including background speech, to
Whisper on this PC. The browser checks the transcript for the wake phrase
at the start of each session. It ignores input during processing and
playback. Recognition can mishear speech. Audio stays in memory and is
not recorded to disk. Confirmed actions and pending previews use SQLite.

The first download is about 900 MB in the ignored data/models directory.
Recognition uses faster-whisper small.en with CPU int8. Speech uses Kokoro
Heart with Piper Lessac medium as an offline fallback. For planner results,
iChef speaks the top pick and its timing. Other suggestions stay in the
written conversation. The optional browser smoke test requires Playwright and
Edge with the server running on port 8015. Run it with
`./.venv/Scripts/python.exe -m tests.voice_browser` using synthetic audio.

## Meal suggestions

Ask "What goes with chicken curry?" for pantry-matched sides. Pairing
questions skip meal logging. Select a suggestion to expand ingredients
and instructions in place. Starter quantities are estimates. Saved recipes
use your recorded method. See [FoodSafety.gov](https://www.foodsafety.gov/food-safety-charts/safe-minimum-internal-temperatures)
for cooking temperatures.

Ask "What should I cook?" and choose a meal, or try "Suggest dinner
tomorrow without eggs" or "Breakfast in 15 minutes". Send the conversation
history with "Something else" to skip the previous picks.

Python matches a starter menu, saved recipes with plain ingredient names,
and leftovers against available stock. Water is assumed. Explicit minute
limits exclude unknown durations. Simple exclusions like "without eggs"
match individual stock names. Compound ingredients, dietary restrictions
and portion sizes need a manual check.

Qwen ranks eligible IDs using preferences, routine and recent dishes.
The planner retries an invalid ranking once and falls back to local ordering
if needed. Python displays up to three choices. Planning never deducts stock.
This validation covers the meal planner only. General chat replies are
generated directly by the model.

## Advance preparation

The planner counts waiting time toward a stated time limit. Dishes that
need more time or have an unknown advance duration can appear separately
under "Plan ahead". The whole-moong version of khichdi budgets a four-hour
soak plus 40 minutes of cooking. Say "already soaked" when appropriate.
For recognized frozen proteins, check the package for thawing instructions.
Use "already thawed" only when the ingredient is ready.

Saved recipes accept optional fields such as `"advance_step": "Soak beans"`,
`"advance_minutes": 480` and `"cook_minutes": 45`. The cook time includes
ordinary preparation. Missing advance durations stay unknown.

## Cooking check-ins

For a single item tracked by count, say "I ate one apple, update my pantry".
An explicit request applies that exact deduction immediately and returns
the saved balance. Unclear quantities, duplicate batches and insufficient
stock leave the pantry unchanged. The web client sends a per-message
request ID to avoid applying the same request twice on retry.

Send "I made scrambled eggs" to preview a one-serving estimate. To supply
the quantities yourself, try "I made scrambled eggs using 3 eggs".
Use exact pantry names and the units you track. Only numbered stock can
be deducted. Plain egg dishes start at two eggs when available.

- Send the conversation history and reply "I used 3 eggs" to replace the
  whole deduction list. Repeat any other ingredients you want to keep.
- Reply "yes" to commit the displayed changes or "cancel" to discard them.
  API clients should retain the assistant response including draft_id in history.
  For unfamiliar dishes, give the amounts or say "log only" to leave stock unchanged.
- A preview expires after 30 minutes. Confirming it twice cannot deduct
  twice. Changed stock requires a fresh preview.

Check-ins log the dish and confirmed deductions. They do not infer leftovers
or overwrite personal recipes. Use the meals and recipe endpoints for those.

## Project layout

- `ichef/` contains the API, kitchen memory, grocery review and shared paths.
- `ichef/gmail/` contains the Gmail scanner and receipt parser.
- `ichef/voice/` contains the local speech endpoints, models setup and browser page.
- `tests/` contains the automated tests.
- `data/` and `secret/` hold private local files and are ignored by Git.

## Try a conversation

Install Python 3.12 and Ollama, then open PowerShell in the project folder.
With Ollama running, set up the app once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3:4b
```

Start the API and leave this terminal open.

```powershell
.\.venv\Scripts\python.exe -m uvicorn ichef.app:app --host 127.0.0.1
```

Open [the interactive API](http://127.0.0.1:8000/docs), expand
`POST /chat`, click **Try it out**, paste the following and click **Execute**.

```json
{"messages": [{"role": "user", "content": "I have eggs and rice. What can I make in 10 minutes?"}]}
```

For a follow-up, append the returned assistant object and your next user
message to the list. Send up to nine alternating messages. Chat reads
kitchen memory. Grocery commands can queue items and explicit confirmations
can change inventory. General conversations are not saved.
The API has no login, so keep it on localhost.

Run the tests with `.\.venv\Scripts\python.exe -m unittest -v`.
They use a temporary database and simulated Ollama responses.

## Kitchen memory

Use the endpoints in /docs. Records live in the ignored data/ichef.sqlite3.
Use fictional examples only in a disposable database.

- GET /kitchen shows the profile, routine, stock, warnings, recipes and meal
  history. Use ?day=2026-12-21 to check a particular date.
- PUT /profile replaces the full profile. Read it first to preserve existing
  preferences. Each override replaces that weekday's plan for one date.

```json
{"preferences":"Quick meals","weekly":{"Monday":"Office"},"overrides":{"2026-12-21":"Home, gym at 6"}}
```

- POST /stock adds one batch. Use grocery, spice, packet, leftover or takeout.
  PUT /stock/{stock_id} replaces a batch. DELETE /stock/{stock_id} removes it.
  Use available alone for yes/no tracking or add a description like "half a jar".
  For estimates, count in any consistent unit. Capacity uses the same unit.

```json
{"name":"Paprika","kind":"spice","amount":3,"unit":"spoons","capacity":10}
```

- POST /meals previews stock deductions, optional remaining food and an
  optional recipe. Replace the example ID with the one returned by /stock.
  Review the preview, then send the same body once with ?confirm=true.
  A second confirmed request records a second meal. Stock and history
  change together. Descriptive amounts require manual edits.

```json
{
  "dish":"Bean soup",
  "used":[{"stock_id":1,"amount":1,"unit":"spoons"}],
  "remaining":{"name":"Bean soup","kind":"leftover","description":"half a bowl"},
  "recipe":{"dish":"Bean soup","ingredients":["beans","paprika"],"method":"Simmer together","taste_notes":"Try lemon next time"}
}
```

- PUT /recipe previews the recipe object alone. Add ?confirm=true to save
  or replace the recipe by dish name. Chat suggestions never overwrite it.
- Ask "What should I cook?" to choose a meal based on PC time. This prompt
  includes up to two low-stock notices at or below 20% capacity. No push
  notifications yet. The full list is in GET /kitchen.

## Grocery review

Send these commands to POST /chat. Each command works as a single user turn.

1. Try "I brought home 2 bags of rice and 3 apples" or "add 4 pears".
2. Use "review groceries" for the oldest pending batch. GET /groceries
   lists all batches. Verify the item names, quantities and dates.
3. For batch 7, "confirm 7: 1, 3" imports only lines 1 and 3 and discards
   the rest. "skip 7" dismisses it. For incorrect estimates, skip the batch
   and add corrected items manually. No name match implies ownership.

## Optional Gmail setup

Use a Google Cloud project with the Gmail API enabled. Configure Google
Auth Platform for an external audience, add permitted accounts as test
users, and create a Desktop OAuth client. See the
[Google setup guide](https://developers.google.com/workspace/gmail/api/quickstart/python).
Save the downloaded JSON as secret/credentials.json. Never share this file.
Optional data/owner.txt contains the name to look for in receipts.
Credentials, tokens and SQLite records are local files, not encrypted by
iChef. Restrict access to your Windows account. Keep the API on localhost.

Run each command separately and choose the corresponding account in the
browser. Skip the school login if administrator policy blocks it.

```powershell
.\.venv\Scripts\python.exe -m ichef.gmail.gmail_scan personal
.\.venv\Scripts\python.exe -m ichef.gmail.gmail_scan school
.\.venv\Scripts\python.exe -m ichef.gmail.gmail_scan scan
```

The Gmail read-only scope covers the mailbox. The scanner searches the
last 30 days for receipt, delivery and order subjects from walmart.com
(personal) and sayweee.com (school). Edit STORES in ichef/gmail/gmail_scan.py for
other sender domains. Reconnect when Google expires test credentials.
Revoke access in your Google account to disconnect.

Use "please check my gmails" or POST /gmail/check anytime. GET /gmail/status
shows the latest run. To install on a new PC, run schedule.ps1 once where
permitted. The Windows task runs at 9 PM local time while signed in, with
catch-up enabled, independently of the API. It queues reviews silently.
The task returns code 1 if both accounts are disconnected or a scan failed.

Only common text and HTML quantity lines are recognized. Unsupported
messages count as unparsed. Attachments and linked receipts are skipped.
Receipt dates fall back to the message date. Duplicate checks use message
IDs and recognized order numbers. Partial shipments sharing one order
number can be skipped, and separate emails without order numbers can
produce duplicate proposals. Review before adding anything.

## Future goals

Add optional calorie, protein and nutrition tracking after the core
cooking and pantry workflow works.
