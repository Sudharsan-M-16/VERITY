"""Signed loopback intake for an admission experiment, with no password hashing per event."""
import base64
import hashlib
import hmac
from http.client import HTTPConnection
import io
import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from uuid import uuid4


def submit(url, event, raw, timeout):
    origin=urlsplit(url)
    if origin.scheme!="http" or origin.hostname!="127.0.0.1" or origin.path or origin.username or not origin.port:
        raise ValueError("The isolated capacity fixture must be an explicit loopback HTTP origin")
    matches=[]
    for entry in os.environ.get("VERITY_SIGNING_KEYS","").split(";"):
        parts=entry.split(":")
        if len(parts)==4 and parts[1:3]==[event["tenantId"],event["source"]]:
            matches.append(parts)
    if len(matches)!=1:
        raise ValueError("Exactly one scoped benchmark signing key is required")
    identifier,tenant,source,encoded=matches[0]
    secret=base64.b64decode(encoded,validate=True)
    if len(secret)!=32:raise ValueError("Expected a 256-bit signing key")
    timestamp,nonce=str(int(time.time())),str(uuid4())
    prefix="\n".join(("verity-ingest-v1",identifier,tenant,source,timestamp,nonce,"")).encode()
    signature=hmac.new(secret,prefix+raw,hashlib.sha256).hexdigest()
    conn=HTTPConnection(origin.hostname,origin.port,timeout=timeout)
    try:
        conn.request("POST","/api/v1/signed-events",raw,headers={
            "Content-Type":"application/json","X-Verity-Key":identifier,
            "X-Verity-Timestamp":timestamp,"X-Verity-Nonce":nonce,"X-Verity-Signature":signature})
        response=conn.getresponse()
        body=response.read(65536)
        if response.status not in (200,202):
            raise HTTPError(url+"/api/v1/signed-events",response.status,"Signed admission",response.headers,io.BytesIO(body))
        return response.status,json.loads(body)
    finally:
        conn.close()
