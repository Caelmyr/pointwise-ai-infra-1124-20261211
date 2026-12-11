from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import parse_qsl, urlsplit

from flowquilt.validation import InputError, wire
from flowquilt.worktop import COMMANDS, VIEWS, values


def constant(text):
    raise ValueError(f"Nonfinite JSON value {text}")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, worktop):
        self.worktop = worktop
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_POST(self):
        self.response("POST")

    def do_GET(self):
        self.response("GET")

    def response(self, verb):
        try:
            target = urlsplit(self.path)
            if verb == "GET" and target.path == "/healthz":
                self.send(200, {"alive": True})
                return
            if verb == "GET" and target.path == "/routes":
                self.send(
                    200,
                    {
                        "GET": [
                            "/healthz",
                            "/routes",
                            *sorted("/api/" + action for action in VIEWS),
                        ],
                        "POST": sorted("/api/" + action for action in COMMANDS),
                    },
                )
                return
            if not target.path.startswith("/api/"):
                raise InputError("endpoint", "No such endpoint", 404)
            action = target.path.split("/")[-1]
            if (
                action not in (COMMANDS if verb == "POST" else VIEWS)
                or target.path != f"/api/{action}"
            ):
                raise InputError("endpoint", "No endpoint for this method", 404)
            if verb == "POST":
                if target.query:
                    raise InputError(
                        "query", "Write endpoint receives only a document", 400
                    )
                body = self.document()
            else:
                params = parse_qsl(
                    target.query,
                    keep_blank_values=True,
                    strict_parsing=True,
                    max_num_fields=10,
                )
                if len(dict(params)) != len(params):
                    raise InputError("query", "Duplicate URL parameter", 400)
                body = values(action, params)
            self.send(200, self.server.worktop.invoke(action, body))
        except InputError as exc:
            self.send(exc.status, {"code": exc.code, "message": str(exc)})
        except (ValueError, RecursionError, UnicodeError):
            self.send(400, {"code": "document", "message": "Malformed request"})

    def document(self):
        header = self.headers.get_all("Content-Length", [])
        if (
            len(header) != 1
            or not header[0].isascii()
            or not header[0].isdecimal()
            or len(header[0]) > 9
        ):
            raise InputError("length", "Provide a single content length", 400)
        size = int(header[0])
        if size > 2**20:
            raise InputError("length", "Request is too large", 413)
        return json.loads(self.rfile.read(size), parse_constant=constant)

    def send(self, status, body):
        content = wire(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)
