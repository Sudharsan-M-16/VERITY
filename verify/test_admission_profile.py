"""Check the benchmark's new refusal handling without weakening unknown outcomes."""
import io
import base64
import hashlib
import hmac
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
import json
from urllib.error import HTTPError
from email.message import Message
import unittest

from bench.run import queue_retry_after


class AdmissionProfileTest(unittest.TestCase):
    def test_signed_profile_preserves_raw_identity_and_uses_a_new_nonce(self):
        from bench.signed_request import submit
        captured = []
        raw = b'{"source":"PROCESSOR","tenantId":"demo-merchant-01","amountMinor":91}'
        secret = b"x" * 32
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                prefix = "\n".join(("verity-ingest-v1",self.headers["X-Verity-Key"],"demo-merchant-01",
                                     "PROCESSOR",self.headers["X-Verity-Timestamp"],self.headers["X-Verity-Nonce"],""))
                captured.append((self.path,body,self.headers["X-Verity-Nonce"],
                                 hmac.compare_digest(self.headers["X-Verity-Signature"],
                                    hmac.new(secret,prefix.encode()+body,hashlib.sha256).hexdigest())))
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b'{"eventId":"00000000-0000-0000-0000-000000000001"}')
        server = HTTPServer(("127.0.0.1",0),Handler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            key="fixture:demo-merchant-01:PROCESSOR:"+base64.b64encode(secret).decode()
            with patch.dict(os.environ,{"VERITY_SIGNING_KEYS":key}):
                url="http://127.0.0.1:"+str(server.server_port)
                for _ in range(2):
                    self.assertEqual(202,submit(url,json.loads(raw),raw,5)[0])
                with self.assertRaises(ValueError):
                    submit("http://example.test:80",json.loads(raw),raw,5)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
        self.assertEqual(2,len(captured))
        self.assertTrue(all(path=="/api/v1/signed-events" and body==raw and valid
                            for path,body,nonce,valid in captured))
        self.assertNotEqual(captured[0][2],captured[1][2])

    def test_actual_offers_must_explain_retries_and_elapsed_time(self):
        from bench.admission_evidence import validate_offers
        tenant = dict(accepted=2, ingest_seconds=2.25, target_events_per_second=10,
                      pressure=dict(offered_requests=3, rejections=1, start_ns=0, end_ns=2250000000))
        rows = [[0, 1, 10, 429], [100000000, 100000001, 110000000, 202],
                [0, 2000000011, 2100000000, 202]]
        observed = validate_offers(tenant, rows)
        self.assertEqual(observed["first_offers"], 2)
        self.assertEqual(observed["attempts"], 3)
        self.assertEqual(observed["offered_per_s"], 1.333)
        for broken in (rows[:2], [*rows, rows[-1]],
                       [*rows[:2], [0, 1900000011, 2000000000, 202]],
                       [*rows[:2], [0, 2000000011, 2100000000, 503]],
                       [rows[0], [1, 2, 3, 202], rows[2]],
                       [rows[0], [0, 2, 3, 202], rows[2]]):
            with self.subTest(trace=broken), self.assertRaises(ValueError):
                validate_offers(tenant, broken)

    def test_only_explicit_queue_refusals_have_safe_retry_guidance(self):
        def error(status, code, header):
            headers = Message()
            if header is not None:
                headers["Retry-After"] = header
            return HTTPError("http://127.0.0.1/events",status,"fixture",headers,
                             io.BytesIO(json.dumps({"code":code}).encode()))
        self.assertEqual(2,queue_retry_after(error(429,"QUEUE_PRESSURE","2")))
        for status in (401,403,409,500,503):
            with self.subTest(status=status):
                reply=error(status,"QUEUE_PRESSURE","2")
                self.assertIsNone(queue_retry_after(reply))
                self.assertEqual(0,reply.fp.tell())
        for code, header in (("STORAGE_UNAVAILABLE","2"),("OTHER","2"),("QUEUE_PRESSURE",None),
                             ("QUEUE_PRESSURE","0"),("QUEUE_PRESSURE","500")):
            with self.subTest(code=code,header=header), self.assertRaises(RuntimeError):
                queue_retry_after(error(429,code,header))
