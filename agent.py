"""Guarded rental workflow. No delivery capability."""

import json
import os
import sqlite3
import uuid
from contextlib import closing
from urllib.request import Request, urlopen

CASES = {
    "new": (
        "New inquiry",
        "Maya Chen",
        "Juniper House",
        "204",
        "2 bed",
        "$2,150",
        "Hi! Is apartment 204 still available for an October 1 move-in? I’d love to schedule a tour this week.",
    ),
    "repeat": (
        "Existing lead",
        "Leo Park",
        "Oak & Fifth",
        "301",
        "1 bed",
        "$1,840",
        "Following up on my earlier note about 301. Is it still open for October 1?",
    ),
    "unknown": (
        "Unconfirmed",
        "Nora Ellis",
        "Harbor Lofts",
        "12",
        "Studio",
        "$1,620",
        "Could you confirm whether loft 12 will be ready by October 1?",
    ),
    "error": (
        "Lookup error",
        "Finn Reed",
        "Cedar Court",
        "8B",
        "2 bed",
        "$2,320",
        "Is 8B available on October 1? I’d like to take a look.",
    ),
}
INVENTORY = {
    "Juniper House": "available",
    "Oak & Fifth": "available",
    "Harbor Lofts": "unconfirmed",
}
MODE = os.getenv("AGENT_MODE", "scripted")
MODEL = os.getenv("AGENT_MODEL", "gpt-4.1-mini" if MODE == "openai" else "qwen3")
DB = os.getenv("AGENT_DB", "demo.sqlite3")
TOOLS = {
    "lookup_availability": "Check the requested unit for October 1.",
    "check_lead": "Find an existing lead for this contact and unit.",
    "save_lead": "Insert this contact and unit if absent.",
    "draft_reply": "Choose a tone for a factual reply to the inquiry.",
}


def contact(name):
    return name.lower().replace(" ", ".") + "@example.com"


def initialize():
    if MODE not in ("local", "openai", "scripted"):
        raise ValueError("Invalid AGENT_MODE")
    with closing(sqlite3.connect(DB)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS leads(email TEXT, property TEXT, unit TEXT,
          PRIMARY KEY(email,property,unit));
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, scenario TEXT,
          engine TEXT, state TEXT, draft TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS events(run TEXT, time TEXT DEFAULT CURRENT_TIMESTAMP,
          action TEXT, detail TEXT);
        """)
        db.execute(
            "INSERT OR IGNORE INTO leads VALUES(?,?,?)",
            (contact(CASES["repeat"][1]), *CASES["repeat"][2:4]),
        )


def schema(name):
    props = (
        {"tone": {"type": "string", "enum": ["warm", "concise"]}}
        if name == "draft_reply"
        else {}
    )
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": TOOLS[name],
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": list(props),
                "additionalProperties": False,
            },
        },
    }


def choose(messages, allowed, capture=None):
    if MODE == "scripted":
        name = allowed[0]
        return name, {"tone": "warm"} if name == "draft_reply" else {}, "fixture"
    body = dict(
        model=MODEL,
        messages=messages,
        temperature=0,
        tool_choice="required",
        tools=list(map(schema, allowed)),
        parallel_tool_calls=False,
    )
    headers = {"Content-Type": "application/json"}
    if MODE == "local":
        endpoint = "http://127.0.0.1:8081/v1/chat/completions"
        body["chat_template_kwargs"] = {"enable_thinking": False}
    else:
        endpoint = "https://api.openai.com/v1/chat/completions"
        headers["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
        body["store"] = False
    with urlopen(
        Request(endpoint, json.dumps(body).encode(), headers), timeout=45
    ) as response:
        (call,) = json.load(response)["choices"][0]["message"]["tool_calls"]
    if capture is not None and MODE == "local":
        capture.append(call)
    fn = call["function"]
    return fn["name"], json.loads(fn["arguments"]), call["id"]


def event(db, rid, action, detail):
    db.execute(
        "INSERT INTO events(run,action,detail) VALUES(?,?,?)", (rid, action, detail)
    )


def run(case, capture=None):
    _, person, prop, unit, _, _, question = CASES[case]
    key = contact(person), prop, unit
    rid = uuid.uuid4().hex
    engine = "Scripted" if MODE == "scripted" else f"{MODE} · {MODEL}"
    messages = [
        {
            "role": "system",
            "content": "You are a leasing assistant. Call one supplied tool at a time. Check availability and lead records, save only new leads, then draft a reply. Prefer warm for tours, concise for follow-ups.",
        },
        {"role": "user", "content": f"{person}, {prop} #{unit}: {question}"},
    ]
    allowed = ["lookup_availability", "check_lead"]
    draft = ""
    with closing(sqlite3.connect(DB)) as db:
        with db:
            db.execute(
                "INSERT INTO runs VALUES(?,?,?,'Running','')", (rid, case, engine)
            )
            event(db, rid, "Started", engine)
        try:
            while allowed:
                name, args, cid = choose(messages, allowed, capture)
                if name not in allowed or not isinstance(args, dict):
                    raise ValueError
                if name == "draft_reply":
                    if args not in ({"tone": "warm"}, {"tone": "concise"}):
                        raise ValueError
                elif args:
                    raise ValueError
                allowed.remove(name)
                with db:
                    if name == "lookup_availability":
                        if case == "error":
                            raise TimeoutError
                        status = INVENTORY.get(prop, "unconfirmed")
                        result = f"{prop} #{unit} · {status}"
                    elif name == "check_lead":
                        exists = db.execute(
                            "SELECT 1 FROM leads WHERE email=? AND property=? AND unit=?",
                            key,
                        ).fetchone()
                        result = (
                            "Existing lead · skipped save" if exists else "No match"
                        )
                    elif name == "save_lead":
                        inserted = db.execute(
                            "INSERT OR IGNORE INTO leads VALUES(?,?,?)", key
                        ).rowcount
                        result = (
                            "Lead saved"
                            if inserted
                            else "Concurrent match · skipped save"
                        )
                    else:
                        greeting = f"Hi {person.split()[0]},"
                        if args["tone"] == "warm":
                            greeting += " thanks for reaching out!"
                        if status == "available":
                            line = f"Unit {unit} at {prop} is available for October 1. What day and time would work for a tour?"
                        else:
                            line = f"We still need to verify October 1 availability for unit {unit} at {prop}. We’ll follow up once we know more."
                        draft = greeting + "\n\n" + line + "\n\nKeyline Leasing"
                        result = (
                            args["tone"]
                            + " · "
                            + (
                                "verification needed"
                                if status != "available"
                                else "ready for review"
                            )
                        )
                    event(db, rid, name, result)
                messages.extend(
                    [
                        {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": cid,
                                    "type": "function",
                                    "function": {
                                        "name": name,
                                        "arguments": json.dumps(args),
                                    },
                                }
                            ],
                        },
                        {"role": "tool", "tool_call_id": cid, "content": result},
                    ]
                )
                if not allowed and name in ("check_lead", "lookup_availability"):
                    allowed = ["draft_reply"] if exists else ["save_lead"]
                elif name == "save_lead":
                    allowed = ["draft_reply"]
            state = "Needs review"
        except Exception as exc:
            state = "Failed"
            with db:
                event(
                    db,
                    rid,
                    "Stopped",
                    (
                        "Inventory timeout"
                        if case == "error" and type(exc) is TimeoutError
                        else "Model or tool failure · check configuration and retry"
                    ),
                )
        with db:
            db.execute(
                "UPDATE runs SET state=?, draft=? WHERE id=?", (state, draft, rid)
            )
    return rid


def decide(rid, decision):
    if decision not in ("Approved", "Rejected"):
        raise ValueError
    with closing(sqlite3.connect(DB)) as db, db:
        if not db.execute(
            "UPDATE runs SET state=? WHERE id=? AND state='Needs review'",
            (decision, rid),
        ).rowcount:
            raise ValueError
        event(db, rid, "Human review", decision + " · nothing sent")


def snapshot():
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        runs = [
            dict(r)
            for r in db.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 50")
        ]
        for r in runs:
            r["events"] = [
                dict(e)
                for e in db.execute(
                    "SELECT * FROM events WHERE run=? ORDER BY rowid", (r["id"],)
                )
            ]
        return dict(
            cases={k: [*v, contact(v[1])] for k, v in CASES.items()},
            runs=runs,
            leads=db.execute("SELECT count(*) FROM leads").fetchone()[0],
            mode=MODE,
            model=MODEL,
        )
