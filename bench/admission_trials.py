"""Run bounded admission comparisons sequentially with fresh retained fixtures.

Requires Windows PowerShell 7, Fedora WSL Docker, pinned local images and the
existing 1,000-payment two-tenant input. No publishing, pruning or installation.
"""
import argparse
from datetime import datetime, timezone
import ipaddress
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

MODES = ('disabled', 'shared', 'tenant', 'combined')
ROOT=Path(__file__).resolve().parents[1]


def preflight(distro, subnet):
    query="[long](Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"
    listeners = "[bool]([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object Port -eq 59031)"
    # WSL's loopback relay can outlive a just-stopped stack for a few seconds.
    # Wait only for an observed free port. Never stop another listener.
    for attempt in range(6):
        result = subprocess.check_output(["powershell","-NoProfile","-Command",listeners],text=True).strip()
        if result == "False":
            break
        if result != "True" or attempt == 5:
            raise RuntimeError("Qualification port 59031 is in use or availability is unknown")
        time.sleep(2)
    windows_kib=int(subprocess.check_output(["powershell","-NoProfile","-Command",query],text=True).strip())
    if windows_kib < 2*1024**2 or shutil.disk_usage(ROOT).free < 10*1024**3:
        raise RuntimeError("Insufficient measured host headroom for another fixture")
    script=r"""
import ipaddress,json,subprocess,sys
net=ipaddress.ip_network(sys.argv[1])
ids=subprocess.check_output(['docker','network','ls','-q'],text=True).split()
existing=json.loads(subprocess.check_output(['docker','network','inspect',*ids],text=True))
for entry in existing:
 for cfg in entry['IPAM'].get('Config') or []:
  if cfg.get('Subnet') and net.overlaps(ipaddress.ip_network(cfg['Subnet'])):
   raise SystemExit('Network overlaps retained data')
active=subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True).split()
if active:raise SystemExit('Another active stack needs resource assessment first')
mem=dict(line.split(':',1) for line in open('/proc/meminfo'))
available=int(mem['MemAvailable'].strip().split()[0])
if available<2*1024**2:raise SystemExit('WSL memory headroom unavailable')
print(json.dumps({'subnet':str(net),'wsl_available_kib':available,'active_containers':active}))
"""
    wsl=json.loads(subprocess.check_output(["wsl","-d",distro,"--","python3","-c",script,subnet],text=True))
    return dict(windows_available_kib=windows_kib,disk_free_bytes=shutil.disk_usage(ROOT).free,**wsl)


def main(args):
    manifest=json.loads((args.input/"manifest.json").read_bytes())
    if manifest.get("logical_payments")!=1000 or manifest.get("tenant_topology") not in ("balanced","dominant"):
        raise ValueError("Expected the reviewed two-tenant 1,000-payment input")
    if not re.fullmatch("[a-z0-9-]{1,35}",args.name):
        raise ValueError("Use a short evidence name")
    if not re.fullmatch("[0-9a-f]{40}",args.revision) or not all(
        re.fullmatch("sha256:[0-9a-f]{64}",s) for s in (args.image,args.database_image)):
        raise ValueError("Use exact source and local image identities")
    if not 1<=args.trials<=3 or not 1<=args.first_subnet<=253-4*args.trials:
        raise ValueError("Bounded comparison permits one to three rounds and unused /24s")
    if len(set(args.modes)) != len(args.modes):
        raise ValueError("Repeated modes must be separate rounds")
    folder=ROOT/".local"/args.name
    folder.mkdir(exist_ok=False)
    source=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    plan=[]
    for trial in range(1,args.trials+1):
        # Alternate direction to expose systematic order effects across rounds.
        for mode in (args.modes if trial % 2 else reversed(args.modes)):
            subnet=f"10.111.{args.first_subnet+len(plan)}.0/24"
            command=["pwsh","-NoProfile","-File","scripts/run-container-workload.ps1",
                "-InputDirectory",str(args.input.resolve()),"-ReleaseRevision",args.revision,
                "-ReleaseImage",args.image,"-DatabaseImage",args.database_image,
                "-Distro",args.distro,"-NetworkSubnet",subnet,"-HttpPort","59031",
                "-ProfileConcurrent","-ProfileIntervalSeconds","1","-EventsPerSecond","300",
                "-HttpBatch","1","-WorkerBatch","8","-Workers","1" if args.backlog else "2","-Clients","8",
                "-CompletionTimeoutSeconds","300","-AdmissionMode",mode,"-ProfileGates"]
            if args.backlog:
                # Poll at most 32 records per cycle. 500 ms between polls caps
                # service below the observed two-tenant arrival rate.
                command.extend(["-WorkerPollMs","500"])
            plan.append(dict(trial=trial,mode=mode,subnet=subnet,command=command))
    (folder/"plan.json").write_text(json.dumps(dict(source=source,plan=plan),indent=2))
    for item in plan:
        number=plan.index(item)+1
        report=folder/f"{number:02}-{item['mode']}.json"
        data=dict(started=datetime.now(timezone.utc).isoformat(),source=source,
                  preflight=preflight(args.distro,item["subnet"]),**item)
        report.write_text(json.dumps(data,indent=2))
        logfile=report.with_suffix(".log")
        print(f"Starting {number}/{len(plan)} {item['mode']} round {item['trial']}",flush=True)
        with logfile.open("xb") as output:
            result=subprocess.run(item["command"],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT)
        data.update(finished=datetime.now(timezone.utc).isoformat(),exit=result.returncode)
        report.write_text(json.dumps(data,indent=2))
        print(f"Finished {number}/{len(plan)} exit {result.returncode}",flush=True)
        if result.returncode:
            raise RuntimeError("Trial failed. Preserve logs and inspect "+str(logfile))
    print("All trials completed. Compare oracle, timing, queue, review and resource evidence before accepting.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--revision",required=True)
    parser.add_argument("--image",required=True)
    parser.add_argument("--database-image",required=True)
    parser.add_argument("--distro",default="FedoraLinux-42")
    parser.add_argument("--first-subnet",type=int,required=True)
    parser.add_argument("--trials",type=int,default=3)
    parser.add_argument("--modes",nargs="+",choices=MODES,default=MODES,
                        help="Select only missing modes when resuming an interrupted round in a fresh directory.")
    parser.add_argument("--backlog",action="store_true",
                        help="One slow-polling worker and nested gate SQL timing. Keep separate from normal trials.")
    parser.add_argument("--name",required=True)
    main(parser.parse_args())
