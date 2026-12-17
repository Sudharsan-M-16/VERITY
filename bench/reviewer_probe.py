"""Bounded maker-checker timing alongside a synthetic admission trial.

Only the disposable benchmark enables these fixture identities. The probe uses
HTTP for writes and a read-only query for current versions and observed backlog.
It never retries a review whose result is unknown.
"""
import base64
import json
import os
import subprocess
import time
from urllib.request import Request, urlopen
from uuid import uuid4

from bench import database_state
from scripts.demo import request


def post(url, path, role, value):
    password = os.environ["VERITY_" + role.upper() + "_PASSWORD"]
    headers = {"Authorization":"Basic "+base64.b64encode((role+":"+password).encode()).decode(),
               "Content-Type":"application/json"}
    req = Request(url+"/api/v1/"+path,data=json.dumps(value).encode(),headers=headers)
    start = time.perf_counter_ns()
    with urlopen(req,timeout=20) as response:
        body=json.load(response)
        if response.status!=200:raise ValueError("Reviewer probe rejected")
    return body,(time.perf_counter_ns()-start)/1e6


def prepare(url, container, distro, seed):
    prefix="reviewprobe-"+uuid4().hex[:12]
    command=database_state.command(container,distro,seed,"demo-merchant-01")
    def query(sql):
        raw=subprocess.check_output(command,input=sql,text=True,encoding="utf8").strip()
        return json.loads(raw) if raw else None
    proposals=[]
    for index in range(12):
        ref=prefix+"-"+str(index)
        sample=dict(schemaVersion=1,tenantId="demo-merchant-01",currency="INR",
                    occurredAt="2026-11-19T09:00:00Z",paymentRef=ref,attributes={})
        for suffix, source,kind,amount in [("order","MERCHANT","ORDER_CREATED",100),
                                           ("capture","PROCESSOR","CAPTURE",90)]:
            row=dict(sample,source=source,eventType=kind,amountMinor=amount,
                     sourceEventId=ref+"-"+suffix,sourceRecordId=ref+"-"+suffix)
            if kind=="ORDER_CREATED":row["orderRef"]=ref+"-order"
            status,receipt=request(url,"events","ingestor",json.dumps(row).encode())
            if status!=202:raise ValueError("Reviewer seed must be fresh")
        deadline=time.monotonic()+30
        version=None
        while time.monotonic()<deadline:
            version=query("SELECT to_jsonb(d.decision_id) FROM payment_decisions d WHERE tenant_id='demo-merchant-01' "
                          "AND payment_ref='"+ref+"' AND status='AMOUNT_MISMATCH' ORDER BY decision_id DESC LIMIT 1;")
            if version:break
            time.sleep(.1)
        if not version:raise ValueError("Reviewer seed did not process")
        key=str(uuid4())
        draft=dict(proposalId=key,expectedVersion=version,evidenceEventId=receipt["eventId"],
                   reason="Synthetic capture discrepancy")
        path="payments/"+ref+"/investigation/proposals"
        body,_=post(url,path,"analyst",draft)
        proposals.append((path+"/"+key+"/review",dict(expectedVersion=version,verdict="APPROVED",
                                                      reason="Synthetic comparison")))
    return proposals,query


def measure(url, prepared):
    proposals,query=prepared
    samples=[]
    # Offer workers a chance to admit the first batch before the first review.
    time.sleep(.5)
    for path,review in proposals:
        queue=query("SELECT jsonb_build_object('queued',count(*),'oldest_seconds',"
                    "coalesce(extract(epoch FROM clock_timestamp()-min(e.received_at)),0)) "
                    "FROM work_items w JOIN source_events e USING(tenant_id,event_id) "
                    "WHERE w.status IN ('READY','RETRY');")
        result,elapsed=post(url,path,"reviewer",review)
        if result["verdict"]!="APPROVED" or result["maker"]==result["reviewer"]:
            raise ValueError("Reviewer did not preserve maker-checker")
        samples.append(dict(http_ms=elapsed,**queue))
        time.sleep(.5)
    return samples
