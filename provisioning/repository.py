"""Provision pinned ProjectDiscovery command-line tools. Never executes the managed tools."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

LOCK = json.loads(Path(__file__).with_name("tools.lock.json").read_text())
ARCH = {"x86_64":"amd64", "aarch64":"arm64"}.get(platform.machine())
ROOT = Path("/repo") / f"linux-{ARCH}"


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(spec):
    binary = ROOT / "bin" / spec["command"]
    if not binary.is_symlink():
        return ("unmanaged" if binary.exists() else "missing"), None
    try:
        path = binary.resolve(strict=True)
        if path.parent.parent != ROOT / "objects":
            return "unmanaged", None
        info = json.loads(path.with_name("receipt.json").read_text())
        if (info["commit"] == spec["commit"] and info["command"] == spec["command"]
                and info["architecture"] == ARCH and os.access(path,os.X_OK)
                and info["sha256"] == checksum(path)):
            return "ready", info
    except (OSError, ValueError, KeyError):
        pass
    return "needs-repair", None


def download(spec, binary, work):
    stem = spec["archive"]
    archive = f'{stem}_{spec["version"]}_linux_{ARCH}.zip'
    url = f'https://github.com/projectdiscovery/{spec["repo"]}/releases/download/v{spec["version"]}/{archive}'
    bundle = work / "release.zip"
    with urlopen(url,timeout=120) as response, bundle.open("wb") as out:
        shutil.copyfileobj(response,out)
    if checksum(bundle) != spec["sha256"][ARCH]:
        raise ValueError(f"upstream archive checksum mismatch for {archive}")
    with ZipFile(bundle) as package:
        member = next((x for x in (spec["command"],stem) if x in package.namelist()),None)
        if not member:
            raise ValueError(f"command missing from {archive}")
        with package.open(member) as src, binary.open("wb") as dst:
            shutil.copyfileobj(src,dst)


def build(spec, binary, work):
    source = work / "source"
    subprocess.run(["git","init","--quiet",source],check=True)
    url = f'https://github.com/projectdiscovery/{spec["repo"]}.git'
    subprocess.run(["git","fetch","--quiet","--depth=1",url,spec["commit"]],cwd=source,check=True)
    subprocess.run(["git","checkout","--quiet","--detach",spec["commit"]],cwd=source,check=True)
    subprocess.run(["go","build","-mod=readonly","-trimpath","-o",binary,"./"+spec["package"]],
                   cwd=source,check=True)


def publish(name, spec, method):
    if method == "ensure":
        state, info = inspect(spec)
        if state == "ready":
            return "reused", info
    objects = ROOT / "objects"
    links = ROOT / "bin"
    for folder in (objects,links,ROOT/"locks"):
        folder.mkdir(parents=True,exist_ok=True)
    with (ROOT/"locks"/name).open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state, info = inspect(spec)
        if state == "unmanaged":
            raise ValueError(f"existing unmanaged entry at {links/spec['command']}")
        if state == "ready" and (method == "ensure" or info["method"] == method):
            return "reused", info
        selected = "build" if method == "build" else "download"
        with tempfile.TemporaryDirectory(dir=objects) as staging, tempfile.TemporaryDirectory() as tmp:
            binary = Path(staging)/spec["command"]
            (build if selected=="build" else download)(spec,binary,Path(tmp))
            binary.chmod(0o755)
            digest = checksum(binary)
            receipt = dict(command=spec["command"],repo=spec["repo"],version=spec["version"],
                           commit=spec["commit"],architecture=ARCH,method=selected,sha256=digest)
            (Path(staging)/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
            # Publish the new generation only once both the executable and receipt exist.
            generation = Path(tempfile.mkdtemp(prefix=name+"-",dir=objects))
            for item in Path(staging).iterdir():
                item.rename(generation/item.name)
            # Workers follow the published path to the binary and its receipt.
            # Only the owner needs to list or change this directory.
            generation.chmod(0o711)
            link = Path(staging)/"link"
            link.symlink_to(Path("..")/"objects"/generation.name/binary.name)
            link.replace(links/binary.name)
        return selected, receipt


def audit(name, action, status, **details):
    print(json.dumps(dict(gym_audit=1,reviewer="execution auditor",action="provision tool",
                          status=status,detail=dict(tool=name,operation=action,**details))),
          file=sys.stderr,flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("status","download","build","ensure"))
    parser.add_argument("tools",nargs="*")
    args = parser.parse_args()
    if ARCH is None:
        parser.error("the gym tool repository supports Linux amd64 and arm64")
    if not args.tools and args.action != "status":
        parser.error("select a tool or explicitly select all")
    names = list(LOCK) if args.tools in ([],["all"]) else list(dict.fromkeys(args.tools))
    if unknown := set(names)-LOCK.keys():
        parser.error("unknown tool: "+", ".join(sorted(unknown)))
    failures = 0
    if args.action == "status":
        print("SPECIALIST         VERSION    REPOSITORY   METHOD     EXECUTABLE   (host PATH is unverified)")
    for name in names:
        spec = LOCK[name]
        try:
            audit(name,args.action,"start")
            if args.action == "status":
                state, receipt = inspect(spec)
                print(f'{name:18} {spec["version"]:10} {state:12} {receipt["method"] if receipt else "-":10} bin/{spec["command"]}   host={"present" if spec["command"] in os.environ.get("GYM_HOST_COMMANDS","").split() else "absent"}',flush=True)
            else:
                state, receipt = publish(name,spec,args.action)
                print(f'{name}: {state} (v{spec["version"]})',file=sys.stderr)
            audit(name,args.action,"pass",state=state,version=spec["version"],
                  digest=receipt["sha256"] if receipt else None)
        except Exception as exc:
            audit(name,args.action,"error",reason=str(exc))
            failures += 1
            print(f"{name}: {exc}",file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
