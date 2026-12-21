"""
agent.py - the reasoning half of the agent: a ReAct loop (reason + act).

Each turn has three parts:
    Observation - what the page shows now            (read by page.py)
    Thought     - one short sentence about what to do (written by the LLM)
    Action      - one of the actions possible now     (chosen by the LLM, carried out by page.py)
The result of the action becomes the next observation, until the LLM chooses "finish".

The method is described in "ReAct: Synergizing Reasoning and Acting in Language Models"
(Yao et al., https://arxiv.org/abs/2210.03629). The code and the prompt here were written for this project.

Guided choices: the model gets the list of actions that are possible at that moment, and a JSON schema makes sure that
it picks one of them. This makes even a 135M-parameter model a dependable agent: see the results in BROWSER_AGENT.md.
"""
import json
import random
import time

import config
from browser_agent.page import AppPage
from rag import llm

MODES = {
    "react": "a thought, then an action",
    "act": "an action without a thought",
    "random": "a random action from the same list, without the LLM (for comparison)",
}

SYSTEM = "You control a travel app, one action at a time."

# One worked example, shown to the model as an earlier conversation. It uses a tab and a question that are not in any
# task, so it shows how to work without giving an answer away. Each line: page, thought, action.
EXAMPLE_TASK = {"tab": "Compare All", "question": "What is the main square of Venice?"}
EXAMPLE = [
    ({"tab": "Overview", "question": None, "answer": None},
     "The Compare All tab is not open yet, so I open it.", "open the Compare All tab"),
    ({"tab": "Compare All", "question": "another one", "answer": None},
     "The Compare All tab is open and the box has the wrong question, so I type the question.", "type the question"),
    ({"tab": "Compare All", "question": EXAMPLE_TASK["question"], "answer": None},
     "The Compare All tab is open and the box has the right question, so I click Ask.", "click Ask"),
    ({"tab": "Compare All", "question": EXAMPLE_TASK["question"], "answer": "...",
      "answered": EXAMPLE_TASK["question"]},
     "The Compare All tab is open and the answer is shown for the right question, so I finish.", "finish"),
]


def describe(seen, question):
    """The observation in a few plain words, for the prompt and for the trace."""
    def whose(text):
        return "right question" if text.strip() == question else "wrong question"

    box = "none" if seen["question"] is None else whose(seen["question"])
    answer = f"shown for the {whose(seen['answered'])}" if seen["answer"] else "none"
    return f"Open tab: {seen['tab']}. Question box: {box}. Answer: {answer}."


def build_messages(task, page_text, with_thought):
    """The prompt: a short instruction, the worked example, then the real task and page.

    The model is told which tab to use, but not the text of the question: the page description already says whether the
    question is the right one. This keeps the thoughts on the page.
    """
    def ask(a_task, text):
        return {"role": "user", "content": f"Task: On the {a_task['tab']} tab, ask the right question.\n{text}"}

    messages = [{"role": "system", "content": SYSTEM}]
    for seen, thought, action in EXAMPLE:
        reply = {"thought": thought, "action": action} if with_thought else {"action": action}
        messages += [ask(EXAMPLE_TASK, describe(seen, EXAMPLE_TASK["question"])),
                     {"role": "assistant", "content": json.dumps(reply)}]
    return messages + [ask(task, page_text)]


def decide(task, page_text, actions, mode, seed):
    """Choose the next step. Returns (thought, action)."""
    if mode == "random":
        return "", random.Random(seed).choice(actions)
    fields = {"action": {"type": "string", "enum": actions}}                     # only these actions are allowed
    if mode == "react":
        fields = {"thought": {"type": "string", "maxLength": 120}, **fields}     # thought first, so it can guide the action
    reply = llm.chat_json(build_messages(task, page_text, mode == "react"),
                          {"type": "object", "properties": fields, "required": list(fields)}, seed=seed)
    return " ".join(reply.get("thought", "").split()), reply["action"]


def run(task, mode="react", seed=0, show=False, shots=None):
    """Do one task. Yields one dictionary per turn, then a last one with the result."""
    order = random.Random(seed)                      # shuffles the list, so "always pick the first" cannot work
    useless, start = set(), time.time()             # useless: actions that changed nothing on this page
    with AppPage(show=show) as page:
        seen = page.observe()
        for turn in range(1, config.AGENT_MAX_TURNS + 1):
            if time.time() - start > config.AGENT_MAX_SECONDS:
                break
            page_text = describe(seen, task["question"])
            actions = [a for a in page.possible_actions(seen) if a not in useless]
            order.shuffle(actions)
            thought, action = decide(task, page_text, actions, mode, seed * 1000 + turn)
            event = {"turn": turn, "page": page_text, "options": actions, "thought": thought, "action": action}
            if action == "finish":
                yield {**event, "note": "", "shot": _shot(page, shots, turn)}
                tab, asked = page.asked
                right = tab == task["tab"] and asked.strip() == task["question"]
                answer = seen["answer"]              # copied from the page, never rewritten by the model
                words = task.get("keywords")         # only the tasks in the list have an expected answer
                yield {"end": "finished", "completed": right, "tab": tab, "asked": asked, "answer": answer,
                       "correct": right and all(k.lower() in answer.lower() for k in words) if words else None,
                       "turns": turn, "seconds": round(time.time() - start, 1), "blocked": len(page.blocked)}
                return
            page.do(action, task["question"])
            after = page.observe()
            changed = after != seen
            useless = set() if changed else useless | {action}   # do not offer it again until the page changes
            yield {**event, "note": "" if changed else "Nothing changed, so this action is not offered again for now.",
                   "shot": _shot(page, shots, turn)}
            seen = after
        yield {"end": "stopped", "completed": False, "correct": False, "answer": None, "turns": turn,
               "seconds": round(time.time() - start, 1), "blocked": len(page.blocked),
               "tab": None, "asked": None}


def _shot(page, folder, turn):
    if not folder:
        return None
    path = folder / f"turn_{turn:02d}.png"
    page.screenshot(path)
    return str(path)
