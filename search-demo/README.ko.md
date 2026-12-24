[English](README.md) · **한국어**

# search-demo

같은 쿼리를 **Lexical**(BM25), **Vector**(`semantic_text`), **Hybrid**(`FORK`, `FUSE`, `RERANK`)로 실행하고 결과를 나란히 보여 주는 웹 앱입니다. Agent Builder로 동작하는 채팅 패널이 있고, 요청 과정은 Elastic APM에서 trace로 볼 수 있습니다.

샘플 데이터는 가상의 사내 헬프데스크와 위키 문서입니다. 대부분 한국어이고 영어가 조금 섞여 있습니다. [전체 실습 보기](../README.ko.md)

- [설치](#설치)
- [15분 데모 순서](#15분-데모-순서)
- [검색 방식별 동작](#검색-방식별-동작)
- [Hybrid 검색 튜닝](#hybrid-검색-튜닝)
- [벤치마크](#벤치마크)
- [채팅, APM, 검색 이벤트](#채팅-apm-검색-이벤트)
- [문제 해결](#문제-해결)

```
Browser (React, :5173)
   │  HTTP + traceparent 헤더
   ▼
Express API (:3000)
   ├── POST /api/search            Elasticsearch
   ├── POST /api/chat              Kibana Agent Builder
   ├── POST /api/analytics/event   검색과 클릭 이벤트
   └── GET  /api/health
```

## 설치

Node.js 24 LTS와 Elastic Cloud Hosted 9.3 이상이 필요합니다. 데모용 deployment를 따로 쓰세요.

### 1. rerank endpoint 만들기

Kibana **Dev Tools**에서 실행합니다. Elastic Inference Service의 Jina reranker를 연결하므로 ML 노드는 필요 없습니다.

```http
PUT _inference/rerank/my-jina-reranker
{
  "service": "elastic",
  "service_settings": {
    "model_id": "jina-reranker-v2-base-multilingual"
  }
}
```

ES|QL `RERANK`는 후보를 약 10건씩 나눠 보냅니다. v2 모델은 문서마다 따로 점수를 매기므로 나눠 보내도 순위가 유지됩니다. v3 모델은 한 요청 안의 문서끼리 비교하기 때문에 [요청이 다르면 점수를 비교할 수 없습니다](https://www.elastic.co/docs/reference/query-languages/esql/commands/rerank).

embedding은 기본으로 제공되는 `.jina-embeddings-v5-text-small` endpoint를 씁니다. `GET _inference/text_embedding/.jina-embeddings-v5-text-small`로 있는지 확인하세요.

### 2. `.env` 채우기

```bash
cd search-demo
cp .env.example .env
```

`ES_CLOUD_ID`와 `ES_API_KEY`만 채우면 됩니다. 키에는 `enterprise-knowledge` 인덱스의 `read` 권한과 클러스터 `monitor` 권한이 필요합니다. `VITE_`로 시작하는 변수는 브라우저로 전달되므로 비밀 값을 넣지 마세요.

### 3. 샘플 데이터 넣기

인덱스를 만들고 쓸 수 있는 키를 사용합니다.

```bash
cd backend && npm ci
export ES_SEED_API_KEY=...                      # 없으면 ES_API_KEY를 씁니다
node seed-data.js --dry-run --count=1000        # 클러스터와 작업 내용만 확인하고 쓰지는 않습니다
node seed-data.js --count=1000
```

색인하면서 embedding을 만들기 때문에 비용이 발생합니다. `--count`를 빼면 문서 10만 건을 넣습니다. 인덱스가 이미 있으면 멈춥니다. 문서를 더 넣으려면 `--append`, 인덱스를 지우고 새로 만들려면 `--force`를 쓰세요. `--force`는 클러스터 UUID와 인덱스 이름을 입력해야 진행됩니다. 두 옵션 모두 이 스크립트가 만든 인덱스에서만 동작합니다.

### 4. 시작하기

```bash
cd ..
./start.sh       # ./start.sh backend, ./start.sh frontend로 하나만 띄울 수도 있습니다
```

<http://localhost:5173>을 엽니다. 처음 실행하면 패키지도 함께 설치합니다. 문제가 있으면 <http://localhost:3000/api/health>와 `.logs/` 폴더를 확인하세요. 끝낼 때는 `./stop.sh`를 실행합니다.

두 서버 모두 이 컴퓨터에서만 접속할 수 있습니다. 백엔드는 `BIND_HOST`로 바꿀 수 있지만 API에 로그인 기능이 없으니 주의하세요.

## 15분 데모 순서

데이터를 넣고, [예제 쿼리](frontend/public/benchmark.ko.json)의 정답 제목이 인덱스에 있는지 먼저 확인하세요. 문서를 적게 넣으면 일부가 빠질 수 있습니다.

1. **0~5분, 검색 방식 비교.** **3-way 비교**를 선택하고 VPN 로그인 문제를 검색합니다. 세 방식이 모두 찾은 제목과 한 방식만 찾은 제목을 짚어 줍니다.
2. **5~10분, 결합 방식 변경.** **하이브리드 실험실**에서 설정을 열고 재정렬을 끕니다. 순위를 합치는 RRF와 정규화한 점수를 합치는 Linear를 바꿔 봅니다. 그다음 재정렬을 켜고 무엇이 움직였는지 봅니다. 어느 쪽에서도 찾지 못한 문서는 재정렬로 살릴 수 없습니다.
3. **10~15분, 측정.** **일괄 벤치마크**에서 예제 쿼리를 실행하고 산점도에서 nDCG와 p95를 비교합니다. 결과가 나빠진 쿼리 하나를 열어 이유를 설명합니다.

**발표 모드**를 켜면 설정과 채팅이 숨겨집니다. Esc를 누르면 돌아옵니다. 쿼리와 결과는 화면에 그대로 보이니 샘플 데이터만 쓰세요.

| 써 볼 쿼리 | 볼 것 |
|---|---|
| 비밀번호가 만료되어 로그인이 안 돼요 | 제목에 같은 단어가 있어 Lexical이 유리합니다 |
| 계정 보안을 강화하고 싶어요 | 같은 단어가 없어도 Vector가 MFA와 비밀번호 정책 문서를 찾습니다 |
| 신입사원이 첫날 해야 할 일 목록 | Hybrid가 두 결과를 합칩니다. 재정렬을 켜고 끄면서 비교해 보세요 |

## 검색 방식별 동작

본문은 두 번 색인합니다. `content`는 Vector용 `semantic_text`, `content_text`는 BM25용 `text`입니다. 그래서 세 방식이 같은 본문을 검색합니다. 코드는 [`backend/src/search.js`](backend/src/search.js)에 있습니다.

**Lexical**은 `title^2`와 `content_text`에 `multi_match` 쿼리를 실행합니다. `fuzziness: AUTO`와 highlight를 씁니다.

**Vector**는 `content`에 `match` 쿼리를 실행합니다. 쿼리의 embedding은 Elasticsearch가 만듭니다.

**Hybrid**는 ES|QL 요청 하나입니다. 기본 설정에서는 이렇게 실행됩니다.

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

1. [`FORK`](https://www.elastic.co/docs/reference/query-languages/esql/commands/fork)가 제목, 본문, vector를 각각 100건까지 검색합니다.
2. [`FUSE`](https://www.elastic.co/docs/reference/query-languages/esql/commands/fuse)가 세 목록을 RRF로 합칩니다. 여러 검색에서 순위가 높은 문서가 위로 올라옵니다.
3. [`RERANK`](https://www.elastic.co/docs/reference/query-languages/esql/commands/rerank)가 상위 50건의 점수를 다시 매깁니다. 쿼리와 문서를 함께 읽고 판단합니다.

제목이 같은 문서는 하나만 보여 줍니다. Lexical과 Vector는 `collapse`를 쓰고, Hybrid는 쿼리가 끝난 뒤 중복을 뺍니다. 카테고리 집계는 Lexical과 Vector에서, highlight는 Lexical에서만 나옵니다.

## Hybrid 검색 튜닝

Hybrid나 3-way 비교에서 **하이브리드 실험실**을 여세요. `POST /api/search`에서도 같은 옵션을 쓸 수 있습니다.

| 옵션 | 값 | 기본값 |
|---|---|---|
| `fusion` | `rrf` 또는 `linear`(min-max 정규화) | `rrf` |
| `weights` | 제목, 본문, 의미 검색 가중치. 각각 0.1~5 | `[1, 1, 1]` |
| `rankConstant` | 1~100, RRF에서만 사용 | 60 |
| `branchCandidates` | 검색마다 가져올 문서 수. 20, 50, 100, 200 | 100 |
| `rerankCandidates` | 합친 뒤 남길 문서 수. 10, 20, 50, 100 | 50 |
| `rerank` | `true` 또는 `false` | `true` |
| `size` | 1~100 | 10 |

```json
{"query": "온보딩", "searchType": "hybrid", "fusion": "linear", "weights": [0.5, 1, 2], "rerank": false}
```

첫 실행이 기준(A)이고, 같은 쿼리를 다시 실행한 결과가 B입니다. 두 목록에 나온 문서에 모두 0~2점을 주면 nDCG@10이 나옵니다. 3-way 비교에서는 상위 5건으로 계산합니다. 화면에 나온 문서만 평가한 값이라 인덱스 전체의 recall은 아닙니다. **JSON 저장**을 누르면 쿼리, 설정, ES|QL, 문서 ID, 점수가 저장됩니다. 새로고침하면 기록이 사라집니다.

## 벤치마크

**일괄 벤치마크**는 쿼리 여러 개를 BM25, Vector, 기본 RRF, 현재 Hybrid 설정으로 실행하고 nDCG, MRR, Recall, p50, p95를 보여 줍니다. **Hybrid 자동 탐색**은 가중치와 후보 수 조합을 6~7개 실행한 뒤, 지정한 p95 안에서 nDCG가 가장 높은 설정을 추천합니다.

명령줄에서도 실행할 수 있습니다. `--run`이 없으면 요청을 보내지 않고 계획만 보여 줍니다.

```bash
cd backend
node benchmark.mjs                                        # 네 가지 방식의 실행 계획
node benchmark.mjs --sweep --semantic-unit 1 --rerank-unit 0.01
```

| 예제 쿼리 5개, 1회 | 검색 | embedding 사용 | rerank 문서 수(최대) |
|---|---:|---:|---:|
| 네 가지 방식 비교 | 20 | 15 | 250 |
| 자동 탐색 | 30 | 30 | 1,050 |

`--semantic-unit`과 `--rerank-unit`에는 직접 정한 단가를 넣습니다. 위 값이면 `plannedCost`는 30 × 1 + 1,050 × 0.01 = 40.5입니다. 실제 요금은 토큰 수에 따라 달라집니다.

아래 명령은 로컬 백엔드를 거쳐 실제 쿼리를 보냅니다.

```bash
node benchmark.mjs --run > baseline.json
node benchmark.mjs --run --sweep --repeat 2 --p95 900 > sweep.json
```

`--repeat`에는 1, 2, 3, 5를 쓸 수 있습니다. 실패한 요청이 있거나 p95 제한 안에서 0점보다 높은 설정이 없으면 종료 코드가 1입니다.

**내 쿼리로 평가하기.** [예제 파일](frontend/public/benchmark.ko.json) 형식에 맞춰 만들고 `--suite`나 **JSON 불러오기**로 넣습니다. 쿼리는 1~50개, 쿼리마다 정답 제목은 1~100개입니다. 직접 관련된 문서는 2점, 일부만 관련된 문서는 1점입니다. 제목은 인덱스와 정확히 같아야 합니다.

**숫자 읽기.** 2점짜리 정답이 두 개인데 하나만 2위에서 찾았다면 Recall@10은 0.5, MRR은 0.5, nDCG@10은 약 0.387입니다. 측정이 다섯 번뿐이면 p95는 가장 느린 값과 같습니다. 고른 설정은 튜닝에 쓰지 않은 쿼리로 다시 확인하세요.

## 채팅, APM, 검색 이벤트

모두 선택 사항입니다. APM 변수를 비워 두면 trace를 보내지 않습니다.

| 기능 | 설정 |
|---|---|
| 채팅 | Agent Builder에서 ID가 `search-demo`인 agent를 만들고 `enterprise-knowledge`를 검색하는 tool을 연결합니다. `KIBANA_URL`을 비우면 Cloud ID에서 찾습니다. `KIBANA_CHAT_API_KEY`가 없으면 `ES_API_KEY`를 씁니다 |
| 백엔드 trace | `APM_SERVER_URL`, `APM_SECRET_TOKEN` |
| 브라우저 trace | `VITE_APM_SERVER_URL`. APM integration의 RUM 허용 origin에 `http://localhost:5173`을 추가합니다 |
| 검색 이벤트 | 월별 `rws-search-events-*` 인덱스에 씁니다. `ES_ANALYTICS_API_KEY`가 없으면 `ES_API_KEY`를 씁니다 |

Kibana APM에서 `search-demo-backend` 서비스를 열면 검색 방식별 응답 시간을 비교할 수 있습니다. 실행한 쿼리는 transaction의 custom metadata에 있습니다. 화면 위쪽 버튼을 누르면 `search-demo-frontend` 서비스에 예제 브라우저 오류를 보냅니다.

검색 이벤트 키에는 `rws-search-events-*`의 `view_index_metadata`, `create_index`, `create_doc` 권한이 필요합니다. `create_index`를 주지 않으려면 관리자가 `PUT /_index_template/rws-search-events?create=true`로 [템플릿](backend/analytics-template.json)을 설치하고 `ANALYTICS_TEMPLATE_READY=true`로 바꾸세요. 그러면 `auto_configure`와 `create_doc`만 있으면 됩니다. 위의 읽기 전용 키처럼 이벤트를 쓸 수 없으면 화면에 경고가 나오고 검색은 그대로 됩니다.

APM과 검색 이벤트에는 쿼리가 저장되므로 샘플 쿼리를 쓰세요.

## 문제 해결

| 증상 | 확인할 것 |
|---|---|
| `/api/health`가 오류를 반환함 | `ES_CLOUD_ID`, `ES_API_KEY`, `.logs/backend.log` |
| BM25는 되는데 Hybrid가 실패함 | `my-jina-reranker` endpoint가 있고 키로 쓸 수 있는지 확인하세요. 재정렬을 끄면 어느 단계가 문제인지 알 수 있습니다 |
| 벤치마크 점수가 모두 0 | 쿼리 파일의 정답 제목이 인덱스에 똑같이 있는지 확인하세요 |
| 채팅에 `KIBANA_URL`이 없다고 나옴 | `.env`에 직접 넣으세요 |
| 브라우저 trace가 없음 | `search-demo/.env`의 `VITE_APM_SERVER_URL`과 RUM 허용 origin을 확인하세요 |
| `start.sh`가 Node.js 확인에서 멈춤 | Node.js 24 LTS를 설치하세요 |

## 개발

```bash
(cd backend && npm run dev)       # 파일을 바꾸면 다시 시작합니다
(cd frontend && npm run dev)      # 다른 터미널에서 실행합니다
(cd backend && node --test *.test.js)
(cd frontend && npm run lint && npm run build)
```

| 경로 | 역할 |
|---|---|
| `backend/src/index.js` | Express API |
| `backend/src/search.js` | 세 가지 검색 방식의 쿼리 |
| `backend/src/analytics.js` | 검색 이벤트 |
| `backend/src/stream.js` | Agent Builder 스트리밍 |
| `backend/seed-data.js` | 샘플 데이터 |
| `backend/benchmark.mjs` | 명령줄 벤치마크 |
| `backend/instrument.mjs` | 앱보다 먼저 APM agent를 시작 |
| `frontend/src/pages/SearchPage.jsx` | 검색 화면 |
| `frontend/src/HybridLab.jsx`, `BenchmarkPanel.jsx` | 하이브리드 실험실, 일괄 벤치마크 |
