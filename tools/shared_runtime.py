"""Read-only discovery first. No pip writes to an environment already in use."""
import base64
import hashlib
import importlib.metadata as meta
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]


def read_setting(path, key):
    try:
        value = json.loads(path.read_text(encoding="utf8"))[key]
        if isinstance(value, str) and Path(value).is_absolute():
            return Path(value)
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def user_locator():
    home = os.getenv("LOCALAPPDATA")
    return Path(home)/"Pandora"/"TrinityDev"/"runtime.json" if home else None


def resolve_shared(root):
    """Share development builds across extraction locations, including ZIPs."""
    override = os.getenv("PANDORA_SHARED_RUNTIME")
    if override:
        return Path(override).resolve()
    parent = root.parent
    grouped = parent.name.lower() in ("trinity", "trinty")
    usual = (parent.parent if grouped else parent)/"Shared_Runtime"
    locator = user_locator()
    saved = read_setting(locator, "root") if locator else None
    canonical = usual if grouped else parent/"PandoraApp"/"Shared_Runtime"
    for folder in dict.fromkeys((saved, canonical, usual)):
        if not folder:
            continue
        env = folder/"Environments"
        python = read_setting(env/"trinity311.json", "python")
        if python and python.is_file():
            return folder
        if any((p.parent/"Scripts/python.exe").is_file() for p in env.glob("*/ready")):
            return folder
    # Keep existing caches, even if the previous installation was interrupted.
    if usual.is_dir() or grouped or parent.name.lower()=="pandoraapp":
        return usual
    if (parent/"PandoraApp").is_dir():
        return canonical
    return locator.parent/"Shared_Runtime" if locator else usual


def remember_shared(folder):
    locator = user_locator()
    if not locator or os.getenv("PANDORA_SHARED_RUNTIME") or os.getenv("PANDORA_DEV_PYTHON"):
        return
    if read_setting(locator, "root") == folder:
        return
    try:
        locator.parent.mkdir(parents=True, exist_ok=True)
        temp=locator.with_suffix("."+uuid.uuid4().hex)
        temp.write_text(json.dumps({"root":str(folder)}), encoding="utf8")
        os.replace(temp,locator)
    except OSError as exc:
        print("No se pudo recordar la carpeta compartida:",exc)


SHARED=resolve_shared(ROOT)
ENV=SHARED/"Environments"
MODELS={"babble_205.onnx":"72948692344373d6e764b6e18815cf29b1389faf4c4d2544684076c67930b884",
        "ritnet_original_fp16.onnx":"a78496ee79ef299070a1eef5c18c5330d93c63725bb1676a974b5e49de09d9be"}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256")


def share_models():
    for name,expected in MODELS.items():
        local=ROOT/"runtime/models"/name
        shared=SHARED/"Models"/expected/name
        shared.parent.mkdir(parents=True,exist_ok=True)
        if digest(local).hexdigest()!=expected:
            raise ValueError("Integridad del modelo local: "+name)
        try:
            if not shared.exists():
                os.link(local,shared)
            if digest(shared).hexdigest()!=expected:
                raise ValueError("Integridad del modelo compartido: "+name)
            if not local.samefile(shared):
                temp=local.with_suffix("."+uuid.uuid4().hex)
                os.link(shared,temp)
                os.replace(temp,local)
            print("Modelo compartido:",name,flush=True)
        except OSError as exc:
            print("Se conserva el modelo local verificado:",name,exc)


def verify():
    if sys.version_info[:2]!=(3,11) or sys.maxsize<=2**32 or sys.prefix==sys.base_prefix:
        return 1
    try:
        reqs=(ROOT/"requirements-trinity-runtime.txt").read_text().splitlines()
        for line in reqs+["onnxruntime-gpu==1.23.2"]:
            if not line or line.startswith("#"):
                continue
            name=line.split(">=")[0].split("==")[0]
            ver=meta.version(name)
            if "==" in line and ver!=line.split("==")[1]:
                return 1
            if ">=" in line and tuple(map(int,ver.split(".")[:2]))<tuple(map(int,line.split(">=")[1].split("."))):
                return 1
        key=hashlib.sha256(sys.prefix.encode()).hexdigest()[:20]
        cache=ENV/(key+".verified.json")
        old=json.loads(cache.read_text()) if cache.exists() else {}
        verified={}
        for pkg in ("onnxruntime-gpu","nvidia-cublas-cu12","nvidia-cudnn-cu12","nvidia-cuda-runtime-cu12"):
            dist=meta.distribution(pkg)
            print(pkg,dist.version,flush=True)
            files=[f for f in dist.files or () if f.suffix in (".dll",".pyd")]
            if not files:
                return 1
            for f in files:
                p=Path(f.locate())
                if not f.hash or f.hash.mode!="sha256":
                    return 1
                stat=p.stat()
                fingerprint=[stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_ino,f.hash.value]
                if old.get(str(p))!=fingerprint:
                    data=base64.urlsafe_b64encode(digest(p).digest()).decode().rstrip("=")
                    if data!=f.hash.value:
                        return 1
                verified[str(p)]=fingerprint
        cache.write_text(json.dumps(verified))
    except (OSError,meta.PackageNotFoundError,ValueError) as exc:
        print("Entorno no utilizable:",exc)
        return 1
    from check_trinity_environment import main
    return main()


def run(py,*args):
    return subprocess.run([str(py),"-B",*args],cwd=ROOT).returncode


def import_environment(py):
    """Create a separate prefix on NTFS. Shared wheel files are immutable to the launcher."""
    source=py.parent.parent
    if source.is_relative_to(ENV) or source.drive.lower()!=ENV.drive.lower():
        return py
    ident=hashlib.sha256(str(source).encode()).hexdigest()[:12]
    target=ENV/("trinity311_"+ident)
    python=target/"Scripts/python.exe"
    if target.exists():
        if (target/"ready").exists() and run(python,__file__,"--verify")==0:
            return python
        return py
    try:
        if run(py,"-m","venv","--without-pip",str(target)):
            return py
        # No rewritten launcher or Scripts folder from the older installation.
        # Copy small mutable metadata. Never overwrite a file from the source.
        stats={"links":0,"linked_bytes":0,"metadata_bytes":0}
        def link(src,dst):
            f=Path(src)
            size=f.stat().st_size
            if f.suffix.lower() in (".dll",".pyd",".lib",".exe") or size>=1024*1024:
                os.link(src,dst)
                stats["links"]+=1
                stats["linked_bytes"]+=size
            else:
                shutil.copyfile(src,dst)
                stats["metadata_bytes"]+=size
            return dst
        shutil.copytree(source/"Lib/site-packages",target/"Lib/site-packages",
                        ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.pyo"),
                        copy_function=link,dirs_exist_ok=True)
        if run(python,__file__,"--verify") or run(python,"tools/diagnose_trinity_engines.py"):
            return py
        (target/"ready").write_text(json.dumps(stats))
        print("Entorno compartido validado",stats,flush=True)
        return python
    except (OSError,shutil.Error) as exc:
        print("Se reutiliza el entorno existente",str(exc)[:160])
        return py


def engine_signature(py):
    """Fingerprint only after --verify and both model integrity checks passed."""
    py=Path(py).resolve()
    prefix=py.parent.parent
    key=hashlib.sha256(str(prefix).encode()).hexdigest()[:20]
    inventory=ENV/(key+".verified.json")
    files=[inventory,py,ROOT/"requirements-trinity-runtime.txt",ROOT/"tools/diagnose_trinity_engines.py",
           ROOT/"pandora/trinity/ritnet_inference.py",ROOT/"pandora/trinity/classic_roi.py",
           ROOT/"pandora/tracking/providers/babble_205_provider.py",ROOT/"pandora/trinity/gpu_runtime.py"]
    fingerprint=hashlib.sha256(json.dumps(MODELS,sort_keys=True).encode())
    for f in files:
        fingerprint.update(digest(f).digest())
    driver=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/nvcuda.dll"
    if driver.is_file():
        info=driver.stat()
        fingerprint.update(str((info.st_size,info.st_mtime_ns)).encode())
    return ENV/(key+".engines-ok"),fingerprint.hexdigest()


def check_engines(py,force=False):
    try:
        stamp,signature=engine_signature(py)
    except OSError:
        return run(py,"tools/diagnose_trinity_engines.py")
    if not force and stamp.is_file() and stamp.read_bytes()==signature.encode():
        print("Prueba de motores vigente. Usa --check para repetirla.",flush=True)
        return 0
    # A failed explicit check must also invalidate a previously successful one.
    stamp.write_bytes(b"")
    print("Probando Babble, RITNet CUDA y Classic. El primer inicio puede tardar.",flush=True)
    rc=run(py,"tools/diagnose_trinity_engines.py")
    if not rc:
        stamp.write_bytes(signature.encode())
    return rc


def prepare():
    print("Entorno compartido:",SHARED,flush=True)
    for sub in ("Python","Environments","Package_Cache","Models"):
        (SHARED/sub).mkdir(parents=True,exist_ok=True)
    share_models()
    registry=ENV/"trinity311.json"
    candidates=[os.getenv("PANDORA_DEV_PYTHON"),read_setting(registry,"python")]
    candidates.extend([ROOT/".venv/dev311/Scripts/python.exe",
                       ROOT.parent/"PandoraTrinity_DevFix14_JEOHybrid_CPU/.venv/dev311/Scripts/python.exe"])
    candidates.extend(ROOT.parent.parent / name / "PandoraTrinity_DevFix14_JEOHybrid_CPU/.venv/dev311/Scripts/python.exe"
                      for name in ("Trinty", "Trinity"))
    candidates.extend(p for p in ENV.glob("*/Scripts/python.exe") if (p.parent.parent/"ready").is_file())
    for path in dict.fromkeys(map(str,filter(None,candidates))):
        py=Path(path)
        if py.is_absolute() and py.is_file() and run(py,__file__,"--verify")==0:
            print("Se reutiliza el entorno instalado. Sin descargas.",flush=True)
            break
    else:
        # Always provision a fresh directory on mismatch. pip's cache is shared.
        if "--offline" in sys.argv:
            print("No se encontró un entorno compatible. Instalación desactivada.")
            return 1
        print("Sin entorno compatible. Se instalarán las dependencias en",ENV,flush=True)
        target=ENV/("trinity311_"+uuid.uuid4().hex[:12])
        launcher=[sys.executable] if sys.version_info[:2]==(3,11) else ["py","-3.11"]
        subprocess.run([*launcher,"-m","venv",str(target)],check=True)
        py=target/"Scripts/python.exe"
        if run(py,"-m","pip","install","--cache-dir",str(SHARED/"Package_Cache"),
               "-r","requirements-trinity-runtime.txt","-r","requirements-trinity-gpu.txt") or run(py,__file__,"--verify"):
            raise RuntimeError("Entorno nuevo no validado")
        (target/"ready").write_text("installed")
    if check_engines(py,force="--check" in sys.argv or "--import" in sys.argv):
        raise RuntimeError("Falló la prueba de motores. Se conserva el registro anterior.")
    if "--import" in sys.argv:
        py=import_environment(py)
    tmp=registry.with_suffix("."+uuid.uuid4().hex)
    tmp.write_text(json.dumps({"python":str(py),"arch":platform.machine()}))
    os.replace(tmp,registry)
    remember_shared(SHARED)
    print("Python verificado:",py)
    if "--check" not in sys.argv and input("Iniciar Pandora ahora? [S/N] ").strip().lower()=="s":
        return run(py,"main.py")
    return 0


if __name__=="__main__":
    sys.exit(verify() if "--verify" in sys.argv else prepare())

