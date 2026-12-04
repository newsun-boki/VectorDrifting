"""Same stateless handler locally, with public/ as the only static root."""
import sys,argparse
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from api.prepare import handler
class Local(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT/'public'),**kw)
 respond=handler.respond
 def do_GET(self):
  if self.path.split('?')[0]=='/api/prepare':return handler.do_GET(self)
  return super().do_GET()
 def do_POST(self):
  if self.path=='/api/prepare':return handler.do_POST(self)
  self.send_error(404)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8770);a=p.parse_args()
 server=ThreadingHTTPServer(('127.0.0.1',a.port),Local);print(f'VectorDrifting http://127.0.0.1:{a.port}',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:server.server_close()
