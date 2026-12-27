"""Only synthetic invitations and a loopback HTTPS server are used."""
import datetime, ssl, tempfile, threading, sys, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
EXT=ROOT/"extension"
cookies=[]
visits=[]
class Handler(BaseHTTPRequestHandler):
    ticket_error=None
    deny_reddit=False
    facebook_login=False
    slow_x=False
    x_access=False
    search_failures=0
    def log_message(self,*a): pass
    def do_GET(self):
        host=self.headers.get("Host")
        if self.path.startswith('/favicon') or host not in {"www.facebook.com","x.com","www.reddit.com","t.co","claude.ai","example.org"}:
            self.send_error(404)
            return
        visits.append((host,self.path))
        if host=="claude.ai" and self.ticket_error:
            self.send_response(self.ticket_error)
            self.send_header("Content-Type","text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Try again later</h1>")
            return
        if host=="claude.ai" and self.path.startswith("/api/referral/code/"):
            key=self.path.split('/')[-1]
            data=None if key=="NullFixture" else dict(code="DiffFixture" if key=="WrongFixture" else key,
                is_valid=key!="DeadFixture",
                campaign="claude_invite_contest" if key=="ContestFixture" else "claude_code_guest_pass_a47c")
            self.send_response({"LimitFixture":429,"ChallengeFixture":403}.get(key,200))
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
            return
        if host=="x.com" and self.slow_x:
            if self.path.startswith('/search') and self.search_failures:
                Handler.search_failures-=1
                self.send_error(504)
                return
            if self.path=="/human/status/1111":
                self.send_error(504)
                return
            if self.path=="/heavy.jpg":
                self.send_error(404)
                return
        if host=="t.co":
            self.send_response(302)
            locations={"/abcdef":"https://claude.ai/referral/ShortFound","/loginOnly":"https://claude.ai/login","/emptyRef":"https://claude.ai/referral/"}
            self.send_header("Location",locations.get(self.path,"https://example.org/forbidden"))
            self.end_headers()
            return
        if host=="www.reddit.com" and self.deny_reddit:
            self.send_error(403)
            return
        if host=="www.facebook.com" and self.facebook_login:
            body='<form action="/login"><input type="password"></form>'
        elif host=="www.reddit.com" and 'type=comments' in self.path:
            body="""<main><search-telemetry-tracker data-testid="comment-container"><time datetime="2024-05-01"></time>Claude <a href="https://out.reddit.com/?url=https%3A%2F%2Fclaude.ai%2Freferral%2FRedReply12">Guest pass</a></search-telemetry-tracker></main>"""
        elif host=="www.reddit.com":
            body="""<main><shreddit-comment created="2025-08-15T12:00:00Z"><div slot="comment">https://claude.ai/referral/RedReply12</div></shreddit-comment></main>"""
        elif host=="x.com" and self.x_access and self.path.startswith('/search'):
            body="""<main>Loading</main><script>setTimeout(()=>location.replace('/account/access'),1300)</script>"""
        elif host=="x.com" and self.path=="/account/access":
            body="""<main>Let's confirm you are a human</main>"""
        elif host=="x.com" and self.slow_x and self.path.startswith('/search'):
            body="""<main><img src="/heavy.jpg">
            <article><a href="/human/status/1100"><time datetime="2024-01-01"></time></a>Claude <a href="https://t.co/outsideTicket">guest pass</a></article>
            <article>Claude guest pass <a href="/human/status/1111"><time datetime="2024-01-01">old</time></a><button data-testid="reply" aria-label="2 replies"></button></article>
            <article>Claude guest pass <a href="/human/status/2222"><time datetime="2024-01-01">old</time></a><button data-testid="reply" aria-label="4 replies"></button></article></main>"""
        elif host=="x.com" and self.path=="/human/status/2222":
            body="<article><a href='/human/status/2222'><time datetime='2024-01-01'></time></a>https://claude.ai/ref/AfterSkip</article>"
        elif host=="x.com" and self.path=="/human/status/123456789":
            body="""<main><article><a href="/human/status/123456789"><time datetime="2024-01-01"></time></a>Claude guest pass</article>
            <button role="button" onclick="this.outerHTML='&lt;article&gt;&lt;a href=/human/status/123456790&gt;&lt;time datetime=2024-01-01&gt;&lt;/time&gt;&lt;/a&gt;https://claude.ai/referral/ChildFound&lt;/article&gt;'">Show replies</button></main>"""
        elif host=="x.com":
            body="""<main><article>Claude news <a href="/human/status/333"><time datetime="2024-01-01">old</time></a><button data-testid="reply" aria-label="5 replies"></button><a href="https://t.co/noise">News</a></article>
            <article>Claude guest pass <a href="/human/status/123456789"><time datetime="2024-01-01">old</time></a><button data-testid="reply" aria-label="3 replies"></button></article><article><a href="/human/status/334"><time datetime="2024-01-01"></time></a>Claude guest pass <a href="https://t.co/abcdef">claude.ai/referral/Short…</a>
            <a href="https://t.co/notpass" title="https://example.org/ads">Read more</a><a href="https://t.co/notpass2">claude.ai/share/anything</a></article>
            <article><a href="/human/status/335"><time datetime="2024-01-01"></time></a><a href="https://t.co/CardDemo">From claude.ai</a></article>
            <article><a href="https://t.co/BadCardDemo" title="https://claude.ai/share/BadPath">From claude.ai</a></article>
            <article>Some news <a href="https://t.co/garbage">news</a></article>
            <article><a href="/human/status/336"><time datetime="2024-01-01"></time></a>Claude <a href="https://t.co/xyzabc" title="https://claude.ai/referral/VALID_Test">claude.ai/referral/VA…</a></article>
            <article aria-hidden="true">https://claude.ai/referral/Hidden1234</article></main>"""
        elif host=="www.facebook.com" and self.path=="/groups/demo/posts/523":
            body="""<div role="dialog"><div style="overflow:auto;height:190px" id="scrollarea"><div style="height:450px" role="article">Claude</div>
            <button onclick="this.outerHTML='&lt;div role=article&gt;claude.ai/ref/ModalReply12&lt;/div&gt;'">Xem 2 phản hồi khác</button>
            </div></div>"""
        elif host=="www.facebook.com":
            body="""<main><div role="article">Claude Pro <a href="/groups/demo/posts/523">date</a> <a href="https://l.facebook.com/l.php?u=https%3A%2F%2Fclaude.ai%2Freferral%2FVALID_Test%3Fs%3D123">deal</a>
            <div role="article">Bình luận claude.ai/referral/DeadLink12</div></div>
            <button onclick="this.outerHTML='&lt;article&gt;claude.ai/referral/NewReply12&lt;/article&gt;'">Xem thêm bình luận</button></main>"""
        else:
            cookies.append(self.headers.get('Cookie'))
            if self.path.endswith('Fixture'):
                body="""<main></main><script>
                  const code=location.pathname.split('/').pop();
                  setTimeout(async()=>{
                    const r=await fetch('/api/referral/code/'+code);
                    await r.json();
                    if(code==='ContestFixture'){location.replace('/login');return;}
                    document.querySelector('main').textContent=['DeadFixture','NullFixture'].includes(code)?
                     'Liên kết giới thiệu này không còn hợp lệ':'Guest pass applied';
                  },350)</script>"""
            elif self.path=="/referral/":body="<title>Page not found - Claude</title><h1>Page not found</h1>"
            elif "DeadLink12" in self.path: body="<h2>This link is unavailable</h2>"
            elif "LoginOnly1" in self.path or self.path=="/login": body="<h1>Sign in</h1>Continue with Google <img src='/asset.png'>"
            elif "LateNotice" in self.path: body="<h1>Sign in</h1>Continue with Google<script>setTimeout(()=>document.body.append(' Guest pass applied'),900)</script>"
            elif "ShortFound" in self.path: body="<div>Vé mời đã được áp dụng</div>"
            elif "SlowReply1" in self.path: body="<div>Performing security verification</div>"
            elif "Throttled1" in self.path: body="<div>Too many requests</div>"
            else: body="<h1>Guest pass applied</h1>"
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Set-Cookie","already=visited; Secure; Path=/")
        self.end_headers()
        self.wfile.write(body.encode())

def setup(tmp):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,"localhost")])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(hours=1))
        .not_valid_after(now+datetime.timedelta(days=1)).sign(key,hashes.SHA256()))
    pem=Path(tmp)/"test.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM)+key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    httpd=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(pem)
    httpd.socket=tls.wrap_socket(httpd.socket,server_side=True)
    threading.Thread(target=httpd.serve_forever,daemon=True).start()
    return httpd
