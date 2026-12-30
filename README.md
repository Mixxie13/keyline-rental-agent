# Keyline · Rental Inquiry Agent

Keyline turns a rental inquiry into a lead and a reply for human review. It checks for repeat contacts, handles uncertain availability and records each tool result alongside the review decision.

**All renters, properties and inquiries are fictional. The inventory and CRM are mocks.** The local model path uses real Qwen3 function calls. Approval records a decision in SQLite. No messages can be sent.

![Keyline showing Maya’s inquiry and the four demo scenarios in local model mode](docs/inquiry.png)

## Try it in under a minute

Download the repository ZIP and extract it. Open a terminal in the folder containing `app.py`. Use Python 3.10 or newer with SQLite. The app uses only the standard library.

```sh
python app.py --fresh
```

Open [127.0.0.1:8000](http://127.0.0.1:8000), select **Maya Chen** and click **Run agent**. Review the tool activity, click **Approve draft**, then **Run again**. The second run skips the insert. Open **Audit log** to compare the two runs.

The default **Scripted · no LLM** mode runs the real Python tools in a fixed order without credentials or network calls. The screenshots show the separate local model mode. Stop with Ctrl+C. The `--fresh` option isolates the demo in a temporary database. Omit it to retain history in `demo.sqlite3`. Use `--port 8010` if 8000 is busy.

## Run real tool calls locally

1. Install [llama.cpp b6500](https://github.com/ggml-org/llama.cpp/releases/tag/b6500) and put `llama-server` on PATH. Download [Qwen3-0.6B-Q8_0.gguf](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf) to the project folder. The weights are excluded from Git.
2. Start inference in one terminal and wait until the server is listening.

```sh
llama-server -m Qwen3-0.6B-Q8_0.gguf --host 127.0.0.1 --port 8081 --jinja -c 4096 -t 4
```

3. Stop any earlier Keyline instance. In a second terminal run

```sh
python app.py --local --fresh
```

Open [Keyline](http://127.0.0.1:8000) and check for **local · qwen3**. Allow several seconds per call on CPU. A model failure stops the run. There is no automatic switch to scripted mode.

## Architecture

```mermaid
flowchart TD
  UI[Browser · four fictional inquiries] --> API[Python HTTP server]
  API --> A[Agent · validate next tool and arguments]
  A <-->|Function calls and results| M[Qwen3 via llama.cpp or scripted driver]
  A --> I[Mock inventory · Python fixtures]
  A --> C[Mock CRM · SQLite unique lead key]
  A --> D[Draft template · verified facts and chosen tone]
  D --> H[Human approval or rejection]
  A --> L[SQLite audit log]
  H --> L
```

[The agent](agent.py) exposes only the tools allowed at each step. The model chooses which lookup comes first. Python binds each call to the selected inquiry, requires both lookups before saving, and excludes the save tool for an existing lead. A unique key on normalized email, property and unit also protects against concurrent inserts.

The model chooses a tone. Python renders the reply from a template so that an unconfirmed listing cannot become a promise. A saved lead survives a later draft failure, and a retry finds the existing record. Only the separate review endpoint can approve or reject a pending draft.

<img src="docs/review.png" width="650" alt="Maya’s reply draft awaiting approval, with four timestamped tool results">

## Evidence from local inference

[The four captured runs](sample-runs.json) include 12 function calls returned by llama-server, plus the application’s UTC events and drafts. Each `tool_calls` array collects the original call objects across successive model turns. The following object comes directly from Maya’s fourth turn.

```json
{
  "type": "function",
  "function": {
    "name": "draft_reply",
    "arguments": "{\"tone\":\"warm\"}"
  },
  "id": "KSsFphNp2eSLC2tIWTl5KW5rQndG76BJ"
}
```

| Maya’s call | Arguments | Recorded tool result |
| --- | --- | --- |
| `lookup_availability` | `{}` | Juniper House #204 · available |
| `check_lead` | `{}` | No match |
| `save_lead` | `{}` | Lead saved |
| `draft_reply` | `{"tone":"warm"}` | warm · ready for review |

IDs and timestamps vary across runs. The empty argument objects reflect the server-side binding to a single fixture.

## Test results

**7 of 7 offline tests passed** on Python 3.12. They cover review transitions, existing leads, simultaneous submissions, uncertain availability, timeout handling, invalid tool order and error redaction. **All four local inference checks passed**, including the expected failure below. The browser walkthrough also verified approval, rejection and audit history.

| Fixture | Calls | Observed behavior |
| --- | ---: | --- |
| Maya · new | 4 | Saved one lead and offered a tour |
| Leo · returning | 3 | Skipped the save and drafted a reply |
| Nora · unconfirmed | 4 | Saved the inquiry and said availability needs verification |
| Finn · timeout | 1 | Stopped before saving or drafting |

Run the tests from the repository root. The second command requires the local model server and prints a fresh JSON trace using an isolated database.

```sh
python -m unittest -v
AGENT_MODE=local python smoke.py
```

On PowerShell use `$env:AGENT_MODE="local"` followed by `python smoke.py`. See the [two-and-a-half-minute walkthrough](RECORDING.md).

## Scope and privacy

This single-user demo has no authentication. Keep it on loopback. Contact addresses use the reserved example.com domain. The UI displays the latest 50 runs. The SQLite log is local and editable.

An optional hosted adapter uses `AGENT_MODE=openai` and `OPENAI_API_KEY` from the server environment. This sends fictional context to the OpenAI API and may incur charges. It was excluded from the live test results. The default hosted model is `gpt-4.1-mini`. Use `AGENT_MODEL` to override the model label and request name. Never commit credentials or use client data.
