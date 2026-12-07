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
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4


class NeverRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("key_id")
    parser.add_argument("--url", default="http://127.0.0.1:8080/api/v1/signed-events")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if (url.scheme not in {"http", "https"} or url.hostname not in {"127.0.0.1", "::1", "localhost"}
            or url.username is not None or url.password is not None):
        parser.error("provide an HTTP or HTTPS loopback URL")
    raw = args.event.read_bytes()
    event = json.loads(raw)
    secret = base64.b64decode(os.environ["VERITY_EVENT_SIGNING_SECRET"], validate=True)
    if len(secret) != 32:
        parser.error("VERITY_EVENT_SIGNING_SECRET must encode 32 bytes")
    timestamp, nonce = str(int(time.time())), str(uuid4())
    prefix = "\n".join(("verity-ingest-v1", args.key_id, event["tenantId"], event["source"], timestamp, nonce, ""))
    signature = hmac.new(secret, prefix.encode("utf-8") + raw, hashlib.sha256).hexdigest()
    request = Request(args.url, data=raw, headers={"Content-Type": "application/json",
                      "X-Verity-Key": args.key_id, "X-Verity-Timestamp": timestamp,
                      "X-Verity-Nonce": nonce, "X-Verity-Signature": signature})
    try:
        with build_opener(NeverRedirect).open(request, timeout=15) as response:
            print(response.read().decode("utf-8"))
    except HTTPError as error:
        print(error.read().decode("utf-8"))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
