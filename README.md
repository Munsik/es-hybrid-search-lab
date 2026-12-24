**English** · [한국어](README.ko.md)

# es-hybrid-search-lab

Demos and Jupyter labs for lexical, vector and hybrid search on Elasticsearch 9.x.

In most RAG and search projects, the hard decisions are about retrieval: how to chunk, how to weight text against vectors and whether to rerank. These decisions are easier to discuss with the same query and the result lists side by side. This repository holds the material I use for that.

| Folder | What it is | Start here if you want to |
|---|---|---|
| [`search-demo/`](search-demo/) | Web app (React and Express) that compares three search methods on one screen, with an Agent Builder chat panel and APM tracing | Show or tune hybrid search |
| [`vector_demo/`](vector_demo/) | Two notebooks that index Korean news in the 8.x way and the 9.x way and compare them | See what `semantic_text`, BBQ and ACORN-1 change |
| [`hands_on/`](hands_on/) | Two longer notebooks on HNSW, chunking, quantization, hybrid search and RAG | Learn vector search step by step |

The notebooks and the sample data are in Korean. The web app switches between Korean and English.

[Engineering Notes](https://munsik.github.io/engineering-notes/en/) · [Designing the retrieval layer](https://munsik.github.io/engineering-notes/en/search/06-retrieval-layer/) · [Workshops](https://munsik.github.io/engineering-notes/en/workshops/#search-lab)

## What you need

- Elasticsearch and Kibana 9.3 or later on Elastic Cloud Hosted, with Elastic Inference Service for the Jina embedding and reranking models
- `search-demo`: Node.js 24 LTS (20.19 or later in 20.x, or 22.12 or later, also works)
- Notebooks: Python 3.11

Use a separate deployment for demos. Indexing and searching call the embedding and reranking models, which is billed.

## `search-demo`

Type a query once and compare **Lexical (BM25)**, **Vector (`semantic_text`)** and **Hybrid (`FORK`, `FUSE` and `RERANK` in ES|QL)**. You can change weights, fusion and reranking, grade the results and benchmark settings against a set of queries.

```bash
cd search-demo
cp .env.example .env      # fill in ES_CLOUD_ID and ES_API_KEY
./start.sh                # installs packages, then starts the backend and the UI
```

Before the first search, create the rerank endpoint and load the sample data. The [search-demo guide](search-demo/README.md) covers both, along with the demo script and the benchmark.

## `vector_demo`

Korean news headlines from KLUE (`klue/ynat`) are indexed twice, so you can compare both designs on the same data.

| Notebook | What it does |
|---|---|
| [`1_setup_data.ipynb`](vector_demo/1_setup_data.ipynb) | Creates the inference endpoints and both indices, then loads the data. One percent of the documents get `access_level: premium` for the filter test |
| [`2_live_demo.ipynb`](vector_demo/2_live_demo.ipynb) | Stored vectors, chunks and documents, BBQ memory use, filtered search with ACORN-1, retrievers with reranking, and ES\|QL `FORK` and `FUSE` |

- **8.x design:** `dense_vector` in `float32`, filled by an ingest pipeline.
- **9.x design:** `semantic_text` with `bfloat16` vectors and a BBQ HNSW index, rescored with the original vectors.

## `hands_on`

| Notebook | Contents |
|---|---|
| [`Vector_Search_Deep_Dive_Hands_On_PoC.ipynb`](hands_on/Vector_Search_Deep_Dive_Hands_On_PoC.ipynb) | Concepts first, in seven parts: limits of BM25, HNSW and ACORN, inference endpoints, chunking, BBQ and DiskBBQ, hybrid search, RAG |
| [`vector-search-deepdive-handson.ipynb`](hands_on/vector-search-deepdive-handson.ipynb) | Short sections you can pick from. The core track takes about 40 minutes and the whole notebook about two hours |

The second notebook has four tracks.

| Track | Sections | Topics |
|---|---|---|
| Core | 1-4, 7, 9, 11 | Endpoints, `semantic_text`, semantic query, RRF, reranking, three-stage pipeline |
| Advanced | 5-6, 8, 10, 12-13 | `dense_vector`, `_explain`, linear retriever, `min_score`, filters, ACORN-1 |
| Expert | 14-18 | Multi-field hybrid, BBQ size, swapping models with an alias, ES\|QL, endpoint checks |
| Applied | 20 | IT support search |

## Run the notebooks

Open the repository in Codespaces or a Dev Container with the [vector_demo configuration](.devcontainer/vector_demo/devcontainer.json), or install the packages yourself.

```bash
pip install -r vector_demo/requirements.txt
jupyter notebook
```

| Notebook | Connection |
|---|---|
| `Vector_Search_Deep_Dive_Hands_On_PoC.ipynb` | `ES_CLOUD_ID`, `ES_API_KEY` |
| The other three | `ES_URL`, `ES_USER`, `ES_PASSWORD`, or type them when asked |

The notebooks delete and recreate their own lab indices.

## Tests

CI runs all four notebooks from start to end on Elasticsearch 9.6.0, with a [stand-in for the inference service](tests/notebooks/). It also runs the `search-demo` tests on Node.js 22, 24 and 26 and checks the `FUSE` queries on Elasticsearch 9.6.0. Search quality with the real models is not part of CI.

## License

[MIT](LICENSE)
