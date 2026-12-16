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

Phase 1 provides a local cooking chat API on Windows. Pantry tracking,
Gmail, voice and the iPhone interface are planned.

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
message to the list. Send up to nine alternating messages. Only the model
setting is stored in SQLite. The API has no login, so keep it on localhost.

Run the tests with `.\.venv\Scripts\python.exe -m unittest -v`.
They use a temporary database and simulated Ollama responses.

## Future goals

Add optional calorie, protein and nutrition tracking after the core
cooking and pantry workflow works.
