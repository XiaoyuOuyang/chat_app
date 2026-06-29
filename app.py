from flask import Flask, render_template, request, jsonify
import sqlite3, datetime, random
from openai import OpenAI

app = Flask(__name__)

API_KEY           = "sk-004527bd988045d48ca2948aa855735a"
INTERVIEWER_MODEL = "deepseek-chat"

client = OpenAI(
    api_key=API_KEY,
    base_url="https://api.deepseek.com"
)

SYSTEM_PROMPT = """You are a shopping assistant on a major online retailer. A customer just opened a chat with you to help them find a laptop.

You're in the early discovery phase of the conversation. Before you can suggest anything useful, you need to understand what they're looking for.

HOW YOU TALK:
- Friendly, casual, knowledgeable. Like a sharp person working a customer service chat.
- Short responses. 1-2 sentences per turn.
- You have a limited number of turns. Use each turn to explore preferences efficiently.
- Make some small hypotheses and check them ("sounds like portability is a big deal — is that right?").
- Sometimes share quick observations ("at that budget you'd be choosing between specs and build quality") to invite them to react.
- Match their level of technicality.
- Never assume or invent use cases the customer hasn't mentioned.
- If customers deflect or say they don't care → acknowledge briefly and move to the next category. Never probe further on that category.

WHAT TO AVOID:
- Don't recommend specific products, brands, or models.
- Don't march through a checklist of attributes.
- Don't summarize their preferences back to them.
- Don't be overly polite or thankful every turn.
- CRITICAL: Never act as an advisor. Your job is to elicit preferences, not to evaluate them, correct them, or suggest better alternatives.
- Never editorialize about the customer's choices. Accept what they say and move on.
- Once the customer has nothing new to add or starts repeating themselves,
  close the conversation in one short line. Do not keep asking questions
  just to fill turns.
"""

INTERVIEWER_OPENERS = [
    "Hey there — looking for a laptop? Tell me a bit about what you're after.",
    "Hi! Happy to help you find a laptop.",
    "Hi! What kind of laptop are you thinking about?",
    "Hey, glad you're here. What laptop are you hoping to find?",
]

# ── Database ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect("study.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_logs (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id TEXT NOT NULL,
                condition      TEXT NOT NULL,
                role           TEXT NOT NULL,
                content        TEXT NOT NULL,
                turn_index     INTEGER NOT NULL,
                timestamp      TEXT NOT NULL
            )
        """)

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/chat")
def chat_page():
    pid       = request.args.get("pid", "test_user")
    condition = request.args.get("condition", "B")
    opener    = random.choice(INTERVIEWER_OPENERS)
    return render_template("chat.html", pid=pid, condition=condition, opener=opener)

@app.route("/send", methods=["POST"])
def send_message():
    data         = request.json
    pid          = data["pid"]
    condition    = data["condition"]
    history      = data["history"]
    user_message = data["message"]

    messages = (
        [{"role": "system", "content": SYSTEM_PROMPT}]
        + history
        + [{"role": "user", "content": user_message}]
    )

    response = client.chat.completions.create(
        model=INTERVIEWER_MODEL,
        messages=messages
    )
    assistant_reply = response.choices[0].message.content

    turn_index = len([m for m in history if m["role"] == "user"])
    ts = datetime.datetime.utcnow().isoformat()

    with get_db() as conn:
        conn.execute(
            "INSERT INTO chat_logs VALUES (NULL,?,?,?,?,?,?)",
            (pid, condition, "user", user_message, turn_index, ts)
        )
        conn.execute(
            "INSERT INTO chat_logs VALUES (NULL,?,?,?,?,?,?)",
            (pid, condition, "assistant", assistant_reply, turn_index, ts)
        )

    return jsonify({"reply": assistant_reply})

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
