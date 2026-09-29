"""A real HTTP server that behaves like a slow model, for testing timeouts.

Mocks can't show whether timeouts, retries and queueing behave over a socket,
so this speaks just enough HTTP/1.1 to answer POST /chat/completions after a
configurable delay, and records what it was asked.
"""
import asyncio
import json
from dataclasses import dataclass, field


@dataclass
class SlowAI:
    delay: float = 0.0
    content: str = '{"passed": true, "reasoning": "ok", "question": null}'
    requests: list[dict] = field(default_factory=list)    # parsed JSON bodies, in arrival order
    _server: asyncio.AbstractServer | None = None
    _stop: asyncio.Event | None = None

    async def start(self) -> None:
        self._stop = asyncio.Event()
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"

    async def stop(self) -> None:
        self._stop.set()
        self._server.close()
        try:
            await asyncio.wait_for(self._server.wait_closed(), 2)
        except TimeoutError:
            pass

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            length = 0
            for line in head.decode().split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1])
            body = await reader.readexactly(length) if length else b""
            self.requests.append(json.loads(body) if body else {})
            try:                                     # "thinking": ends early if the test stops us
                await asyncio.wait_for(self._stop.wait(), self.delay)
            except TimeoutError:
                pass
            payload = json.dumps({"choices": [{"message": {"content": self.content}}]}).encode()
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                         + f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode() + payload)
            await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
