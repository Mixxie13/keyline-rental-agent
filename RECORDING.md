# Keyline recording script · 2 minutes 30 seconds

Start llama-server as shown in the [README](README.md), then run `python app.py --local --fresh`. Open http://127.0.0.1:8000. Keep the browser and a second tab with [the captured calls](sample-runs.json) in frame. Hide terminals, personal tabs and bookmarks. Trim long waits if needed.

### 0:00–0:18 · Show the header and four scenarios

“Keyline helps a leasing agent answer rental inquiries and avoid duplicate leads. The people and properties are fictional. The inventory and CRM are mocks. The label at the top shows that Qwen3 is running locally.”

### 0:18–0:50 · Select Maya Chen and click Run agent

“Maya wants to move on October first and asks for a tour. The model calls tools to check availability and look for a matching contact. Python limits the tools available at each step. Here the unit is available and there’s no match, so Keyline saves a lead. The model picks a tone and a template supplies the verified facts.”

Scroll to **Tool activity** and point out the four entries.

### 0:50–1:06 · Click Approve draft

“I can read the draft before making a decision. Approval adds a human review entry to the audit log. No message leaves this demo.”

Show **Approved · nothing sent** and the lead count in the footer.

### 1:06–1:28 · Scroll up, select Leo Park and click Run agent

“Leo has already asked about this unit. The existing lead check skips the save, so the count stays at two. SQLite also enforces uniqueness if two inquiries arrive at the same time.”

### 1:28–1:55 · Run Nora Ellis and click Reject

“Harbor Lofts has no confirmed date. We can save Nora’s inquiry, but the reply says we still need to verify availability. I’ll reject this draft until I hear back from the property manager.”

### 1:55–2:12 · Run Finn Reed

“Here I’ve simulated an inventory timeout. The run stops before it creates a lead or a draft. The reason is visible in the activity log.”

### 2:12–2:30 · Open Audit log, select Maya, then show the JSON tab

“I can trace the tool results and my approval here. In the repository, the sample runs also show exactly what the model returned, including the function name, arguments and call ID.”

If recording without inference, start with `python app.py --fresh`. Say “This walkthrough uses a scripted driver. The separate sample runs show real Qwen3 calls.” Describe the actions on screen as scripted throughout.
