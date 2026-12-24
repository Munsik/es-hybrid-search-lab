**English** · [한국어](README.ko.md)

# search-demo

A web app that runs the same query as **Lexical (BM25)**, **Vector (`semantic_text`)** and **Hybrid (`FORK`, `FUSE`, `RERANK`)** and shows the results side by side. It also has a chat panel backed by Agent Builder and sends traces to Elastic APM.

The sample data is a made-up company help desk and wiki, mostly in Korean with some English. [Back to all labs](../README.md)

- [Set up](#set-up)
- [Give a 15-minute demo](#give-a-15-minute-demo)
- [How each search works](#how-each-search-works)
- [Tune hybrid search](#tune-hybrid-search)
- [Benchmark](#benchmark)
- [Chat, APM and search events](#chat-apm-and-search-events)
- [Troubleshooting](#troubleshooting)

```
Browser (React, :5173)
   │  HTTP with a traceparent header
   ▼
Express API (:3000)
   ├── POST /api/search            Elasticsearch
   ├── POST /api/chat              Kibana Agent Builder
   ├── POST /api/analytics/event   search and click events
   └── GET  /api/health
```

## Set up

You need Node.js 24 LTS and an Elastic Cloud Hosted deployment on 9.3 or later. Use a separate deployment for the demo.

### 1. Create the rerank endpoint

Run this in Kibana **Dev Tools**. It connects the Jina reranker on Elastic Inference Service, so no ML node is needed.

```http
PUT _inference/rerank/my-jina-reranker
{
  "service": "elastic",
  "service_settings": {
    "model_id": "jina-reranker-v2-base-multilingual"
  }
}
```

ES|QL `RERANK` sends about 10 rows per request. The v2 model scores each document by itself, so the order holds across requests. The v3 models compare documents within one request, and [their scores can't be compared across requests](https://www.elastic.co/docs/reference/query-languages/esql/commands/rerank).

Embeddings use the built-in endpoint `.jina-embeddings-v5-text-small`. Check that it exists with `GET _inference/text_embedding/.jina-embeddings-v5-text-small`.

### 2. Fill in `.env`

```bash
cd search-demo
cp .env.example .env
```

Only `ES_CLOUD_ID` and `ES_API_KEY` are required. The key needs `read` on `enterprise-knowledge` and the cluster privilege `monitor`. Variables that start with `VITE_` are sent to the browser, so never put a secret in them.

### 3. Load the sample data

Use a key that can create the index and write to it.

```bash
cd backend && npm ci
export ES_SEED_API_KEY=...                      # falls back to ES_API_KEY
node seed-data.js --dry-run --count=1000        # shows the cluster and the plan, writes nothing
node seed-data.js --count=1000
```

Embedding runs while the documents are indexed, and it is billed. Without `--count` the script writes 100,000 documents. If the index already exists, the script stops. Use `--append` to add documents, or `--force` to delete the index and build it again. `--force` asks you to type the cluster UUID and index name first. Both options work only on an index created by this script.

### 4. Start

```bash
cd ..
./start.sh       # or ./start.sh backend, ./start.sh frontend
```

Open <http://localhost:5173>. The first run also installs the packages. If something fails, check <http://localhost:3000/api/health> and the files in `.logs/`. Stop with `./stop.sh`.

Both servers accept connections from this computer only. To change that for the backend, set `BIND_HOST`, but note that the API has no login.

## Give a 15-minute demo

Before you start, load the data and check that the titles in the [sample queries](frontend/public/benchmark.ko.json) exist in the index. A small random sample can miss some of them.

1. **0-5 min, compare the methods.** Choose **English** at the top and select **3-way comparison**. Search for a VPN login problem. Point out which titles all three methods found and which only one did.
2. **5-10 min, change the fusion.** Open the Hybrid settings and turn reranking off. Switch between RRF, which combines ranks, and Linear, which combines normalized scores. Then turn reranking on and show what moved. Reranking can't bring back a document that no branch found.
3. **10-15 min, measure it.** Open **Benchmark**, run the sample queries and compare nDCG with p95 on the scatter plot. Open one query that got worse and explain why.

**Present** hides the settings and the chat. Press Esc to go back. Queries and results stay on screen, so use sample data only.

| Query to try | What to look for |
|---|---|
| 비밀번호가 만료되어 로그인이 안 돼요 (My password expired and I can't log in) | Exact words in the title help Lexical |
| 계정 보안을 강화하고 싶어요 (I want to make my account more secure) | Vector finds MFA and password policy pages that don't share the words |
| 신입사원이 첫날 해야 할 일 목록 (First-day checklist for new employees) | Hybrid combines both. Compare it with reranking on and off |

## How each search works

The body text is indexed twice: `content` as `semantic_text` for Vector, and `content_text` as `text` for BM25. All three methods search the same text. The code is in [`backend/src/search.js`](backend/src/search.js).

**Lexical** is a `multi_match` query on `title^2` and `content_text` with `fuzziness: AUTO` and highlighting.

**Vector** is a `match` query on `content`. Elasticsearch creates the query embedding.

**Hybrid** is one ES|QL request. With the default settings it looks like this.

```esql
FROM enterprise-knowledge METADATA _id, _index, _score
| FORK
    (WHERE MATCH(title, ?q) | SORT _score DESC | LIMIT 100)
    (WHERE MATCH(content_text, ?q) | SORT _score DESC | LIMIT 100)
    (WHERE MATCH(content, ?q) | SORT _score DESC | LIMIT 100)
| FUSE
| SORT _score DESC
| LIMIT 50
| RERANK ?q ON content_text WITH {"inference_id": "my-jina-reranker"}
| SORT _score DESC
| LIMIT 50
| KEEP _id, _score, title, content_text, category, department, author, status, created_at
```

1. [`FORK`](https://www.elastic.co/docs/reference/query-languages/esql/commands/fork) searches title, body and vectors, up to 100 rows each.
2. [`FUSE`](https://www.elastic.co/docs/reference/query-languages/esql/commands/fuse) merges the three lists with RRF. A document that several branches rank high comes out on top.
3. [`RERANK`](https://www.elastic.co/docs/reference/query-languages/esql/commands/rerank) scores the top 50 again by reading the query and each document together.

Documents with the same title are shown once. Lexical and Vector use `collapse`, and Hybrid removes duplicates after the query. Category counts are shown for Lexical and Vector, and highlighting for Lexical only.

## Tune hybrid search

Open **Hybrid settings** in Hybrid or 3-way mode. The same options work on `POST /api/search`.

| Option | Values | Default |
|---|---|---|
| `fusion` | `rrf` or `linear` (min-max normalized) | `rrf` |
| `weights` | Title, body and semantic weight, 0.1 to 5 each | `[1, 1, 1]` |
| `rankConstant` | 1 to 100, RRF only | 60 |
| `branchCandidates` | 20, 50, 100 or 200 rows per branch | 100 |
| `rerankCandidates` | 10, 20, 50 or 100 rows after fusion | 50 |
| `rerank` | `true` or `false` | `true` |
| `size` | 1 to 100 | 10 |

```json
{"query": "온보딩", "searchType": "hybrid", "fusion": "linear", "weights": [0.5, 1, 2], "rerank": false}
```

The first run becomes the baseline (A), and the next run of the same query is B. Grade every document in both lists from 0 to 2 to get nDCG@10 (top 5 in 3-way mode). The grades cover only the documents that were found, so this is not recall for the whole index. **Save JSON** keeps the query, settings, ES|QL, document IDs and grades. Reloading the page clears them.

## Benchmark

The **Benchmark** screen runs a set of queries through BM25, Vector, default RRF and your Hybrid settings, and reports nDCG, MRR, Recall, p50 and p95. **Hybrid auto-tuning** tries six or seven combinations of weights and candidate counts, and suggests the one with the best nDCG within your p95 limit.

The same runs are available from the command line. Without `--run`, nothing is sent and you only see the plan.

```bash
cd backend
node benchmark.mjs                                        # plan for four methods
node benchmark.mjs --sweep --semantic-unit 1 --rerank-unit 0.01
```

| Five sample queries, one repeat | Searches | With embeddings | Rows to rerank, at most |
|---|---:|---:|---:|
| Four methods | 20 | 15 | 250 |
| Auto-tuning | 30 | 30 | 1,050 |

`--semantic-unit` and `--rerank-unit` are your own unit prices. With the values above, `plannedCost` is 30 × 1 + 1,050 × 0.01 = 40.5. Actual billing depends on tokens.

These commands send real queries through the local backend.

```bash
node benchmark.mjs --run > baseline.json
node benchmark.mjs --run --sweep --repeat 2 --p95 900 > sweep.json
```

`--repeat` accepts 1, 2, 3 or 5. The exit code is 1 when a request fails, or when no setting has a score above zero within the p95 limit.

**Your own queries.** Use the [sample file](frontend/public/benchmark.ko.json) as a template and pass it with `--suite` or **Import JSON**. It holds 1 to 50 queries with 1 to 100 relevant titles each. Grade 2 is a direct answer and 1 is partly relevant. Titles must match the index exactly.

**Reading the numbers.** If two documents of grade 2 are relevant and only one is found, at rank 2, Recall@10 is 0.5, MRR is 0.5 and nDCG@10 is about 0.387. With five measurements, p95 is simply the slowest one. Check the chosen settings again with queries you did not use for tuning.

## Chat, APM and search events

All of these are optional. APM stays off while its variables are empty.

| Feature | Setup |
|---|---|
| Chat | Create an Agent Builder agent with the ID `search-demo` and a tool that searches `enterprise-knowledge`. `KIBANA_URL` is read from the Cloud ID if empty. `KIBANA_CHAT_API_KEY` falls back to `ES_API_KEY` |
| Backend traces | `APM_SERVER_URL`, `APM_SECRET_TOKEN` |
| Browser traces | `VITE_APM_SERVER_URL`. Allow `http://localhost:5173` as a RUM origin in the APM integration |
| Search events | Written to monthly `rws-search-events-*` indices with `ES_ANALYTICS_API_KEY`, or `ES_API_KEY` if empty |

In Kibana APM, open the `search-demo-backend` service to compare response times by search type and to see the exact query under the transaction's custom metadata. The buttons in the header raise sample browser errors for the `search-demo-frontend` service.

The search event key needs `view_index_metadata`, `create_index` and `create_doc` on `rws-search-events-*`. To avoid `create_index`, have an administrator install [the template](backend/analytics-template.json) with `PUT /_index_template/rws-search-events?create=true`, then set `ANALYTICS_TEMPLATE_READY=true`. The key then needs `auto_configure` and `create_doc`. If an event can't be written, for example with the read-only key above, the app shows a warning and search still works.

Queries are stored in APM and in the search events, so use sample queries.

## Troubleshooting

| Problem | What to check |
|---|---|
| `/api/health` returns an error | `ES_CLOUD_ID`, `ES_API_KEY` and `.logs/backend.log` |
| BM25 works but Hybrid fails | The `my-jina-reranker` endpoint exists and the key can use it. Turn reranking off to see which step fails |
| Benchmark scores are all zero | The titles in the query file exist in the index, spelled the same |
| Chat says `KIBANA_URL` is not set | Set it in `.env` |
| No browser traces | `VITE_APM_SERVER_URL` is in `search-demo/.env`, and the RUM origin is allowed |
| `start.sh` stops at the Node.js check | Install Node.js 24 LTS |

## Development

```bash
(cd backend && npm run dev)       # restarts on change
(cd frontend && npm run dev)      # in a second terminal
(cd backend && node --test *.test.js)
(cd frontend && npm run lint && npm run build)
```

| Path | Role |
|---|---|
| `backend/src/index.js` | Express API |
| `backend/src/search.js` | Queries for the three methods |
| `backend/src/analytics.js` | Search events |
| `backend/src/stream.js` | Agent Builder streaming |
| `backend/seed-data.js` | Sample data |
| `backend/benchmark.mjs` | Command-line benchmark |
| `backend/instrument.mjs` | Starts the APM agent before the app |
| `frontend/src/pages/SearchPage.jsx` | Search screen |
| `frontend/src/HybridLab.jsx`, `BenchmarkPanel.jsx` | Hybrid settings and Benchmark |
