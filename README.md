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

Planning only. The goal is to run locally on a Windows PC without paid
AI services. The PC needs to be awake to serve the iPhone app.
The proposed stack is FastAPI, SQLite, Ollama, Whisper and Piper.
Start with an iPhone web app and a talk button. Test hands-free activation
with Apple's Vocal Shortcuts.

## Future goals

Add optional calorie, protein and nutrition tracking after the core
cooking and pantry workflow works.
