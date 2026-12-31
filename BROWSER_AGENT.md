# 🧑‍💻 Browser Agent: an LLM that uses the app by itself

The agent opens the Travel Guide Assistant in a browser, reads the page, chooses what to do next, and brings back the
answer. It works in a **ReAct** loop, short for "Reason + Act". (It is not related to the JavaScript library with the same name.)

It runs on the same 135M-parameter model as the rest of the app, on a laptop CPU, with no dependency on the cloud. In testing it
**completed all 36 runs with the right answer**, each in the shortest possible path of 4 turns ([results](#-results)).

![The Browser Agent tab after a completed task](images/browser_agent_result.png)

## 📌 What it does

A task names a tab and a question, for example:

> On the **Agentic RAG** tab, ask: *What currency is used in Tokyo?*

The agent starts on the Overview tab and has to find its own way: open the right tab, type the question, click **Ask**,
notice that the answer has arrived, and finish.

## 🔄 How the loop works

Every turn has three parts:

| Part | What happens | Who does it |
|---|---|---|
| 👁️ **Observation** | The page is read: the open tab, the question box and the answer | Playwright, which controls the browser |
| 💭 **Thought** | One short sentence about the situation | The LLM |
| ⌨️🖱️ **Action** | One choice from the actions that are possible at that moment | The LLM chooses, Playwright carries it out |

The result of the action is what the agent reads in the next turn. The loop ends when the LLM chooses `finish`.

![The loop: the task starts it. In each turn Playwright reads the page, the LLM writes a short thought and picks one action from a short list, and the page change starts the next turn. Choosing finish copies the answer from the page. The agent stays inside this app, with at most 10 turns and a Stop button.](images/browser_agent_flow.svg)

A complete run looks like this:

| Turn | 👁️ Observation | 💭 Thought | ⌨️🖱️ Action |
|---|---|---|---|
| 1 | Open tab: Overview. Question box: none. Answer: none. | The Agentic RAG tab is not open yet, so I ask the right question. | `open the Agentic RAG tab` |
| 2 | Open tab: Agentic RAG. Question box: wrong question. Answer: none. | The Agentic RAG tab is open and the box has the wrong question, so I type the question. | `type the question` |
| 3 | Open tab: Agentic RAG. Question box: right question. Answer: none. | The Agentic RAG tab is open and the answer is shown for the right question, so I finish. | `click Ask` |
| 4 | Open tab: Agentic RAG. Question box: right question. Answer: shown for the right question. | The Agentic RAG tab is open and the answer is shown for the right question, so I finish. | `finish` |

The answer it brought back: **The currency in Tokyo is the Japanese yen (JPY).** The run took 18 seconds.

Turn 3 shows the guided choices at work: the thought already looks ahead to the answer, but `finish` is offered only once an answer
is on the page, so the agent clicks **Ask** first.

## 🚦 Guided choices

Guided choices are what make a 135M-parameter model a dependable agent. In every turn it chooses from a short list with only the
actions that make sense on the page:

| Action | When it is offered |
|---|---|
| `open the … tab` | Always, for the Overview, Documents, RAG and Agentic RAG tabs that are not open |
| `type the question` | A question box is on the page |
| `click Ask` | A question box is on the page |
| `finish` | An answer is on the page |

- 🧩 **Always a valid action:** a JSON schema limits the reply to the actions in the list.
- 🔀 **A real choice:** the list is shuffled in every turn, so picking the first item every time does not work. A seed sets the shuffle: the app picks a new seed for each run, so a second try can go differently, and `--seed` on the command line repeats a run's shuffles. The evaluation uses seeds 0, 1 and 2, which is why it runs each task 3 times.
- 🔁 **Recovery:** an action that changed nothing is not offered again until the page changes.
- 📋 **An exact answer:** the answer is copied from the page. The model does not rewrite it.

## 🛡️ It stays inside this app

- 🏠 **One address only:** the agent's browser can load only the app itself, `http://localhost:8501` on the same computer.
  Requests to websites and to other local ports are blocked, and pop-ups are closed.
- 🛤️ **App actions only:** there is no "go to an address" action, and the model never sees or writes an address.
- 🧼 **A clean browser:** every run starts with a fresh profile, without the cookies, logins or history of the normal browser.
- 🔒 **A short list of actions:** downloads, feedback, and the GraphRAG, Compare All, Evaluation, MCP and Browser Agent tabs are not
  on it.
- ⏹️ **Always under control:** one run at a time, at most 10 turns, no new turn after 10 minutes, and a **Stop** button.

## 📊 Results

All 12 practice tasks were run 3 times in each mode, 36 runs per mode, on a laptop CPU. A task counts as completed only
if the agent opened the right tab, asked the right question and finished with the answer on the page.

| Mode | How it chooses | Tasks completed | RAG tab | Agentic RAG tab | Average turns | Average time |
|---|---|---|---|---|---|---|
| 💭 **ReAct** | A thought, then an action | 36 of 36 (100%) | 18 of 18 | 18 of 18 | 4.0 | 15 s |
| ⚡ **Act** | An action without a thought | 36 of 36 (100%) | 18 of 18 | 18 of 18 | 5.2 | 14 s |
| 🎲 **Random** | A random action from the same list | 6 of 36 (17%) | 6 of 18 | 0 of 18 | 9.0 | 14 s |

The averages are for the completed runs.

- ✅ **The model makes real choices:** ReAct completed 6 times as many tasks as random choices from the same lists.
- 🎯 **Right answers:** every completed task ended with the correct answer to its question.
- 💭 **The thought saves turns:** ReAct always took the shortest path of 4 turns, while Act needed 5.2 on average. Act is slightly faster
  overall, because it writes less. `--mode act` runs the agent that way.
- 🧭 **Seeing the page, not the question:** the model is told which tab to use and whether the question in the box is the right one,
  but not the question's text. This keeps its thoughts on the page, and the agent types the exact question. The runs therefore
  differ in the tab and in the order of the actions.

## 🚀 How to run it

Start the app with `start_demo.bat`. The agent uses Edge or Chrome, whichever is installed.

**In the app:** open the 🧑‍💻 **Browser Agent** tab, choose one of the 12 practice tasks or type a question, and press **Start**. Each turn appears with its observation, thought, action
and a screenshot. Tick **Show the agent's browser window** to watch it click.

![A run in progress](images/browser_agent_running.png)

**From the command line:**

```powershell
.venv\Scripts\python.exe run_browser_agent.py --list             # the 12 tasks
.venv\Scripts\python.exe run_browser_agent.py --task 1 --show    # do task 1 in a visible browser window
.venv\Scripts\python.exe run_browser_agent.py --tab RAG --question "What currency is used in Tokyo?"
.venv\Scripts\python.exe run_browser_agent.py --evaluate         # every task, 3 times, in all three modes (about an hour)
```

## ⚙️ Settings

In `config.py`:

| Setting | Meaning |
|---|---|
| `APP_URL` | The only address the agent may open. It must be on the same computer |
| `AGENT_MAX_TURNS` | The most turns in one run (10) |
| `AGENT_MAX_SECONDS` | The time after which no new turn starts (600) |
| `AGENT_BROWSERS` | The browsers to try, in order |

The agent uses whichever model `config.py` sets for the app, so a larger one needs no other change.

## 🔍 The code in brief

Three short pieces, shortened from `browser_agent/`.

**🧩 The choice of action** (`agent.py`). The model must reply in JSON, and the schema allows only the actions in the
list. In ReAct mode a short thought comes first, so it can guide the action:

```python
fields = {"action": {"type": "string", "enum": actions}}                   # only these actions are allowed
if mode == "react":
    fields = {"thought": {"type": "string", "maxLength": 120}, **fields}   # the thought comes first
reply = llm.chat_json(messages, {"type": "object", "properties": fields, "required": list(fields)})
thought, action = reply.get("thought", ""), reply["action"]
```

**🔄 The loop** (`agent.py`). Observe, think and act, until `finish` or the turn and time limits:

```python
for turn in range(1, config.AGENT_MAX_TURNS + 1):
    actions = [a for a in page.possible_actions(seen) if a not in useless]   # only actions that make sense now
    order.shuffle(actions)                                                   # a real choice, not "pick the first"
    thought, action = decide(task, describe(seen, task["question"]), actions, mode, seed * 1000 + turn)
    if action == "finish":
        answer = seen["answer"]                                              # copied from the page, never rewritten
        break
    page.do(action, task["question"])                                        # Playwright clicks or types
    after = page.observe()
    useless = set() if after != seen else useless | {action}                # changed nothing: not offered again for now
    seen = after
```

**🏠 The address check** (`page.py`). Every request the browser makes goes through a guard, and only the app's own
address gets through:

```python
def same_app(url):
    here, app = urlsplit(url), urlsplit(config.APP_URL)
    return here.scheme in ("http", "ws") and (here.hostname, here.port) == (app.hostname, app.port)

def _guard(self, route):                   # called for every page, image and script the browser asks for
    if same_app(route.request.url):
        route.continue_()
    else:
        self.blocked.append(route.request.url)
        route.abort()
```

## 📁 Where to find each part in the code

| Part | File |
|---|---|
| The loop, the prompt and the choice of action | `browser_agent/agent.py` |
| Reading the page, clicking, and the address check | `browser_agent/page.py` |
| Start and Stop for the app's tab | `browser_agent/process.py` |
| Command line and evaluation | `run_browser_agent.py` |
| The 12 practice tasks | `data/datasets/browser_tasks.json` |

## 📜 Reference

Shunyu Yao, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, Yuan Cao.
*ReAct: Synergizing Reasoning and Acting in Language Models*. [arXiv:2210.03629](https://arxiv.org/abs/2210.03629).

How this agent fits with the rest of the app is in [DETAILS.md](DETAILS.md).

The code, prompt and tasks here were written for this app. The browser is controlled with
[Playwright for Python](https://github.com/microsoft/playwright-python) (Apache 2.0).
