"""Check the benchmark's new refusal handling without weakening unknown outcomes."""
import io
import json
from urllib.error import HTTPError
from email.message import Message
import unittest

from bench.run import queue_retry_after


class AdmissionProfileTest(unittest.TestCase):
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
