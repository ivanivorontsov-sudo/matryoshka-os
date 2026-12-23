# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Нейросеть как в ИванКоде: те же бесплатные провайдеры, ключи и OpenAI-совместимый чат.

Запрос уходит только по явному действию пользователя и только на выбранный адрес.
Своей телеметрии у офиса нет.
"""

import json
import os
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

PROVIDERS = [
    {"id": "webchat", "name": "Веб-чат ИИ (Gemini, DeepSeek, ChatGPT…)", "type": "webchat", "base": "", "model": "", "key": "", "keyless": True},
    {"id": "ollama", "name": "Ollama (локально, без ключа)", "type": "openai", "base": "http://127.0.0.1:11434/v1", "model": "qwen2.5-coder:7b", "key": ""},
    {"id": "deepseek", "name": "DeepSeek API", "type": "openai", "base": "https://api.deepseek.com/v1", "model": "deepseek-chat", "key": ""},
    {"id": "qwen", "name": "Qwen (DashScope)", "type": "openai", "base": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus", "key": ""},
    {"id": "openai", "name": "OpenAI", "type": "openai", "base": "https://api.openai.com/v1", "model": "gpt-4o-mini", "key": ""},
    {"id": "openrouter", "name": "OpenRouter", "type": "openai", "base": "https://openrouter.ai/api/v1", "model": "qwen/qwen-2.5-coder-32b-instruct", "key": ""},
    {"id": "llm7", "name": "LLM7 (бесплатно, без регистрации)", "type": "openai", "base": "https://api.llm7.io/v1", "model": "default", "key": "unused", "keyless": True, "max_tokens": 4000},
    {"id": "pollinations", "name": "Pollinations (бесплатно, без ключа)", "type": "openai", "base": "https://text.pollinations.ai/openai", "model": "openai-fast", "key": "", "keyless": True, "max_prompt": 15000},
    {"id": "gigachat", "name": "GigaChat API (ключ авторизации)", "type": "gigachat", "base": "", "model": "GigaChat", "key": "", "scope": "GIGACHAT_API_PERS"},
]

SITES = [
    {"id": "gemini", "name": "Google Gemini", "url": "https://gemini.google.com/app"},
    {"id": "deepseek", "name": "DeepSeek", "url": "https://chat.deepseek.com/"},
    {"id": "chatgpt", "name": "ChatGPT", "url": "https://chatgpt.com/"},
    {"id": "qwen", "name": "Qwen Chat", "url": "https://chat.qwen.ai/"},
    {"id": "claude", "name": "Claude", "url": "https://claude.ai/new"},
    {"id": "grok", "name": "Grok", "url": "https://grok.com/"},
    {"id": "gigachat", "name": "GigaChat", "url": "https://giga.chat/"},
    {"id": "alice", "name": "Алиса (Яндекс)", "url": "https://alice.yandex.ru/"},
    {"id": "mistral", "name": "Mistral Le Chat", "url": "https://chat.mistral.ai/chat"},
    {"id": "perplexity", "name": "Perplexity", "url": "https://www.perplexity.ai/"},
    {"id": "duckai", "name": "Duck.ai (без входа)", "url": "https://duck.ai/"},
    {"id": "kimi", "name": "Kimi", "url": "https://www.kimi.com/"},
    {"id": "custom", "name": "Свой адрес", "url": ""},
]
CONF = os.path.join(os.path.expanduser("~"), ".config", "matryoshka", "office-ai.json")
USER_AGENT = "MatryoshkaOffice/1.3 (+https://github.com/ivanivorontsov-sudo/matryoshka-os)"
FREE_CHAIN = ("pollinations", "llm7")
PROMPT_BUDGET = 15000
_CTX = {}
_GIGA = {}
_POL_LAST = 0


class Cancelled(RuntimeError):
    pass


def _cancelled(cancel):
    return cancel is not None and cancel.is_set()


def _sleep(seconds, cancel=None):
    end = time.time() + max(0, seconds)
    while time.time() < end:
        if _cancelled(cancel):
            raise Cancelled("запрос отменён")
        time.sleep(min(0.1, end - time.time()))


def probe(prov, timeout=3):
    """Короткая проверка до запроса: ключ, доступность адреса. Текст ошибки или None."""
    if not prov:
        return "Не выбран провайдер нейросети."
    need_key = prov.get("id") in ("openai", "deepseek", "qwen", "openrouter") or prov.get("type") == "gigachat"
    if need_key and not prov.get("key") and not prov.get("keyless"):
        return "Не указан ключ API для «%s». Нажмите «Ключи» или выберите бесплатного провайдера (LLM7, Pollinations) либо локальную Ollama." % (prov.get("name") or prov.get("id"))
    if prov.get("type") == "gigachat":
        host, port, scheme = "ngw.devices.sberbank.ru", 9443, "https"
    else:
        base = (prov.get("base") or "").strip()
        if not base:
            return "Не указан адрес API для «%s»." % (prov.get("name") or prov.get("id"))
        parsed = urlparse(base if "://" in base else "http://" + base)
        host = parsed.hostname
        if not host:
            return "Непонятный адрес API: %s" % base
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        scheme = parsed.scheme or "http"
    if _routed(scheme, host):
        return None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.close()
    except Exception as exc:
        local = host in ("localhost", "127.0.0.1", "::1") or host.startswith("192.168.") or host.startswith("10.")
        if isinstance(exc, (socket.timeout, TimeoutError)) and not local:
            return None
        if prov.get("id") == "ollama":
            return "Локальная модель Ollama не отвечает по адресу %s://%s:%s. Запустите Ollama или выберите другого провайдера." % (scheme, host, port)
        return "Нет связи с «%s» (%s:%s — %s). Проверьте сеть и адрес API." % (prov.get("name") or prov.get("id"), host, port, exc)
    return None


def _urlopen(req, timeout, context, cancel=None):
    if cancel is None:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
            return json.load(resp)
    holder = {"resp": None, "data": None, "err": None, "done": False}

    def work():
        try:
            resp = urllib.request.urlopen(req, timeout=timeout, context=context)
            holder["resp"] = resp
            holder["data"] = json.load(resp)
        except Exception as exc:
            holder["err"] = exc
        finally:
            holder["done"] = True
            resp = holder.get("resp")
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    while not holder["done"]:
        if _cancelled(cancel):
            resp = holder.get("resp")
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass
            raise Cancelled("запрос отменён")
        thread.join(0.15)
    if holder["err"] is not None:
        raise holder["err"]
    return holder["data"]



def _routed(scheme, host):
    if host in ("127.0.0.1", "localhost", "::1"):
        return False
    try:
        found = urllib.request.getproxies()
    except Exception:
        return False
    if not found.get(scheme) and not found.get("all"):
        return False
    try:
        return not urllib.request.proxy_bypass(host)
    except Exception:
        return True


def ca_file():
    for name in ("MATRYOSHKA_CA_FILE", "SSL_CERT_FILE"):
        path = os.environ.get(name)
        if path and os.path.isfile(path):
            return path
    try:
        import certifi
        path = certifi.where()
        if path and os.path.isfile(path):
            return path
    except Exception:
        pass
    return None


def ssl_context():
    if "default" in _CTX:
        return _CTX["default"]
    ctx = ssl.create_default_context()
    extra = ca_file()
    if extra:
        try:
            ctx.load_verify_locations(cafile=extra)
        except Exception:
            pass
    _CTX["default"] = ctx
    return ctx


def explain(exc, prov=None):
    name = (prov or {}).get("name") or (prov or {}).get("id") or "нейросеть"
    text = str(exc)
    reason = getattr(exc, "reason", None)
    low = (text + " " + str(reason or "")).lower()
    code = getattr(exc, "code", None)
    if isinstance(exc, Cancelled):
        return "Запрос отменён."
    if "certificate" in low or "ssl" in low and "verify" in low:
        return ("«%s»: не удалось проверить сертификат сайта (%s). Обычно это значит, что в системе нет нужного "
                "корневого сертификата или антивирус подменяет HTTPS. Офис везёт свой набор сертификатов certifi; "
                "если ошибка осталась, обновите корневые сертификаты Windows." % (name, text[:160]))
    if isinstance(exc, socket.timeout) or "timed out" in low or "timeout" in low:
        return "«%s» не ответила вовремя. Попробуйте ещё раз или выберите другого провайдера." % name
    if "getaddrinfo" in low or "name or service" in low or "nodename" in low or "11001" in low or "11004" in low:
        return "«%s»: не удалось найти адрес сервера (нет интернета или DNS не отвечает)." % name
    if "refused" in low or "10061" in low:
        return "«%s»: соединение отклонено. Сервер не принимает запросы по этому адресу." % name
    if "10060" in low or "unreachable" in low or "10051" in low:
        return "«%s»: сервер недоступен из этой сети." % name
    if code in (401, 403):
        return "«%s» отказала в доступе (HTTP %s). Проверьте ключ API или выберите бесплатного провайдера. %s" % (name, code, text[:200])
    if code == 413:
        return ("«%s»: запрос слишком длинный для бесплатного режима (HTTP 413). Бесплатный Pollinations принимает "
                "до 16 000 знаков вместе с документом. Выделите часть текста или укажите свой ключ." % name)
    if code == 422:
        return "«%s»: ответ не поместился в бесплатный предел длины и был отброшен (HTTP 422). Попросите короче или по частям." % name
    if code == 402 or code == 429:
        wait = ""
        after = getattr(exc, "retry_after", None)
        if after and after > 120:
            wait = " Сервис просит подождать примерно %d мин." % max(1, round(after / 60))
        elif after:
            wait = " Сервис просит подождать %d с." % after
        elif "3600" in text or "retry_after" in low:
            wait = " Сервис просит подождать до часа."
        return "«%s»: исчерпан бесплатный предел запросов (HTTP %s).%s Переключаюсь на другого бесплатного провайдера или укажите свой ключ." % (name, code, wait)
    if code and int(code) >= 500:
        return "«%s»: ошибка на стороне сервиса (HTTP %s)." % (name, code)
    if code:
        return "«%s»: HTTP %s. %s" % (name, code, text[:200])
    if isinstance(exc, (ValueError, KeyError)) and "json" in low or "expecting value" in low:
        return "«%s» прислала ответ не в формате API (возможно, сервис изменил API)." % name
    return "«%s»: %s" % (name, text[:300] or type(exc).__name__)


def budget_for(prov, settings=None):
    """Сколько знаков можно отправить: у бесплатного Pollinations запрос ограничен 16 000 знаков."""
    limits = []
    for item in chain(settings, prov):
        if item.get("max_prompt"):
            limits.append(item["max_prompt"])
        elif "pollinations" in (item.get("base") or "") or item.get("id") in FREE_CHAIN:
            limits.append(PROMPT_BUDGET)
        else:
            limits.append(60000)
    return max(4000, min(limits))


def _retry_after(exc):
    try:
        value = int(float((exc.headers or {}).get("Retry-After") or 0))
    except (TypeError, ValueError, AttributeError):
        return None
    return value if value > 0 else None


class AiError(RuntimeError):
    def __init__(self, message, attempts=None):
        super().__init__(message)
        self.attempts = attempts or []


def chain(settings, prov, everyone=False):
    out = [] if prov.get("type") == "webchat" else [prov]
    if settings is not None and not settings.get("fallback", True) and not everyone:
        return out
    if not everyone and not (prov.get("keyless") or prov.get("id") in FREE_CHAIN):
        return out
    pool = settings["providers"] if settings else PROVIDERS
    for pid in FREE_CHAIN:
        if pid == prov.get("id"):
            continue
        item = next((p for p in pool if p.get("id") == pid), None)
        if item is not None:
            out.append(item)
    return out


def chat_any(messages, prov, settings=None, timeout=45, cancel=None, on_switch=None, json_mode=False):
    attempts = []
    for item in chain(settings, prov):
        if _cancelled(cancel):
            raise Cancelled("запрос отменён")
        err = probe(item, timeout=3)
        if err:
            attempts.append((item, err))
            continue
        if attempts and on_switch is not None:
            on_switch(item)
        try:
            return chat(messages, item, timeout=timeout, cancel=cancel, json_mode=json_mode), item
        except Cancelled:
            raise
        except Exception as exc:
            attempts.append((item, explain(getattr(exc, "cause", None) or exc, item)))
    lines = ["Ни одна нейросеть не ответила:"] + ["— %s" % msg for _item, msg in attempts]
    raise AiError("\n".join(lines), attempts)


def check(settings=None, prov_id=None, timeout=20):
    settings = settings or load_settings()
    first = provider(settings, prov_id)
    rows = []
    for item in chain(settings, first, everyone=True):
        started = time.time()
        err = probe(item, timeout=3)
        if not err:
            try:
                reply = chat([{"role": "user", "content": "Ответь одним словом: готов"}], item, timeout=timeout)
                ok = bool((reply or "").strip())
                err = None if ok else "пустой ответ"
            except Exception as exc:
                err = explain(getattr(exc, "cause", None) or exc, item)
        rows.append({"id": item.get("id"), "name": item.get("name"), "ok": err is None,
                     "ms": int((time.time() - started) * 1000), "error": err})
    return rows


def check_report(rows):
    lines = []
    for row in rows:
        if row["ok"]:
            lines.append("✓ %s — отвечает (%d мс)" % (row["name"], row["ms"]))
        else:
            lines.append("✗ %s — %s" % (row["name"], row["error"]))
    lines.append("Сертификаты: %s" % (ca_file() or "системные"))
    return "\n".join(lines)


def load_settings():
    base = {"prov": "pollinations", "providers": json.loads(json.dumps(PROVIDERS)), "site": "gemini", "fallback": True}
    os_settings = os.path.join(os.path.expanduser("~"), ".config", "matryoshka", "settings.json")
    if os.path.exists(os_settings):
        try:
            with open(os_settings, encoding="utf-8") as fh:
                shared = json.load(fh)
        except Exception:
            shared = {}
        if shared.get("api_key"):
            for p in base["providers"]:
                if p["id"] in ("deepseek", "openai", "openrouter", "qwen") and not p.get("key"):
                    p["key"] = shared["api_key"]
        if shared.get("local_model"):
            for p in base["providers"]:
                if p["id"] == "ollama":
                    p["model"] = shared["local_model"]
                    if shared.get("local_url"):
                        p["base"] = shared["local_url"].rstrip("/") + "/v1"
    if os.path.exists(CONF):
        try:
            with open(CONF, encoding="utf-8") as fh:
                saved = json.load(fh)
            if saved.get("providers"):
                known = {p["id"]: p for p in base["providers"]}
                for item in saved["providers"]:
                    if item.get("id") in known:
                        known[item["id"]].update(item)
            if saved.get("prov"):
                base["prov"] = saved["prov"]
            if saved.get("site"):
                base["site"] = saved["site"]
            if saved.get("custom_site_url"):
                base["custom_site_url"] = saved["custom_site_url"]
            if "fallback" in saved:
                base["fallback"] = bool(saved["fallback"])
        except Exception:
            pass
    return base


def save_settings(settings):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    fd = os.open(CONF, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)


def provider(settings=None, prov_id=None):
    settings = settings or load_settings()
    want = prov_id or settings.get("prov") or "pollinations"
    for item in settings["providers"]:
        if item["id"] == want:
            return item
    return settings["providers"][0]


def chat(messages, prov, timeout=45, cancel=None, json_mode=False):
    """Один ответ целиком. Повторяет Pollinations при бесплатном пределе, как ИванКод."""
    global _POL_LAST
    if _cancelled(cancel):
        raise Cancelled("запрос отменён")
    if prov.get("type") == "gigachat":
        url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + _giga_token(prov, cancel=cancel)}
        context = ssl._create_unverified_context()
    else:
        url = prov["base"].rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": USER_AGENT}
        if prov.get("key"):
            headers["Authorization"] = "Bearer " + prov["key"]
        context = ssl_context()
    body = {"model": prov.get("model") or "default", "messages": messages, "temperature": 0.2}
    if prov.get("max_tokens"):
        body["max_tokens"] = prov["max_tokens"]
    if "pollinations" in (prov.get("base") or ""):
        body["reasoning_effort"] = "low"
    if json_mode and prov.get("id") in FREE_CHAIN:
        body["response_format"] = {"type": "json_object"}
    data = json.dumps(body).encode("utf-8")
    last = None
    for attempt in range(2):
        if _cancelled(cancel):
            raise Cancelled("запрос отменён")
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            payload = _urlopen(req, timeout, context, cancel)
            if "pollinations" in (prov.get("base") or ""):
                _POL_LAST = time.time()
            try:
                return payload["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise ValueError("json: неожиданный ответ API %s" % str(payload)[:200]) from exc
        except Cancelled:
            raise
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            last = RuntimeError("HTTP %s: %s" % (exc.code, detail))
            last.code = exc.code
            last.retry_after = _retry_after(exc)
            if attempt == 0 and (exc.code == 402 or exc.code == 429) and "pollinations" in (prov.get("base") or ""):
                if (last.retry_after or 8) <= 60:
                    _sleep(last.retry_after or 8, cancel)
                    continue
            raise last
        except Exception as exc:
            last = RuntimeError("не удалось получить ответ модели: %s" % exc)
            last.cause = exc
            raise last
    raise last


def _giga_token(prov, cancel=None):
    slot = _GIGA.setdefault(prov.get("id") or "gigachat", {})
    if slot.get("token") and slot.get("exp", 0) > time.time() + 60:
        return slot["token"]
    body = ("scope=" + (prov.get("scope") or "GIGACHAT_API_PERS")).encode()
    req = urllib.request.Request(
        "https://ngw.devices.sberbank.ru:9443/api/v2/oauth",
        data=body,
        headers={
            "Authorization": "Basic " + (prov.get("key") or ""),
            "RqUID": _uuid(),
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    payload = _urlopen(req, 30, ssl._create_unverified_context(), cancel)
    slot["token"] = payload["access_token"]
    slot["exp"] = time.time() + 1500
    return slot["token"]


def _uuid():
    import uuid
    return str(uuid.uuid4())


def parse_reply(text, kind=None, strict=True):
    from . import replyfix
    data = replyfix.normalize(text, TOOLS_ALLOWED(), kind, strict=strict)
    return data


def TOOLS_ALLOWED():
    from .tools import TOOLS
    return TOOLS
