"""Stateless Vercel endpoint. Inputs and computed geometry stay in request memory."""
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit
import json,gzip,time,uuid,logging
from backend.prepare import prepare
from backend.parameters import source_parameters
from backend.simplify import cleanup

MAX_BODY=4_000_000

def compute(payload):
 if not isinstance(payload,dict):raise ValueError('Expected a JSON object.')
 if payload.get('mode')=='simplify':return cleanup(payload.get('shapes'))
 if not isinstance(payload.get('svg'),str):raise ValueError('Choose a source SVG.')
 if len(payload['svg'].encode('utf-8'))>2_000_000:raise ValueError('Source SVG must be smaller than 2 MB.')
 if payload.get('mode')=='optimize':return {'id':uuid.uuid4().hex,**source_parameters(payload['svg'])}
 if not isinstance(payload.get('target'),str):raise ValueError('Choose a target image.')
 if len(payload['target'])>2_500_000:raise ValueError('Target image is too large. Try a smaller image.')
 if payload.get('background','auto') not in ['auto','keep']:raise ValueError('Unsupported background mode.')
 started=time.perf_counter();scene=prepare(payload)
 return {'id':uuid.uuid4().hex,'scene':scene,'elapsedMs':round((time.perf_counter()-started)*1000,2)}

class handler(BaseHTTPRequestHandler):
 def respond(self,data,status=200):
  raw=json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
  if len(raw)>4_200_000:raw=b'{"error":"Result is too complex. Reduce the detail setting or simplify your SVG."}';status=422
  compress='gzip' in self.headers.get('Accept-Encoding','') and len(raw)>1024
  body=gzip.compress(raw,compresslevel=4) if compress else raw
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Vary','Accept-Encoding')
  if compress:self.send_header('Content-Encoding','gzip')
  self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def do_GET(self):self.respond({'service':'VectorDrifting','ready':True})
 def do_POST(self):
  origin=self.headers.get('Origin')
  if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.respond({'error':'Origin mismatch.'},403)
  if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.respond({'error':'JSON required.'},415)
  try:
   length=int(self.headers.get('Content-Length',0))
   if not 0<length<=MAX_BODY:return self.respond({'error':'Input must be smaller than 4 MB.'},413)
   data=json.loads(self.rfile.read(length));result=compute(data)
   self.respond(result)
  except (ValueError,TypeError,KeyError,UnicodeError) as exc:self.respond({'error':str(exc)},422)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception:
   logging.exception('Contour preparation failed')
   self.respond({'error':'This input could not be processed. Try simplifying the SVG or reducing detail.'},500)
