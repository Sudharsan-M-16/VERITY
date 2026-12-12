"""Submit one synthetic signed event to a loopback VERITY deployment."""

import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4


class NeverRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def submit(endpoint, key_id, raw):
    url = urlsplit(endpoint)
    if (url.scheme not in {"http", "https"} or url.hostname not in {"127.0.0.1", "::1", "localhost"}
            or url.username is not None or url.password is not None):
        raise ValueError("provide an HTTP or HTTPS loopback URL")
    event = json.loads(raw)
    secret = base64.b64decode(os.environ["VERITY_EVENT_SIGNING_SECRET"], validate=True)
    if len(secret) != 32:
        raise ValueError("VERITY_EVENT_SIGNING_SECRET must encode 32 bytes")
    timestamp, nonce = str(int(time.time())), str(uuid4())
    prefix = "\n".join(("verity-ingest-v1", key_id, event["tenantId"], event["source"], timestamp, nonce, ""))
    signature = hmac.new(secret, prefix.encode("utf-8") + raw, hashlib.sha256).hexdigest()
    request = Request(endpoint, data=raw, headers={"Content-Type": "application/json",
                      "X-Verity-Key": key_id, "X-Verity-Timestamp": timestamp,
                      "X-Verity-Nonce": nonce, "X-Verity-Signature": signature})
    with build_opener(ProxyHandler({}), NeverRedirect).open(request, timeout=15) as response:
        return response.status, response.read().decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("key_id")
    parser.add_argument("--url", default="http://127.0.0.1:8080/api/v1/signed-events")
    args = parser.parse_args()
    try:
        print(submit(args.url, args.key_id, args.event.read_bytes())[1])
    except ValueError as exc:
        parser.error(str(exc))
    except HTTPError as error:
        print(error.read().decode("utf-8"))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
