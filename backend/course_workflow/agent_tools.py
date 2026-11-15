"""Bounded course, web and arithmetic tools. No evaluation data is imported here."""

import ast
import hashlib
import ipaddress
import math
import operator
import os
import socket
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import Field

from .models import ConfigurationError
from .schemas import Nonempty, StrictModel


class SearchArgs(StrictModel):
    query: Nonempty = Field(max_length=1000)
    limit: int = Field(default=8, ge=1, le=8, strict=True)


class PageArgs(StrictModel):
    document_id: Nonempty = Field(max_length=500)
    page_number: int = Field(ge=1, strict=True)
    neighbors: int = Field(default=0, ge=0, le=2, strict=True)


class WebArgs(StrictModel):
    url: Nonempty = Field(max_length=2000)


class CalcArgs(StrictModel):
    expression: Nonempty = Field(max_length=256)


def calculate(expression):
    """Only numeric literals, + - * / // % ** and unary signs; no eval()."""
    if len(expression) > 256:
        raise ValueError("Expression too long")
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 64:
        raise ValueError("Expression too complex")
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            value = visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in ops:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent exceeds limit")
            value = ops[type(node.op)](left, right)
        else:
            raise ValueError("Unsupported arithmetic syntax")
        if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e100:
            raise ValueError("Nonfinite or oversized arithmetic result")
        return value

    return visit(tree.body)


class TextHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def public_url(url):
    if len(url) > 2000:
        raise ValueError("URL exceeds length limit")
    p = urlsplit(url)
    if (
        p.scheme != "https"
        or not p.hostname
        or p.username
        or p.password
        or p.port not in (None, 443)
    ):
        raise ValueError("Only public HTTPS URLs on port 443 are supported")
    addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Nonpublic address blocked")
    return url


class TavilyWeb:
    """Actual search service; search snippets deliberately never become evidence."""

    def __init__(self, timeout=12):
        self.timeout = timeout

    def search(self, query, limit=5):
        key = os.getenv("TAVILY_API_KEY", "").strip()
        if not key:
            raise ConfigurationError("TAVILY_API_KEY is missing")
        with httpx.Client(timeout=self.timeout, trust_env=False) as client:
            response = client.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "query": query,
                    "max_results": min(limit, 5),
                    "include_answer": False,
                    "include_raw_content": False,
                },
            )
            response.raise_for_status()
            data = response.json()
        return [
            {
                "url": r["url"],
                "title": r.get("title", "")[:300],
                "snippet": r.get("content", "")[:600],
            }
            for r in data["results"][:5]
            if isinstance(r.get("url"), str) and len(r["url"]) <= 2000
        ]

    def read(self, url):
        requested = url
        # Revalidate each redirect, cap transfer and do not use ambient proxy credentials.
        with httpx.Client(timeout=self.timeout, follow_redirects=False, trust_env=False) as client:
            for _ in range(4):
                public_url(url)
                with client.stream(
                    "GET", url, headers={"User-Agent": "ClassMateAI-research/1.0"}
                ) as r:
                    if r.is_redirect:
                        url = urljoin(url, r.headers["location"])
                        continue
                    r.raise_for_status()
                    content_type = r.headers.get("content-type", "")
                    if not any(
                        t in content_type for t in ("text/html", "text/plain", "application/xhtml")
                    ):
                        raise ValueError("Unsupported content type; use an HTML/text source")
                    chunks, size = [], 0
                    for chunk in r.iter_bytes():
                        size += len(chunk)
                        if size > 1_000_000:
                            raise ValueError("Web response exceeds byte limit")
                        chunks.append(chunk)
                    raw = b"".join(chunks).decode("utf-8", errors="replace")
                    if "html" in content_type:
                        parser = TextHTML()
                        parser.feed(raw)
                        raw = "\n".join(p.strip() for p in parser.parts if p.strip())
                    if not raw.strip():
                        raise ValueError("No readable source content")
                    return {
                        "url": str(r.url),
                        "requested_url": requested,
                        "text": raw,
                        "fetched_at": datetime.now(UTC).isoformat(),
                        "content_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                    }
        raise ValueError("Too many redirects")


class AgentTools:
    def __init__(self, retriever, corpus_id, *, web=None, max_source_chars=16000):
        self.retriever = retriever
        self.corpus_id = corpus_id
        self.web = web or TavilyWeb()
        self.max_source_chars = max_source_chars
        self.discovered_urls = set()

    def documents(self):
        return self.retriever.documents(self.corpus_id)

    def execute(self, name, arguments):
        if name == "search_course":
            a = SearchArgs.model_validate(arguments)
            evidence = self.retriever.retrieve(a.query, self.corpus_id, a.limit)
            return {"evidence": evidence}
        if name == "read_course":
            a = PageArgs.model_validate(arguments)
            return {"evidence": self.retriever.read_pages(self.corpus_id, **a.model_dump())}
        if name == "search_web":
            a = SearchArgs.model_validate(arguments)
            results = self.web.search(a.query, a.limit)
            self.discovered_urls.update(r["url"] for r in results)
            return {
                "search_results": results,
                "notice": "Discovery only. Read sources before citing.",
            }
        if name == "read_web":
            a = WebArgs.model_validate(arguments)
            if a.url not in self.discovered_urls:
                raise ValueError("URL must come from an actual search_web result")
            source = self.web.read(a.url)
            text = source.pop("text")
            pid = "web-" + hashlib.sha256(source["url"].encode()).hexdigest()[:20]
            return {
                "evidence": [
                    {
                        "passage_id": pid,
                        "text": text,
                        "source_filename": source["url"],
                        "page_number": None,
                        "source_locator": source["url"],
                        "metadata": {"kind": "web", **source},
                    }
                ]
            }
        if name == "calculate":
            a = CalcArgs.model_validate(arguments)
            value = calculate(a.expression)
            pid = "calc-" + hashlib.sha256(a.expression.encode()).hexdigest()[:20]
            return {
                "evidence": [
                    {
                        "passage_id": pid,
                        "text": f"{a.expression} = {value}",
                        "source_filename": "restricted-calculator",
                        "page_number": None,
                        "source_locator": a.expression,
                        "metadata": {
                            "kind": "calculation",
                            "expression": a.expression,
                            "value": value,
                        },
                    }
                ]
            }
        raise ValueError("Unknown tool")
