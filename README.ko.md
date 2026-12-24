[English](README.md) · **한국어**

# es-hybrid-search-lab

Elasticsearch 9.x에서 lexical, vector, hybrid 검색을 비교해 보는 데모와 Jupyter 실습입니다.

RAG나 검색 프로젝트에서 어려운 결정은 대부분 retrieval에 있습니다. chunking은 어떻게 할지, text와 vector의 가중치는 얼마로 둘지, reranking을 할지 정해야 합니다. 같은 쿼리의 결과를 나란히 놓고 보면 이런 이야기를 하기가 쉬워집니다. 그때 쓰는 자료를 모았습니다.

| 폴더 | 내용 | 이럴 때 보세요 |
|---|---|---|
| [`search-demo/`](search-demo/README.ko.md) | 세 가지 검색 방식을 한 화면에서 비교하는 웹 앱(React, Express). Agent Builder 채팅과 APM tracing 포함 | hybrid 검색을 시연하거나 튜닝할 때 |
| [`vector_demo/`](vector_demo/) | 한국어 뉴스를 8.x 방식과 9.x 방식으로 색인해 비교하는 노트북 두 개 | `semantic_text`, BBQ, ACORN-1로 무엇이 달라지는지 볼 때 |
| [`hands_on/`](hands_on/) | HNSW, chunking, quantization, hybrid 검색, RAG를 다루는 긴 노트북 두 개 | vector 검색을 차근차근 배울 때 |

노트북과 샘플 데이터는 한국어입니다. 웹 앱은 한국어와 영어를 바꿔 가며 볼 수 있습니다.

[Engineering Notes](https://munsik.github.io/engineering-notes/) · [RAG 검색 계층 설계](https://munsik.github.io/engineering-notes/search/06-retrieval-layer/) · [워크숍](https://munsik.github.io/engineering-notes/workshops/#search-lab)

## 준비할 것

- Elastic Cloud Hosted의 Elasticsearch와 Kibana 9.3 이상. Jina embedding과 reranking 모델은 Elastic Inference Service로 씁니다.
- `search-demo`: Node.js 24 LTS. 20.x는 20.19 이상, 그 밖에는 22.12 이상이면 됩니다.
- 노트북: Python 3.11

데모용 deployment를 따로 쓰세요. 색인과 검색을 할 때 embedding과 reranking 모델을 호출하므로 비용이 발생합니다.

## `search-demo`

쿼리를 한 번 입력하면 **Lexical(BM25)**, **Vector(`semantic_text`)**, **Hybrid(ES|QL의 `FORK`, `FUSE`, `RERANK`)** 결과를 비교할 수 있습니다. 가중치와 결합 방식, reranking을 바꿔 보고, 결과에 점수를 매기고, 쿼리 여러 개로 설정을 벤치마크할 수도 있습니다.

```bash
cd search-demo
cp .env.example .env      # ES_CLOUD_ID와 ES_API_KEY를 채웁니다
./start.sh                # 패키지를 설치하고 백엔드와 화면을 띄웁니다
```

처음 검색하기 전에 rerank endpoint를 만들고 샘플 데이터를 넣어야 합니다. 방법과 데모 순서, 벤치마크는 [search-demo 안내](search-demo/README.ko.md)에 있습니다.

## `vector_demo`

KLUE의 한국어 뉴스 제목(`klue/ynat`)을 두 가지 구조로 색인해 같은 데이터로 비교합니다.

| 노트북 | 하는 일 |
|---|---|
| [`1_setup_data.ipynb`](vector_demo/1_setup_data.ipynb) | inference endpoint와 인덱스 두 개를 만들고 데이터를 넣습니다. 필터 실험용으로 문서의 1%에 `access_level: premium`을 붙입니다 |
| [`2_live_demo.ipynb`](vector_demo/2_live_demo.ipynb) | 저장된 vector, chunk와 문서의 관계, BBQ의 메모리 사용량, ACORN-1 필터 검색, retriever와 reranking, ES\|QL `FORK`와 `FUSE` |

- **8.x 구조:** `float32` `dense_vector`를 ingest pipeline으로 채웁니다.
- **9.x 구조:** `semantic_text`에 `bfloat16` vector와 BBQ HNSW 인덱스를 쓰고, 원본 vector로 다시 점수를 계산합니다.

## `hands_on`

| 노트북 | 내용 |
|---|---|
| [`Vector_Search_Deep_Dive_Hands_On_PoC.ipynb`](hands_on/Vector_Search_Deep_Dive_Hands_On_PoC.ipynb) | 개념부터 설명하는 7개 파트. BM25의 한계, HNSW와 ACORN, inference endpoint, chunking, BBQ와 DiskBBQ, hybrid 검색, RAG |
| [`vector-search-deepdive-handson.ipynb`](hands_on/vector-search-deepdive-handson.ipynb) | 필요한 부분만 골라 할 수 있는 짧은 섹션. Core는 약 40분, 전체는 약 2시간 |

두 번째 노트북은 네 가지 트랙으로 나뉩니다.

| 트랙 | 섹션 | 주제 |
|---|---|---|
| Core | 1~4, 7, 9, 11 | endpoint, `semantic_text`, semantic query, RRF, reranking, 3단계 파이프라인 |
| Advanced | 5~6, 8, 10, 12~13 | `dense_vector`, `_explain`, linear retriever, `min_score`, 필터, ACORN-1 |
| Expert | 14~18 | 여러 필드를 쓰는 hybrid 검색, BBQ 크기, alias로 모델 교체, ES\|QL, endpoint 점검 |
| Applied | 20 | IT 지원 검색 |

## 노트북 실행하기

[vector_demo 설정](.devcontainer/vector_demo/devcontainer.json)으로 Codespaces나 Dev Container를 열거나, 패키지를 직접 설치합니다.

```bash
pip install -r vector_demo/requirements.txt
jupyter notebook
```

| 노트북 | 접속 정보 |
|---|---|
| `Vector_Search_Deep_Dive_Hands_On_PoC.ipynb` | `ES_CLOUD_ID`, `ES_API_KEY` |
| 나머지 세 개 | `ES_URL`, `ES_USER`, `ES_PASSWORD`. 없으면 실행할 때 입력합니다 |

노트북은 자기 실습 인덱스를 지우고 다시 만듭니다.

## 테스트

CI에서 노트북 네 개를 Elasticsearch 9.6.0에서 처음부터 끝까지 실행합니다. 이때 inference service는 [테스트용 서버](tests/notebooks/)로 대신합니다. `search-demo` 테스트는 Node.js 22, 24, 26에서 실행하고 `FUSE` 쿼리는 Elasticsearch 9.6.0에서 확인합니다. 실제 모델의 검색 품질은 CI에서 확인하지 않습니다.

## 라이선스

[MIT](LICENSE)
