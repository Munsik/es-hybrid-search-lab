"""노트북을 실제 Elasticsearch에서 처음부터 끝까지 실행하고, 실패한 셀이 있으면 1로 끝난다.

    ES_URL=http://127.0.0.1:9200 python tests/notebooks/run.py [노트북 ...]

EIS 모델 대신 fake_inference.py를 쓰므로 API 키가 필요 없다. 실습 인덱스를 지우고 다시 만드니 전용 클러스터에서 실행한다.
"""
import contextlib
import io
import json
import os
import random
import sys
import time
import types
from pathlib import Path

from elasticsearch import Elasticsearch

sys.path.insert(0, str(Path(__file__).parent))
import fake_inference

ROOT = Path(__file__).resolve().parents[2]
NOTEBOOKS = [
    "hands_on/Vector_Search_Deep_Dive_Hands_On_PoC.ipynb",
    "hands_on/vector-search-deepdive-handson.ipynb",
    "vector_demo/1_setup_data.ipynb",
    "vector_demo/2_live_demo.ipynb",
]
# 실행 환경에 맞춰 바꾸는 부분: 접속 방법, EIS 기본 endpoint 이름, 색인 건수
REPLACE = {
    "Elasticsearch(cloud_id=ES_CLOUD_ID, api_key=ES_API_KEY)":
        "Elasticsearch(os.environ['ES_URL'], basic_auth=(os.environ['ES_USER'], os.environ['ES_PASSWORD']), request_timeout=60)",
    ".jina-embeddings-v5-text-small": "my-jina-embedding",
    ".jina-reranker-v2-base-multilingual": "my-jina-reranker",
    "NUM_QDOCS = 50000": "NUM_QDOCS = 3000",
}
ENDPOINTS = {
    "text_embedding": ["my-jina-embedding", "jina-v5-for-poc"],
    "rerank": ["my-jina-reranker", "jina-reranker-v2-poc"],
}


def create_endpoints(es, url):
    services = {
        "text_embedding": {"service": "openai", "service_settings": {
            "api_key": "unused", "model_id": "fake", "url": f"{url}/embeddings",
            "similarity": "dot_product", "dimensions": fake_inference.DIMS}},
        "rerank": {"service": "custom", "service_settings": {
            "secret_parameters": {}, "url": f"{url}/rerank", "headers": {"Content-Type": "application/json"},
            "request": '{"query":${query},"documents":${input}}',
            "response": {"json_parser": {"relevance_score": "$.results[*].relevance_score",
                                         "reranked_index": "$.results[*].index"}}}},
    }
    for task, names in ENDPOINTS.items():
        for name in names:
            with contextlib.suppress(Exception):
                es.inference.delete(inference_id=name, force=True)
            es.inference.put(task_type=task, inference_id=name, body=services[task])


def fake_datasets():
    """KLUE를 내려받지 않도록 datasets 모듈을 짧은 가상 뉴스 제목으로 바꾼다."""
    rng = random.Random(7)
    nouns = "인공지능 머신러닝 반도체 코스피 프로야구 국회 날씨 여행 전시회 기술 로봇 환율 월드컵 스마트폰".split()
    endings = ["동향", "발표", "투자 확대", "시장 전망", "개막", "협상 타결", "신제품 공개", "기술 경쟁"]
    rows = [{"title": f"{rng.choice(nouns)} {rng.choice(nouns)} {rng.choice(endings)} {i}", "label": rng.randrange(7)}
            for i in range(500)]
    module = types.ModuleType("datasets")
    module.load_dataset = lambda *args, **kwargs: rows
    module.utils = types.SimpleNamespace(logging=types.SimpleNamespace(set_verbosity_error=lambda: None))
    sys.modules["datasets"] = module


def run(path):
    cells = json.loads((ROOT / path).read_text(encoding="utf-8"))["cells"]
    scope, failed, started = {"__name__": "__main__"}, 0, time.time()
    for number, cell in enumerate(cells):
        if cell["cell_type"] != "code":
            continue
        source = "".join("\n" if line.startswith(("!", "%")) else line for line in cell["source"])  # !pip 같은 셸 명령 제외
        for old, new in REPLACE.items():
            source = source.replace(old, new)
        output, error = io.StringIO(), None
        try:
            with contextlib.redirect_stdout(output):
                exec(compile(source, f"{path}[{number}]", "exec"), scope)
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
        # 예외를 잡아 메시지만 출력하는 셀도 실패로 본다
        error = error or next((line for line in output.getvalue().splitlines() if "❌" in line), None)
        if error:
            failed += 1
            print(f"  FAIL cell {number}: {error[:600]}")
    print(f"{'FAIL' if failed else 'ok  '} {path} ({time.time() - started:.0f}s)", flush=True)
    return failed


def main():
    os.environ.setdefault("ES_USER", "elastic")
    os.environ.setdefault("ES_PASSWORD", "unused")
    os.environ.update(ES_CLOUD_ID="unused", ES_API_KEY="unused")
    es = Elasticsearch(os.environ["ES_URL"], basic_auth=(os.environ["ES_USER"], os.environ["ES_PASSWORD"]))
    url = fake_inference.start()
    fake_datasets()
    failed = 0
    for path in sys.argv[1:] or NOTEBOOKS:
        create_endpoints(es, url)
        failed += run(path)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
