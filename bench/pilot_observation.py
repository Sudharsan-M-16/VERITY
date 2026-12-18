"""Observe the bounded Windows/WSL pilot. All SQL targets a disposable project."""

import ctypes
import json
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time
from uuid import UUID

from bench.database_state import command

ACTIVITY = """
SELECT json_build_object(
  'at', clock_timestamp(), 'started', pg_postmaster_start_time(),
  'db_bytes', pg_database_size(current_database()),
  'deadlocks', (SELECT deadlocks FROM pg_stat_database WHERE datname=current_database()),
  'failures', (SELECT count(*) FROM work_failures),
  'tenants', (SELECT json_object_agg(tenant_id, counts) FROM (
    SELECT tenant_id, json_build_object(
      'done', count(*) FILTER (WHERE status='DONE'),
      'quarantine', count(*) FILTER (WHERE status='QUARANTINED'),
      'waiting', count(*) FILTER (WHERE status='WAITING'),
      'ready', count(*) FILTER (WHERE status IN ('READY','RETRY')),
      'oldest_s', coalesce(max(extract(epoch FROM clock_timestamp()-received_at))
                       FILTER (WHERE status<>'DONE'),0)
    ) counts FROM work_items JOIN source_events USING (tenant_id,event_id) GROUP BY tenant_id
  ) t)
);
"""


def headroom():
    memory = (ctypes.c_ulonglong * 8)()
    memory[0] = 64  # MEMORYSTATUSEX.dwLength and dwMemoryLoad
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise OSError("Windows memory unavailable")
    return {"windows_available": memory[2], "windows_free_disk": shutil.disk_usage(Path.cwd()).free}


def check_sample(sample, initial, progress):
    for os_name in ("windows", "wsl"):
        if sample[os_name + "_available"] < 1024**3 or sample[os_name + "_free_disk"] < 10 * 1024**3:
            raise RuntimeError("Host or WSL headroom below safety limit")
    if sample["db_bytes"] - initial["db_bytes"] > 4 * 1024**3 or initial["started"] != sample["started"]:
        raise RuntimeError("Database grew beyond budget or restarted")
    for tenant, values in (sample["tenants"] or {}).items():
        if values["quarantine"] or values["oldest_s"] > 120:
            raise RuntimeError("Quarantine or excessive work age")
        done, since = progress.get(tenant, (None, sample["observed_ns"]))
        if done != values["done"] or not (values["ready"] or values["waiting"]):
            progress[tenant] = (values["done"], sample["observed_ns"])
        elif sample["observed_ns"] - since >= 120_000_000_000:
            raise RuntimeError("No committed progress for a backlogged tenant")


class Observer:
    """Poll only outstanding receipt keys on one persistent, read-only psql connection."""

    def __init__(self, container, distro, seed):
        self.container, self.distro, self.seed = container, distro, seed
        self.responses = queue.Queue()

    def psql(self, tenant="demo-merchant-01"):
        return command(self.container, self.distro, self.seed, tenant) + ["-v", "ON_ERROR_STOP=1"]

    def sql(self, statement, tenant="demo-merchant-01", timeout=45):
        return subprocess.run(self.psql(tenant), input=statement, encoding="utf-8",
                              stdout=subprocess.PIPE, timeout=timeout, check=True).stdout.strip()

    def __enter__(self):
        self.client = subprocess.Popen(self.psql(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       encoding="utf-8", bufsize=1)

        def read():
            for line in self.client.stdout:
                self.responses.put(line)
            self.responses.put("")

        self.reader = threading.Thread(target=read, daemon=True)
        self.reader.start()
        self.client.stdin.write("SET default_transaction_read_only=on; SET statement_timeout='5s';\n")
        return self

    def observe(self, pending):
        # Both identifiers come from the synthetic response and our two fixed tenants.
        values = ",".join(f"('{tenant}','{UUID(event)}'::uuid)" for event, tenant in pending.items()
                          if tenant in ("demo-merchant-01", "demo-merchant-02"))
        self.client.stdin.write(
            "SELECT coalesce(json_agg(event_id),'[]') FROM work_items "
            f"WHERE status='DONE' AND (tenant_id,event_id) IN ({values});\n")
        self.client.stdin.flush()
        return json.loads(self.responses.get(timeout=7))

    def __exit__(self, *_):
        self.client.stdin.close()
        try:
            if self.client.wait(timeout=10):
                raise RuntimeError("Observer connection failed")
        except subprocess.TimeoutExpired:
            self.client.kill()
            self.client.wait()
            raise
        finally:
            self.reader.join(timeout=2)
            self.client.stdout.close()

    def sample(self, processes):
        def linux(*args):
            return subprocess.check_output(["wsl", "-d", self.distro, "--exec", *args],
                                           text=True, timeout=15)

        def db(path):
            return linux("docker", "exec", self.container, "cat", "/sys/fs/cgroup/" + path)

        sample = json.loads(self.sql(ACTIVITY, timeout=15))
        sample.update(observed_ns=time.perf_counter_ns(), **headroom())
        sample["wsl_available"] = int(linux("grep", "MemAvailable:", "/proc/meminfo").split()[1]) * 1024
        sample["wsl_free_disk"] = int(linux("df", "-Pk", "/var/lib/docker").splitlines()[-1].split()[3]) * 1024
        sample["db_cpu_us"] = int(dict(row.split() for row in db("cpu.stat").splitlines())["usage_usec"])
        sample["db_memory"] = int(db("memory.current"))
        ids = ",".join(str(proc.pid) for proc in processes)
        metrics = subprocess.check_output([
            "pwsh", "-NoProfile", "-Command",
            f"Get-Process -Id {ids} -ErrorAction Stop | "
            "Select-Object Id,CPU,WorkingSet64,PrivateMemorySize64 | ConvertTo-Json -Compress"
        ], text=True, timeout=15)
        by_id = {row["Id"]: row for row in json.loads(metrics)}
        for name, proc in zip(("api", "worker"), processes, strict=True):
            sample[name] = by_id[proc.pid]
        return sample
