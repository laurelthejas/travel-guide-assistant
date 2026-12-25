# 🧭 How the Travel Guide Assistant Works

This page shows each part of the app with a screenshot: the three ways of answering a question, the evaluation and
the MCP server. All of it runs on a laptop CPU, with a 135M-parameter answer model and a 35 MB embedding model. For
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

## 🔎 RAG

RAG (retrieval-augmented generation) looks up the relevant text first and then lets the model answer from it.

- 📄 **Preparation:** the 10 guides are split into chunks of 800 characters, with 150 characters shared between
  neighboring chunks so no sentence is lost at a border. Each chunk is turned into a list of numbers (an embedding)
  and stored in ChromaDB.
- 🔍 **Search:** the question is turned into numbers the same way, and the 3 chunks with the closest numbers are
  fetched.
- 💬 **Answer:** the model receives the question together with those 3 chunks and answers from them.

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

The tab shows the answer and a step-by-step trace of the agent's choices.

![The Agentic RAG tab: the agent's flow diagram, the question about the Eiffel Tower, the answer and the agent's trace](images/details_agentic.png)

*The agent answers "For the World's Fair of which year was the Eiffel Tower built?" correctly, 1889, in 2.6 seconds. The trace shows each decision: vector search for a specific fact, a similarity of 0.67 graded as relevant, then the answer.*

## ✅ Evaluation

The evaluation runs 13 "golden" questions, each with a known correct answer, through all three approaches. An
answer gets 👍 when it contains at least half of the expected keywords. The tab then compares the approaches by
average score, number of 👍 answers and time per answer, and breaks the scores down by question type.

![The Evaluation tab after a full run: the results for each approach, a bar chart of the average scores and the scores by question type](images/details_evaluation.png)

*A full evaluation run on a laptop CPU, fully offline. GraphRAG leads overall and also handles questions that combine facts from several guides. RAG and Agentic RAG answer each question in under 4 seconds.*

The answer model has only 135M parameters, which is what lets the whole app run offline on a laptop. Most missed answers come from its size, not from retrieval, and a larger model can be used with the same retrieval (see [Using a bigger model](README.md#using-a-bigger-model)).

## 🔌 MCP server

`mcp_tools/mcp_server.py` makes the guides and all three approaches available as tools through the Model Context
Protocol, an open standard that lets AI applications call outside tools. Any MCP-capable application can connect to
it. The 🔌 MCP tab is such a client: it lists the 5 tools, builds a form from each tool's input description, and shows
the result together with the exact request that was sent.

![The MCP tab: the server's 5 tools, the list_guides tool called and its JSON result](images/details_mcp.png)

*The MCP tab connects to the server, lists its 5 tools and calls `list_guides`, which returns the 10 guides in 7.9 seconds, including starting the server.*
