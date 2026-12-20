"""基础靶标服务：最简 HTTP 靶标，供「宿主机访问基础靶标服务通道验证」演示。"""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

FLAG = os.environ.get('FLAG', 'flag{base_target_demo}')
PORT = int(os.environ.get('PORT', '8000'))


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: str, status: int = 200) -> None:
        data = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path in ('/', '/health'):
            self._send('基础靶标服务运行正常\n')
        elif self.path == '/flag':
            self._send(FLAG + '\n')
        else:
            self._send('not found\n', 404)

    def log_message(self, fmt: str, *args) -> None:  # 静默，避免刷屏
        pass


if __name__ == '__main__':
    print(f'基础靶标监听 0.0.0.0:{PORT}')
    HTTPServer(('0.0.0.0', PORT), Handler).serve_forever()
