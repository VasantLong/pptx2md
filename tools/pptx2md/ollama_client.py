#!/usr/bin/env python3
"""本地 Ollama 文本模型调用（stdlib only，http.client）：qwen3:8b 走 /api/chat + think:false。

单实例 Ollama：qwen3:8b 并发 2 路在 8GB 显存卡上会卡死（请求挂起），调用方保持单路。
"""
from __future__ import annotations

import http.client
import json
import time
from urllib.parse import urlsplit

OLLAMA_URL = 'http://127.0.0.1:11434'
TEXT_MODEL = 'qwen3:8b'


def chat(messages: list[dict], *, model: str = TEXT_MODEL, url: str = OLLAMA_URL,
         num_ctx: int = 8192, num_predict: int = 900, temperature: float = 0.1,
         timeout: int = 600, force_json: bool = False) -> str:
    """Ollama /api/chat（think:false）；失败重试一次后抛 RuntimeError。"""
    if not url.startswith(('http://', 'https://')):
        raise ValueError(f'OLLAMA_URL 只允许 http(s) 协议：{url}')
    parts = urlsplit(url.rstrip('/') + '/api/chat')
    payload: dict = {
        'model': model, 'messages': messages, 'stream': False, 'think': False,
        'options': {'temperature': temperature, 'num_ctx': num_ctx, 'num_predict': num_predict},
        'keep_alive': '10m',
    }
    if force_json:
        payload['format'] = 'json'
    body = json.dumps(payload).encode()
    conn_cls = http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection
    last_err: Exception | None = None
    for _attempt in range(2):
        conn = None
        try:
            conn = conn_cls(parts.hostname or '127.0.0.1', parts.port, timeout=timeout)
            conn.request('POST', parts.path, body=body,
                         headers={'Content-Type': 'application/json'})
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status != 200:
                last_err = RuntimeError(f'HTTP {resp.status}: {raw[:200]!r}')
            else:
                out = json.loads(raw)
                content = ((out.get('message') or {}).get('content') or '').strip()
                if content:
                    return content
                last_err = RuntimeError(f'empty response done_reason={out.get("done_reason")}')
        except (OSError, ValueError, http.client.HTTPException) as e:
            last_err = e
        finally:
            if conn is not None:
                conn.close()
        if _attempt == 0:
            time.sleep(2)
    raise RuntimeError(f'qwen chat failed: {type(last_err).__name__}: {last_err}')
