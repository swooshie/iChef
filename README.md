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
3. Tell iChef what you cooked. It estimates ingredients, reads them back
   and waits for corrections before updating the pantry.

> You: I made paneer bhurji.
>
> iChef: Did you use 200 g of paneer, one onion and one tomato?
>
> You: Two tomatoes. Everything else is right.

## Project status

Phase 2 adds kitchen memory to the local Windows cooking API. Gmail,
voice and the iPhone interface are planned.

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
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1
```

Open [the interactive API](http://127.0.0.1:8000/docs), expand
`POST /chat`, click **Try it out**, paste the following and click **Execute**.

```json
{"messages": [{"role": "user", "content": "I have eggs and rice. What can I make in 10 minutes?"}]}
```

For a follow-up, append the returned assistant object and your next user
message to the list. Send up to nine alternating messages. Chat reads
kitchen memory but does not save messages or change inventory.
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

## Future goals

Add optional calorie, protein and nutrition tracking after the core
cooking and pantry workflow works.
