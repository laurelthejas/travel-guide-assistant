# 🧭 Travel Guide Assistant: RAG vs GraphRAG vs Agentic RAG

An app that answers questions about **10 city travel guides (PDF, 5 pages each)** with RAG, GraphRAG and Agentic RAG,
so the three can be compared side by side. Everything runs **locally on a normal laptop CPU**, with no dependency on the cloud.

| Approach | How it finds knowledge | Built with |
|---|---|---|
| 🔎 **RAG** | Splits the guides into chunks, embeds them, and fetches the chunks most similar to the question | ChromaDB |
| 🕸️ **GraphRAG** | Builds a knowledge graph (entities, relationships, communities) and answers from the graph | Microsoft GraphRAG |
| 🤖 **Agentic RAG** | An agent picks a search tool, grades the results, and retries with the other tool if they are not good enough | LangGraph |

The same three approaches are also available to other AI applications through an [MCP server](#-mcp-server), and a
[browser agent](#-browser-agent) can use the app by itself.

![How a question is answered: it comes from the app, an MCP client or the browser agent, goes to RAG, GraphRAG or Agentic RAG, and a 135M language model on this computer writes the answer with its sources.](images/travel_flow.svg)

> 🪟 Built and tested on Windows 11, so the `.bat` launchers and setup commands below are for Windows. On macOS or Linux the Python code should work as is, started with `python llm/llm_server.py` and then `streamlit run app.py`.

## 🖥️ What the app shows

| Tab | What it shows |
|---|---|
| 📘 **Overview** | How each approach works (with diagrams) and the system status |
| 📄 **Documents** | Download and preview the 10 PDFs |
| 🔎 **RAG** | The answer, the retrieved chunks, the exact prompt sent to the model, and 👍/👎 feedback |
| 🕸️ **GraphRAG** | Local or global search, a picture of the knowledge-graph neighborhood, the graph data used, and 👍/👎 |
| 🤖 **Agentic RAG** | The answer and a step-by-step trace of the agent's decisions, plus 👍/👎 |
| ⚖️ **Compare All** | One question, all three approaches side by side |
| ✅ **Evaluation** | Runs 13 "golden" questions through all three approaches, scores them, and summarizes user feedback |
| 🔌 **MCP** | Connects to the app's MCP server, lists its tools, builds a form from each tool's input schema, and shows the result and the JSON-RPC request |
| 🧑‍💻 **Browser Agent** | An agent that opens this app in a browser and does a task by itself, shown turn by turn with its thought, action and a screenshot |

📖 [DETAILS.md](DETAILS.md) explains RAG, GraphRAG, Agentic RAG, the evaluation and the MCP server, with a screenshot of each.

💡 Every question box has a **Sample questions** dropdown: pick one of 9 questions, or type a new one as before. Each
sample was tested several times and answered correctly by all three approaches (GraphRAG with local search). They are
listed in `data/datasets/sample_questions.json`.

## 🧠 The models

| Role | Model | License | Size |
|---|---|---|---|
| Answers (LLM) | [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) | Apache 2.0 | about 138 MB |
| Embeddings | [BAAI bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | MIT | about 35 MB |

Both run in [llama.cpp](https://github.com/ggml-org/llama.cpp) (via `llama-cpp-python`), which serves both
through a local chat and embeddings API on `http://127.0.0.1:8000/v1`.

> The answer model is deliberately compact (135M parameters), so the whole system runs offline on a laptop CPU
> and keeps its answers short. The comparison therefore shows clearly how much each retrieval approach adds. To use a bigger model, see [Using a bigger model](#-using-a-bigger-model).

## 📊 Expected results

The ✅ Evaluation tab runs 13 questions with known answers through all three approaches. With the 135M-parameter model:

| Approach | Best at | Average time |
|---|---|---|
| 🕸️ GraphRAG | The highest overall score, direct facts, and questions that need facts from several guides | about 27 s |
| 🔎 RAG | Questions that link two places, such as the train between London and Paris, with the fastest answers | about 2.7 s |
| 🤖 Agentic RAG | Direct facts and linked places, with a step-by-step trace of every decision | about 3.8 s |

GraphRAG is the approach that answers the "global" questions, which combine information from several guides, and it
takes about 10 times longer per answer. When an answer misses a detail, it usually comes from the compact answer model rather than the retrieval,
and a bigger model can be used with the same retrieval (see [Using a bigger model](#-using-a-bigger-model)).

## 📥 Setup (first time)

On Windows, in PowerShell:

```powershell
winget install Python.Python.3.11
cd path\to\travel-guide-assistant  # the folder the repo was cloned into
py -3.11 -m venv .venv            # or: & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install "llama-cpp-python[server]==0.3.36" --only-binary=llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
# download the two models (about 173 MB) into models/
.venv\Scripts\python.exe -c "from huggingface_hub import hf_hub_download as d; d('bartowski/SmolLM2-135M-Instruct-GGUF','SmolLM2-135M-Instruct-Q8_0.gguf',local_dir='models'); d('CompendiumLabs/bge-small-en-v1.5-gguf','bge-small-en-v1.5-q8_0.gguf',local_dir='models')"
```

## 🧱 Build the data (one time)

1. Start the model server: double-click **`start_llm_server.bat`** and keep its window open.
2. Run these in order:

```powershell
.venv\Scripts\python.exe setup\1_generate_pdfs.py     # 10 PDFs -> data/pdfs/
.venv\Scripts\python.exe setup\2_build_chroma.py      # chunks + embeddings -> chroma_db/        (about 1 min)
.venv\Scripts\python.exe setup\3_build_graphrag.py    # knowledge graph -> graphrag/output/     (about 10-20 min)
```

If step 3 is interrupted, run it again: finished parts are cached in `graphrag/cache/` and are reused.

## 🚀 Start the app

After the setup, double-click **`start_demo.bat`**. It:

1. checks that the setup is complete,
2. starts the local model server in its own minimized window (or reuses it if it is already running),
3. waits until the model server is ready,
4. starts the app, which opens at **http://localhost:8501** in the browser.

Double-clicking again while the app is running opens it in the browser again.
**To stop:** close the app window and the "model server" window.

## 🔌 MCP server

`mcp_tools/mcp_server.py` makes the travel guides available to any [Model Context Protocol](https://modelcontextprotocol.io)
(MCP) client, such as an IDE or a desktop AI assistant. MCP is an open standard for connecting AI applications to
tools and data. The server offers five read-only tools:

| Tool | What it returns | Time in the 🔌 MCP tab |
|---|---|---|
| `list_guides` | The 10 cities and their PDF files | about 3 s, and about 8 s the first time |
| `search_guides` | The passages most similar to a query (the RAG retriever, without an LLM answer) | about 3 s |
| `ask_rag` | An answer from classic RAG, with the source pages | about 5 s |
| `ask_graphrag` | An answer from GraphRAG, with `local` or `global` search | about 50 s |
| `ask_agentic_rag` | An answer from the agent, with its step-by-step trace | about 35 s |

The times include starting the server, which takes about 25–30 s for the two tools that load Microsoft GraphRAG.

The client starts the server itself and talks to it over stdin/stdout (the stdio transport), so there is no need to
run it by hand: only the model server has to be running. To connect another MCP client, add a server entry like this,
with the path to the app's folder:

```json
{
  "mcpServers": {
    "travel-guide-assistant": {
      "command": "C:/path/to/travel-guide-assistant/.venv/Scripts/python.exe",
      "args": ["C:/path/to/travel-guide-assistant/mcp_tools/mcp_server.py"]
    }
  }
}
```

The file and key names differ between clients, so check the client's documentation. The 🔌 MCP tab shows this entry
with this computer's paths.

## 🌐 Browser agent

The 🧑‍💻 **Browser Agent** tab runs an LLM agent that uses this app the way a person would: it reads the page, writes a short
thought, chooses an action such as opening a tab or clicking **Ask**, and reads the result. This loop is called ReAct
("Reason + Act", [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)).

It uses the same 135M-parameter model as the other tabs, works in Edge or Chrome through Playwright, and stays inside this app: every
other address is blocked. It completed all 36 test runs with the right answer, in 4 turns each.
Random choices from the same lists of actions completed 6 of 36.

How it works, screenshots and full results: **[BROWSER_AGENT.md](BROWSER_AGENT.md)**.

## 📈 Using a bigger model

Answers become fuller with a bigger model, for example **Llama 3.2 3B via [Ollama](https://ollama.com)** (about 3 GB):

1. `ollama pull llama3.2:3b` and `ollama pull bge-m3`
2. In `config.py`, switch the three LLM settings to the Ollama block (it is already there, commented out).
3. Rebuild both indexes (`setup/2_build_chroma.py` and `setup/3_build_graphrag.py`), because the embedding model changed.
   With a bigger model, it is also possible to set `METHOD = "standard"` in `setup/3_build_graphrag.py` (see the notes below).

## 🔧 Troubleshooting

| Situation | What to do |
|---|---|
| The app says "The LLM server is not running" | Start it with `start_demo.bat` (or `start_llm_server.bat`), then refresh the page. |
| "The model server did not answer within 2 minutes" | Look at the "model server" window for the error. Often port 8000 is still used by an old server window: close it and try again. |
| A tab says the index is not built | Run the matching step in [Build the data](#-build-the-data-one-time). |
| The 🔌 MCP tab says "Could not start the MCP server" | Install the packages again with `.venv\Scripts\python.exe -m pip install -r requirements.txt`: the `mcp` package was added later. |
| The 🧑‍💻 Browser Agent tab says "No browser found" | Install Edge or Chrome, or run `.venv\Scripts\python.exe -m playwright install chromium`. |
| "DLL load failed … An Application Control policy has blocked this file" | Windows Smart App Control can block some compiled Python packages. It blocked LanceDB on the development PC, which is why GraphRAG uses the small `rag/numpy_vector_store.py` instead, and it is best to keep it that way. |
| An answer misses a detail | Check the retrieved chunks or graph data. If the right text was found, the retrieval worked, and a [bigger model](#-using-a-bigger-model) gives fuller answers. |
| The first answer is slow | The first requests can be slower while the models load. GraphRAG takes the longest (about 20–30 s per answer). |
| The app should open on another device on the same network | By default the app only listens on this PC (`address = "127.0.0.1"` in `.streamlit/config.toml`). To share it on purpose, change that line to `address = "0.0.0.0"`. Everyone on the network can then use every tab, including the browser agent, so it is best to turn it back afterwards. |

## 📝 Design notes

- **GraphRAG "fast" vs "standard":** with the 135M-parameter model, the build uses `--method fast`. Entities and relationships are found
  with NLP (noun phrases that appear together), and the LLM only writes the community reports. With a bigger LLM, set
  `METHOD = "standard"` in `setup/3_build_graphrag.py` so the LLM extracts the graph itself. A side effect of "fast": names
  can be split, for example "Statue of Liberty" becomes the entities STATUE and LIBERTY.
- **Agent decisions:** a big LLM would normally make the agent's *route* and *grade* decisions. Here they use simple
  rules and embedding similarity, which keeps them fast and consistent with a 135M-parameter model. The LangGraph loop is the same either way.
  The [browser agent](#-browser-agent) lets the model make every decision, by choosing from a short list of valid actions in every turn.
- **`llm/llm_server.py`** contains a short adapter. GraphRAG requests JSON in the newer `json_schema` format, so the adapter
  converts that into llama.cpp's grammar-constrained `json_object`. As a result, even the 135M-parameter model always returns
  valid JSON.
- **GraphRAG's vector store:** GraphRAG normally stores its embeddings in LanceDB, which Smart App Control blocked on
  the development PC. `rag/numpy_vector_store.py` (about 100 lines) keeps the few hundred vectors in parquet files and searches
  them with cosine similarity. It is registered as vector store type `numpy` in `graphrag/settings.yaml`.
- **One MCP server process per call:** the 🔌 MCP tab starts `mcp_tools/mcp_server.py` for every call and closes it afterwards.
  That keeps each call independent and the client code short, at the cost of the start-up time. A client that keeps
  the server running pays that cost only once.
- **Stdout in the MCP server:** with the stdio transport, stdout carries the protocol messages. The MCP library sends
  stray library output to stderr while it serves, and `mcp_tools/mcp_server.py` does the same at exit, where LiteLLM (used by
  GraphRAG) prints a log line.

## 📁 Where to find each part in the code

| Part | File |
|---|---|
| RAG retriever, augmentation and generation | `rag/basic_rag.py` (each part is marked with a `=====` banner) |
| GraphRAG search + a simple graph retriever | `rag/graph_rag.py` |
| Vector store used by GraphRAG | `rag/numpy_vector_store.py` (see [Design notes](#-design-notes)) |
| Agent (route → retrieve → grade → switch_tool → generate) | `rag/agentic_rag.py` |
| Calls to the chat and embedding models | `rag/llm.py` |
| Golden-dataset scoring + 👍/👎 feedback | `rag/evaluation.py`, `data/datasets/golden_dataset.json`, `data/datasets/feedback.csv` |
| The app (9 tabs) | `app.py` |
| MCP server (5 tools) + the client used by the 🔌 MCP tab | `mcp_tools/mcp_server.py`, `mcp_tools/mcp_client.py` |
| Browser agent (ReAct loop, browser control, command line) | `browser_agent/`, `run_browser_agent.py`, `data/datasets/browser_tasks.json` |
| All settings | `config.py` |
| Local model server (+ JSON adapter for GraphRAG) | `llm/llm_server.py`, `llm/llm_server_config.json` |

### Folder map

```
travel-guide-assistant/
├── start_demo.bat            <- start everything (double-click)
├── start_llm_server.bat      <- start only the model server
├── run_app.bat               <- start only the app (model server must already run)
├── app.py, config.py          <- the app and its settings
├── llm/                      <- the local model server and its model list
├── mcp_tools/                <- MCP server + the app's MCP client
├── run_browser_agent.py      <- the browser agent from the command line
├── DETAILS.md                <- how each part works, with screenshots
├── BROWSER_AGENT.md          <- how the browser agent works
├── setup/                    <- the 3 steps of "Build the data" + the text of the 10 travel guides
├── rag/                      <- the three approaches + evaluation
├── browser_agent/            <- the browser agent: ReAct loop, browser control
├── images/                   <- diagrams, and screenshots for DETAILS.md and BROWSER_AGENT.md
├── data/pdfs/                <- the 10 generated PDFs
├── data/datasets/            <- golden_dataset.json, sample_questions.json, browser_tasks.json; feedback.csv + eval_results.csv (written by the app, not in git)
├── models/                   <- the two model files (not in git, about 173 MB)
├── chroma_db/                <- RAG index (built, not in git)
├── graphrag/                 <- GraphRAG settings + prompts; output/ is built, not in git
└── .streamlit/config.toml    <- app settings (no first-run email prompt, no usage statistics)
```

## 📜 License

MIT: see [LICENSE](LICENSE).

Datasets, models and libraries by other authors are acknowledged in [REFERENCES.md](REFERENCES.md).

## 🔗 Related projects

- [📖🖋️ C-Caption Transformer](https://github.com/laurelthejas/c-caption-transformer): a decoder-only transformer built and trained from scratch that writes short C programs from English captions with a plan and an explanation, explains code, answers questions about C and fixes code that does not build.
- [🎨 Diffusion Models: Image Generation and Captioning](https://github.com/laurelthejas/diffusion-models-image-generation-and-captioning): fine-tunes Stable Diffusion for text-to-image and image-to-image, and trains a text-to-image diffusion model from scratch on Fashion-MNIST.
- [🧩 Autoencoders: Feature Extraction, Colorization, Enhancement and Background Removal](https://github.com/laurelthejas/autoencoders-recognize-colorize-enhance-segment): four image autoencoders trained from scratch: three on CIFAR-10, which recognize objects and find similar images, add color to grayscale images, and remove noise and blur, and a fourth that removes the background from images.
- [🎙️ State Space Models for Speech Recognition](https://github.com/laurelthejas/state-space-models-speech-recognition): S4D and Mamba-2-style state space models built and trained from scratch: a keyword spotter for spoken commands, and an open-vocabulary speech recognizer that writes English in pieces of words, with a word list and a language model that keep real words and likely sentences.
