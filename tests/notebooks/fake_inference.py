"""CI용 추론 서버. 글자 n-gram 해시로 embedding과 rerank 점수를 만든다. 모델 품질이 아니라 쿼리 동작을 확인하는 용도다."""
import json
import math
import re
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DIMS = 1024


def tokens(text):
    text = text.lower()
    return re.findall(r"\w+", text) + [text[i:i + 2] for i in range(len(text) - 1)]


def embed(text):
    vector = [0.0] * DIMS
    for token in tokens(text) or ["empty"]:
        h = zlib.crc32(token.encode())
        vector[h % DIMS] += 1 if h & 65536 else -1
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector] if norm else [1 / math.sqrt(DIMS)] * DIMS


def rerank(query, documents):
    wanted = set(tokens(query))
    scores = [len(wanted & set(tokens(d))) / (len(wanted) or 1) for d in documents]
    return sorted(({"index": i, "relevance_score": s} for i, s in enumerate(scores)),
                  key=lambda r: -r["relevance_score"])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path.endswith("/rerank"):
            answer = {"results": rerank(body["query"], body["documents"])}
        else:
            texts = [body["input"]] if isinstance(body["input"], str) else body["input"]
            answer = {"object": "list", "model": "fake", "usage": {"prompt_tokens": 1, "total_tokens": 1},
                      "data": [{"object": "embedding", "index": i, "embedding": embed(t)} for i, t in enumerate(texts)]}
        payload = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def start():
    """임의 포트로 서버를 띄우고 기본 URL을 돌려준다."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"
