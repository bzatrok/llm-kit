"""Starts a web server and a slow SOCKS5 proxy on loopback, then runs the command it was given.

/short redirects to a normal host name. /long redirects to a host name of 20000 letters.
The proxy sends every connection to the web server, whatever name it is asked for.
"""
import http.server
import socket
import socketserver
import subprocess
import sys
import threading
import time

WEB, PROXY = ("127.0.0.1", 8000), ("127.0.0.1", 1080)
TARGETS = {"/short": "http://web.lab:8000/hello", "/long": "http://" + "a" * 20000 + "/"}


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"" if self.path in TARGETS else b"hello from the lab\n"
        self.send_response(302 if self.path in TARGETS else 200)
        if self.path in TARGETS:
            self.send_header("Location", TARGETS[self.path])
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Socks(socketserver.StreamRequestHandler):
    def handle(self):
        greeting = self.rfile.read(2)           # version, count
        if len(greeting) < 2:                   # curl 8.4.0 closes the connection here
            return
        self.rfile.read(greeting[1])            # the methods
        time.sleep(0.5)                         # the slow answer that the bug needs
        self.wfile.write(b"\x05\x00")
        head = self.rfile.read(4)
        if len(head) < 4:
            return
        self.rfile.read({1: 4, 4: 16}.get(head[3]) or self.rfile.read(1)[0])
        self.rfile.read(2)                      # the port
        self.wfile.write(b"\x05\x00\x00\x01" + bytes(6))
        with socket.create_connection(WEB) as up:
            threading.Thread(target=self.pipe, args=(up.recv, self.connection.sendall), daemon=True).start()
            self.pipe(self.connection.recv, up.sendall)

    @staticmethod
    def pipe(read, write):
        try:
            while data := read(65536):
                write(data)
        except OSError:
            pass


socketserver.ThreadingTCPServer.daemon_threads = True
for server in (http.server.ThreadingHTTPServer(WEB, Web), socketserver.ThreadingTCPServer(PROXY, Socks)):
    threading.Thread(target=server.serve_forever, daemon=True).start()
code = subprocess.run(sys.argv[1:]).returncode
sys.exit(code if code >= 0 else 128 - code)
