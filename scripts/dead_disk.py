"""A network disk that stops answering, in a folder of ours: whoever looks at it waits.

Usage: with dead_disk(FOLDER): ... The disk answers again before it's taken away: a program that waits
for it can't even be killed. So it wakes up by itself after a minute.
"""
import contextlib, http.server, os, signal, subprocess, sys, threading, time


class Disk(http.server.BaseHTTPRequestHandler):
    """As little of WebDAV as macOS needs to mount an empty disk."""
    protocol_version = "HTTP/1.1"

    def say(self, code, body=b"", **more):
        self.send_response(code)
        for k, v in {**more, "Content-Length": str(len(body))}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.say(200, DAV="1,2", Allow="OPTIONS,GET,HEAD,PROPFIND,LOCK,UNLOCK,PUT,DELETE,MKCOL,MOVE")

    def do_PROPFIND(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path != "/":
            return self.say(404)
        self.say(207, b'<?xml version="1.0"?><D:multistatus xmlns:D="DAV:"><D:response><D:href>/</D:href><D:propstat><D:prop><D:resourcetype><D:collection/></D:resourcetype><D:getlastmodified>Thu, 01 Jan 2026 00:00:00 GMT</D:getlastmodified></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response></D:multistatus>')

    def log_message(self, *_):
        pass


@contextlib.contextmanager
def dead_disk(at, seconds=60):
    os.makedirs(at)
    server = subprocess.Popen([sys.executable, __file__], stdout=subprocess.PIPE, text=True, start_new_session=True)
    awake = threading.Timer(seconds, os.kill, (server.pid, signal.SIGCONT))
    try:
        port = server.stdout.readline().strip()
        subprocess.run(["/sbin/mount_webdav", "-S", "-o", "nobrowse", f"http://127.0.0.1:{port}/", at], check=True, timeout=30)
        os.kill(server.pid, signal.SIGSTOP)
        awake.start()
        # What it said a moment ago is remembered for a while.
        time.sleep(3)
        yield
    finally:
        awake.cancel()
        os.kill(server.pid, signal.SIGCONT)
        subprocess.run(["/sbin/umount", "-f", at], capture_output=True, timeout=60)
        server.kill()
        server.wait()


if __name__ == "__main__":
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Disk)
    print(s.server_port, flush=True)
    s.serve_forever()
