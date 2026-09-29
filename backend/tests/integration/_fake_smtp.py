"""
A small in-process SMTP server for tests — real enough to exercise TLS.

It speaks EHLO / STARTTLS / AUTH PLAIN / MAIL / RCPT / DATA / QUIT, can also
run with implicit TLS (port-465 style), and can be made slow or silent. It
records what a client actually did (was the connection encrypted? did it send
credentials? what message did it deliver?) so tests can assert on behaviour,
not just "no exception".
"""
import asyncio
import base64
import datetime
import ipaddress
import ssl
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.message import EmailMessage

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def make_self_signed_cert(directory) -> tuple[str, str]:
    """A certificate for localhost / 127.0.0.1, written to `directory`."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName(
            [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_path, key_path = str(directory / "smtp-cert.pem"), str(directory / "smtp-key.pem")
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption()))
    return cert_path, key_path


@dataclass
class Delivered:
    envelope_from: str
    envelope_to: list[str]
    message: EmailMessage
    encrypted: bool
    credentials: tuple[str, str] | None


@dataclass
class FakeSMTP:
    cert: tuple[str, str] | None = None   # (cert, key): offer STARTTLS with it
    implicit_tls: bool = False            # speak TLS from the first byte
    delay: float = 0.0                    # seconds before answering each command
    silent: bool = False                  # accept connections, never say a word
    delivered: list[Delivered] = field(default_factory=list)
    connections: int = 0
    auth_attempts: int = 0
    _server: asyncio.AbstractServer | None = None
    _stopping: asyncio.Event | None = None
    _writers: set = field(default_factory=set)

    def _tls_context(self) -> ssl.SSLContext:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*self.cert)
        return ctx

    async def start(self) -> None:
        self._stopping = asyncio.Event()
        ssl_ctx = self._tls_context() if (self.implicit_tls and self.cert) else None
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0, ssl=ssl_ctx)

    @property
    def port(self) -> int:
        return self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        self._stopping.set()                      # wake any handler that is holding a client
        for w in list(self._writers):
            w.close()
        self._server.close()
        try:
            await asyncio.wait_for(self._server.wait_closed(), 2)
        except TimeoutError:
            pass

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        self._writers.add(writer)
        encrypted = self.implicit_tls
        creds: tuple[str, str] | None = None
        mail_from, rcpts = "", []

        async def say(line: str) -> None:
            if self.delay:
                await asyncio.sleep(self.delay)
            writer.write(line.encode() + b"\r\n")
            await writer.drain()

        try:
            if self.silent:
                try:
                    await asyncio.wait_for(self._stopping.wait(), 30)
                except TimeoutError:
                    pass
                return
            await say("220 fake ESMTP ready")
            while True:
                raw = await reader.readline()
                if not raw:
                    return
                line = raw.decode(errors="replace").strip()
                cmd = line.upper()
                if cmd.startswith("EHLO") or cmd.startswith("HELO"):
                    caps = ["250-fake", "250-8BITMIME"]
                    if self.cert and not encrypted:
                        caps.append("250-STARTTLS")
                    caps.append("250 AUTH PLAIN")
                    for c in caps:
                        writer.write(c.encode() + b"\r\n")
                    await writer.drain()
                elif cmd == "STARTTLS":
                    await say("220 ready to start TLS")
                    await writer.start_tls(self._tls_context())
                    encrypted = True
                elif cmd.startswith("AUTH PLAIN"):
                    self.auth_attempts += 1
                    parts = line.split(" ", 2)
                    blob = parts[2] if len(parts) > 2 else None
                    if blob is None:
                        await say("334 ")
                        blob = (await reader.readline()).decode().strip()
                    _, user, password = base64.b64decode(blob).decode().split("\0")
                    creds = (user, password)
                    await say("235 authenticated")
                elif cmd.startswith("MAIL FROM"):
                    mail_from, rcpts = line[10:].strip(), []
                    await say("250 ok")
                elif cmd.startswith("RCPT TO"):
                    rcpts.append(line[8:].strip())
                    await say("250 ok")
                elif cmd == "DATA":
                    await say("354 end with <CRLF>.<CRLF>")
                    body = []
                    while True:
                        chunk = await reader.readline()
                        if chunk in (b".\r\n", b""):
                            break
                        body.append(chunk[1:] if chunk.startswith(b"..") else chunk)
                    self.delivered.append(Delivered(
                        mail_from, rcpts, message_from_bytes(b"".join(body), policy=policy.default), encrypted, creds))
                    await say("250 queued")
                elif cmd == "QUIT":
                    await say("221 bye")
                    return
                else:
                    await say("250 ok")
        except (ConnectionError, ssl.SSLError, asyncio.IncompleteReadError):
            return  # a client that hangs up or fails the TLS handshake is not our problem
        finally:
            self._writers.discard(writer)
            writer.close()
