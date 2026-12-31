# 🧭 How the Travel Guide Assistant Works

This page shows each part of the app with a screenshot and a short piece of its code: the three ways of answering a
question, the evaluation, the MCP server and the browser agent. All of it runs on a laptop CPU, with a 135M-parameter answer model and a 35 MB embedding model. The 10 city guides were written for this app and turned into PDFs by `setup/1_generate_pdfs.py`, from the
text in `setup/city_content.py`. Facts and prices in the guides are approximate and may change. Places and businesses are named only to describe them, with no connection to or endorsement of this app. For
setup steps, see the [README](README.md).

## 🧱 From a language model to an agent

Each part of the app builds on the one before it:

- 💬 **LLM:** a language model that reads text and writes a reply. Here it is SmolLM2 with 135M parameters.
- 🔢 **Embeddings:** a second model turns any text into a list of numbers, so texts with similar meaning get similar
  numbers. This is how the app finds the passages that match a question.
- 🔎 **RAG:** the embeddings find the guide passages closest to the question, and the LLM answers from them, so the
  answer rests on the guides and not on the model's memory.
- 🤖 **Agentic RAG:** instead of one fixed path, an agent chooses where to search, checks what it found and searches
  again if needed, before the LLM answers.
- 🧑‍💻 **ReAct agent:** the LLM uses the app itself. In each turn it reads the page, writes a short thought, picks one
  action such as typing a question or clicking Ask, and sees the result, until the task is done. See
  [BROWSER_AGENT.md](BROWSER_AGENT.md).

Both models are used as published, with no training here: every part of the app runs inference on a laptop CPU.

## 🔎 RAG

RAG (retrieval-augmented generation) looks up the relevant text first and then lets the model answer from it.

- 📄 **Preparation:** the 10 guides are split into chunks of 800 characters, with 150 characters shared between
  neighboring chunks so no sentence is lost at a border. Each chunk is turned into a list of numbers (an embedding)
  and stored in ChromaDB.
- 🔍 **Search:** the question is turned into numbers the same way, and the 3 chunks with the closest numbers are
  fetched.
- 💬 **Answer:** the model receives the question together with those 3 chunks and answers from them.

The three steps in `rag/basic_rag.py`, shortened:

```python
question_vector = llm.embed([question])[0]                                     # 1. the question as numbers
found = collection.query(query_embeddings=[question_vector], n_results=3)      #    the 3 closest chunks
prompt = PROMPT_TEMPLATE.format(context="\n\n".join(chunks), question=question) # 2. chunks + question in one prompt
answer = llm.chat(prompt)                                                      # 3. the model answers from them
```

The prompt tells the model to answer "using only the travel guide text below", which keeps the answer tied to the
guides.

The tab shows the answer, the chunks that were found and the exact prompt sent to the model, so every step can be
checked.

![The RAG tab: the question about the Burj Khalifa, the answer and the three chunks found in ChromaDB](images/details_rag.png)

*The RAG tab answers "How tall is the Burj Khalifa?" correctly, 828 meters, in 2.9 seconds on a laptop CPU. The best-matching chunk, from page 2 of the Dubai guide, has a similarity of 0.715.*

## 🕸️ GraphRAG

GraphRAG first turns the guides into a knowledge graph: the places, people and events in them, how they are
connected, and groups of closely connected items (communities), each with a short written summary.

- 📍 **Local search** starts from the items named in the question and follows their connections, which suits
  questions about one city.
- 🌍 **Global search** reads the community summaries, which suits questions that need facts from several guides.

The choice between the two in `rag/graph_rag.py`, shortened:

```python
if method == "global":
    response, context = asyncio.run(api.global_search(..., query=question))   # reads the community summaries
else:
    response, context = asyncio.run(api.local_search(..., query=question))    # follows the items named in the question
```

The graph itself is built once, by `setup/3_build_graphrag.py`. With the 135M-parameter model it uses the "fast"
method: language rules find the items and links in each chunk, and the language model writes the community summaries.

The tab also draws the part of the graph around the question, and lists the graph data the answer used.

![The GraphRAG tab with local search: the question about the Tower of London, the answer and the knowledge graph around the Tower](images/details_graphrag.png)

*Local search answers "Who founded the Tower of London?" correctly, William the Conqueror, in 23.9 seconds. The graph shows the Tower linked to the Conqueror, the Crown Jewels, Tower Bridge and other London places.*

## 🤖 Agentic RAG

Agentic RAG gives the decisions to an agent, built with LangGraph. It has two search tools: the RAG chunk search and
the GraphRAG knowledge graph.

- 🧭 **Route:** it picks the tool that suits the question.
- ⚖️ **Grade:** it checks whether the results are relevant to the question.
- 🔁 **Retry:** when they are not, it switches to the other tool, once.
- 💬 **Answer:** it writes the answer from the relevant results.

The route and grade steps use clear rules and embedding similarity, which keeps each decision reliable and fast with
a compact model.

### 🔗 LangGraph in brief

LangGraph is a Python library for building an agent as a graph:

- **Nodes** are the steps. Each one is a plain Python function.
- **Edges** are the arrows that say which step runs next. A conditional edge asks a small function where to go.
- **State** is one shared dictionary. Every node reads it and returns only the fields it changes, and LangGraph merges
  them in.

The state and one node in `rag/agentic_rag.py`, shortened:

```python
class AgentState(TypedDict):                 # the shared state
    question: str
    tool: str                                # "vector" or "graph"
    texts: list                              # what the search found
    relevance: float
    attempts: int
    answer: str
    steps: Annotated[list, operator.add]     # each node adds its line to the trace, instead of replacing it

def grade(state):                            # a node: read the state, return only what changed
    score = cosine_relevance(state["question"], state["texts"])
    return {"relevance": score, "steps": [f"Grade: similarity {score:.2f}"]}
```

The graph is declared once, then compiled and run:

```python
g = StateGraph(AgentState)
g.add_node("route", route)                   # the same for retrieve, grade, switch_tool and generate
g.set_entry_point("route")
g.add_edge("route", "retrieve")
g.add_edge("retrieve", "grade")
g.add_conditional_edges("grade", after_grade, {"generate": "generate", "switch_tool": "switch_tool"})
g.add_edge("switch_tool", "retrieve")

def after_grade(state):        # relevant enough, or tried twice already: answer. Otherwise: try the other tool
    if state["relevance"] >= 0.6 or state["attempts"] >= 2:
        return "generate"
    return "switch_tool"

agent = g.compile()
state = agent.invoke({"question": "What currency is used in Tokyo?", "steps": []})
print(state["answer"])
```

The same graph as a picture:

<p align="center"><img src="images/agentic_rag_graph.svg" width="860" alt="The Agentic RAG graph: START, route, retrieve, grade, then generate and END when the similarity is 0.6 or more or after two tries. Below 0.6, switch_tool picks the other search and goes back to retrieve. All steps share one state: question, tool, texts, relevance, attempts, answer and steps."></p>

*Each box is a node and each arrow an edge. The loop through `switch_tool` runs at most once, so every question ends
with an answer.*

The tab shows the answer and a step-by-step trace of the agent's choices.

![The Agentic RAG tab: the agent's flow diagram, the question about the Eiffel Tower, the answer and the agent's trace](images/details_agentic.png)

*The agent answers "For the World's Fair of which year was the Eiffel Tower built?" correctly, 1889, in 2.6 seconds. The trace shows each decision: vector search for a specific fact, a similarity of 0.67 graded as relevant, then the answer.*

## ✅ Evaluation

The evaluation runs 13 "golden" questions, each with a known correct answer, through all three approaches. An
answer gets 👍 when it contains at least half of the expected keywords. The score in `rag/evaluation.py`:

```python
def keyword_score(answer, keywords):
    found = [k for k in keywords if k.lower() in answer.lower()]
    return len(found) / len(keywords)          # 0.5 or more counts as 👍
```

The tab then compares the approaches by
average score, number of 👍 answers and time per answer, and breaks the scores down by question type.

![The Evaluation tab after a full run: the results for each approach, a bar chart of the average scores and the scores by question type](images/details_evaluation.png)

*A full evaluation run on a laptop CPU, fully offline. GraphRAG leads overall and also handles questions that combine facts from several guides. RAG and Agentic RAG answer each question in under 4 seconds.*

The answer model has only 135M parameters, which is what lets the whole app run offline on a laptop. Most missed answers come from its size, not from retrieval, and a larger model can be used with the same retrieval (see [Using a bigger model](README.md#-using-a-bigger-model)).

## 🔌 MCP server

`mcp_tools/mcp_server.py` makes the guides and all three approaches available as tools through the Model Context
Protocol (MCP), an open standard that lets AI applications call outside tools.

![The MCP server: the MCP tab or any MCP-capable application talks to mcp_client.py, which exchanges JSON messages with mcp_server.py over standard input and output. The server offers 5 read-only tools: list_guides, search_guides, ask_rag, ask_graphrag and ask_agentic_rag. One call: the client starts the server, lists the tools, calls one by name with its inputs, and the result comes back as JSON](images/mcp_server.svg)

### 🧩 MCP in brief

- 🗂️ **Server:** a program that offers tools. Each tool has a name, a description and a description of its inputs.
- 📞 **Connecting:** an MCP-capable application starts or reaches the server, asks for the list of tools, then calls a
  tool by name with its inputs and gets the result back.
- ✉️ **Messages:** both sides exchange JSON messages. Here they travel over the server's standard input and output, so
  no network port is opened.

Because the format is shared, one server works with any MCP-capable application. The 5 tools here are `list_guides`,
`search_guides`, `ask_rag`, `ask_graphrag` and `ask_agentic_rag`, and all of them only read.

A tool in `mcp_tools/mcp_server.py`, shortened:

```python
server = MCPServer(name="travel-guide-assistant", instructions="Answers questions about 10 city travel guides ...")

@server.tool(annotations=READ_ONLY)                    # marks the tool as one that changes nothing
def list_guides() -> list[dict[str, str]]:
    """List the 10 city travel guides (PDF, 5 pages each) that the other tools search."""
    return [{"city": pdf.stem.removesuffix("_Travel_Guide").replace("_", " "), "file": pdf.name}
            for pdf in sorted(config.PDF_DIR.glob("*.pdf"))]

server.run("stdio")                                    # serve over standard input and output
```

The function's docstring becomes the tool's description, and its type hints become the description of its inputs, so
an application knows what each tool does and what to send.

The other side, in `mcp_tools/mcp_client.py`, shortened:

```python
async with Client(SERVER) as connection:               # starts mcp_server.py and connects to it
    tools = (await connection.list_tools()).tools      # the 5 tools with their descriptions
    result = await connection.call_tool("list_guides", {})
```

The 🔌 MCP tab works this way: it lists the 5 tools, builds a form from each tool's input description, and shows the
result together with the exact request that was sent.

![The MCP tab: the server's 5 tools, the list_guides tool called and its JSON result](images/details_mcp.png)

*The MCP tab connects to the server, lists its 5 tools and calls `list_guides`, which returns the 10 guides in 7.9 seconds, including starting the server.*

## 🧑‍💻 Browser agent

The last part lets the language model use the app by itself. A task names a tab and a question. In each turn the agent
reads the page, writes a short thought and picks one action from a short list of the actions that make sense at that
moment, such as opening a tab, typing the question or clicking **Ask**. Playwright carries the action out in a browser
that can open only this app. When an answer is on the page, the agent finishes and copies it.

It completed all 36 test runs with the right answer, each in the shortest path of 4 turns. The loop, the guided
choices, the safety limits, the results and short pieces of its code are in [BROWSER_AGENT.md](BROWSER_AGENT.md).

## 📖 Glossary

| Term | Meaning |
|---|---|
| **LLM** | A language model: it reads text and writes a reply |
| **Embedding** | A list of numbers that stands for the meaning of a text, so similar texts get similar numbers |
| **Chunk** | A short piece of a guide, here 800 characters, stored and searched on its own |
| **Vector database** | A store that finds the embeddings closest to a given one. Here it is ChromaDB |
| **Cosine similarity** | How closely two embeddings point the same way, from 0 (unrelated) to 1 (the same meaning) |
| **Knowledge graph** | The places, people and events in the guides, joined by how they are linked |
| **Community** | A group of closely linked items in the knowledge graph, with a short written summary |
| **Agent** | A program in which a model chooses the next step instead of following one fixed path |
| **Node, edge, state** | In LangGraph: a step, an arrow to the next step, and the shared data the steps read and update |
| **MCP** | Model Context Protocol, a shared format for offering tools to AI applications |
| **ReAct** | "Reason + Act": in each turn the model writes a thought, then picks an action |
| **JSON schema** | A description of the allowed shape of a JSON reply, used here to limit the agent to the listed actions |

## 📜 References

The files included from Microsoft GraphRAG, and the models and libraries the app uses, are listed in [REFERENCES.md](REFERENCES.md).
