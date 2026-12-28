"""Internal source review. Never packages, signs or publishes files."""
import argparse
from hashlib import sha256
import ast
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = {"EULA": 13, "TERMS": 10, "IVY_USAGE_POLICY": 12, "DIY_SAFETY": 10, "PRIVACY": 7}
TARGETS = {"ES": "TERMINOS_NEW_HORIZONS_ES.txt", "EN": "TERMS_NEW_HORIZONS_EN.txt"}


def digest(data):
    return sha256(data).hexdigest()


def legal(root, sync=False):
    errors, hashes = [], {}
    for lang, legacy in TARGETS.items():
        sections = []
        for key, count in DOCUMENTS.items():
            p = root / "legal" / f"{key}_{lang}.txt"
            body = p.read_text(encoding="utf-8-sig").strip()
            nums = re.findall(r"^(\d+)\. ", body, re.M)
            if (nums != [str(i) for i in range(1, count + 1)] or
                    "PANDORA TRINITY" not in body or re.search(r"1\.5\.3|New Horizons|Pandora.s Wave", body, re.I)):
                errors.append(f"legal_text:{p.name}")
            hashes[p.name] = digest(p.read_bytes())
            sections.append(body)
        combined = ("\n\n" + "-" * 62 + "\n\n").join(sections) + "\n"
        for p in (root / "legal" / f"LEGAL_REVIEW_{lang}.txt", root / "installer" / legacy):
            if sync and not errors:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(combined.encode("utf-8"))
            if not p.exists() or p.read_text(encoding="utf-8-sig") != combined:
                errors.append(f"legal_copy:{p.name}")
    return errors, hashes


def restricted(path):
    path = path.lower()
    return (path.startswith(("firmware/", "pandora/firmware/", "runtime/live2d/", "assets/live2d/",
                             "frameworkshaders/", "native/live2d/", "docs/labs/", "docs/archive/",
                             "docs/trinity/validacion", "docs/trinity/contexto_work", "build/store/stage/"))
            or path.endswith((".ino", ".bin", ".pfx", ".pem", ".key", ".moc3", ".h5", ".mp4",
                              ".log", ".jsonl", ".pandora", ".zip", ".msix", ".mjpeg", ".pdb"))
            or path.startswith("runtime/models/") and path not in {
                "runtime/models/babble_205.onnx", "runtime/models/ritnet_original_fp16.onnx"}
            or Path(path).name in {".env", "ivy_ota.py", "usb_factory_flasher.py", "ivy_live2d_stage.py"})


def previous_material(reference):
    """Check for exact copies of the retired value without storing or printing it."""
    if reference is None:
        return ()
    tree = ast.parse((reference / "pandora/firmware/ivy_ota.py").read_bytes())
    values = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              and getattr(n.targets[0], "id", "") == "OTA_LOCAL_KEY"]
    if len(values) != 1 or not isinstance(values[0], str) or len(values[0]) < 8:
        raise ValueError("Unexpected format in the private reference")
    return tuple(values[0].encode(enc) for enc in ("utf-8", "utf-16-le", "utf-16-be"))


def audit(root=ROOT, sync=False, reference=None):
    material = previous_material(reference)
    errors, hashes = legal(root, sync)
    data = json.loads((root / "docs/release/inputs.json").read_text(encoding="utf-8"))
    expected = dict(data["unity"])
    for dist in data["python_env"].values():
        expected.update(dist["licenses"])
    for model in data["models"]:
        if model["ruta"].startswith("runtime/"):
            expected[model["ruta"]] = model["sha256"]
    for path, value in data["reviewed_files"].items():
        expected[path] = value
    for rel, fingerprint in expected.items():
        p = root / rel
        if not p.is_file() or digest(p.read_bytes()) != fingerprint:
            errors.append(f"digest:{rel}")
    for p in (root / "requirements.txt", root / "requirements-trinity-runtime.txt",
              root / "requirements-trinity-gpu.txt"):
        if re.search(r"^\s*esptool\b", p.read_text(encoding="utf-8"), re.M | re.I):
            errors.append(f"factory_dependency:{p.name}")
    manifest = root / "build/store/AppxManifest.template.xml"
    text = manifest.read_text(encoding="utf-8")
    ElementTree.fromstring(text)
    if not all(x in text for x in ("@@IDENTITY_NAME@@", "@@PUBLISHER@@", "@@VERSION@@", "Pandora Trinity")):
        errors.append("manifest_template")
    # A source inventory is deliberately not an allowlist for a public binary.
    files = 0
    local_paths = []
    for p in sorted(root.rglob("*")):
        if "__pycache__" in p.parts or ".git" in p.parts:
            continue
        if p.is_symlink():
            errors.append("link:" + p.relative_to(root).as_posix())
            continue
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        files += 1
        if restricted(rel):
            errors.append("restricted:" + rel)
        raw = p.read_bytes()
        if material and any(val in raw for val in material):
            errors.append("retired_material:" + rel)
        if rel.startswith(("runtime/", "unity/", "config/", "assets/")):
            if re.search(rb"(?i)[a-z]:[\\/]users[\\/](?!public[\\/])[^\\/\x00\r\n]+[\\/]|[a-z]:[\\/]codex[\\/]\d{4}-\d\d-\d\d[\\/]", raw):
                local_paths.append(rel)
    errors.extend("private_path:" + name for name in local_paths)
    return {"review": "R15 RC1", "retired_material_checked": bool(material), "source_files": files, "verified_inputs": len(expected),
            "legal_sha256": hashes, "errors": errors}


def pending(root, channel, hashes):
    policy = json.loads((root / "docs/release/status.json").read_text(encoding="utf-8"))
    out = []
    if (root / "legal/DO_NOT_SUBMIT_UNTIL_LEGAL_APPROVAL.txt").exists():
        out.append("legal_hold")
    if policy.get("approved_legal_sha256") != hashes:
        out.append("unapproved_texts")
    for p in (root / "legal").glob("*_??.txt"):
        if re.search(r"BORRADOR|DRAFT|PENDIENTE DE REVISIÓN|PENDING LEGAL", p.read_text(encoding="utf-8"), re.I):
            out.append("draft_texts")
            break
    for group in ("both", channel):
        entries = policy.get(group)
        if not isinstance(entries, dict) or not entries:
            out.append("missing_review:" + group)
            continue
        for item, evidence in entries.items():
            if not isinstance(evidence, str) or not evidence.strip():
                out.append(item)
    return sorted(set(out))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="Update combined ES/EN documents")
    parser.add_argument("--channel", choices=("store", "github"), help="Fail if review is pending")
    parser.add_argument("--reference", type=Path, help="Path to private R14.5 source for a local comparison")
    args = parser.parse_args()
    report = audit(sync=args.sync, reference=args.reference)
    channels = [args.channel] if args.channel else ["store", "github"]
    report["pending"] = {s: pending(ROOT, s, report["legal_sha256"]) for s in channels}
    if not report["retired_material_checked"]:
        for gaps in report["pending"].values():
            gaps.append("retired_material_not_checked")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["errors"]:
        return 1
    if args.channel and any(report["pending"].values()):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
