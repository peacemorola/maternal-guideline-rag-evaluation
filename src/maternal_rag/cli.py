"""A small command-line entry point for reviewers and reproducible runs."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, shutil, uuid, sys
from .artifacts import validate, prefill_file, sha256

GENERATOR_ID = "Qwen/Qwen2.5-1.5B-Instruct"
GENERATOR_REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
EMBEDDING_ID = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"

def new_run(root, label):
    directory = root / "runs" / (label + "_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8])
    directory.mkdir(parents=True, exist_ok=False)
    return directory

def bundle_inputs(root, destination):
    destination.mkdir(parents=True, exist_ok=True)
    sources = {
        "chunks_v2.jsonl": root / "data/processed/chunks_v2.jsonl",
        "corpus_manifest.json": root / "data/processed/corpus_manifest.json",
        "test_set_30_DRAFT_v2.csv": root / "data/test_set_30_DRAFT_v2.csv",
        "question_provenance_v2.json": root / "data/question_provenance_v2.json",
        "systems.py": Path(__file__).with_name("systems.py"),
    }
    for name, source in sources.items():
        if not source.exists():
            raise FileNotFoundError("Missing " + str(source) + ". Run the prepare command with the source PDF first.")
        target = destination / name
        if target.exists() and sha256(target) != sha256(source):
            raise ValueError("Existing run input differs: " + name + ". Use a fresh run.")
        if not target.exists():
            shutil.copyfile(source, target)
    return destination

def make_pilot(root, run_dir, generator=False):
    from .systems import PilotAssistant
    inputs = bundle_inputs(root, run_dir / "input")
    pilot = PilotAssistant(inputs / "chunks_v2.jsonl", run_dir / "runtime")
    if generator:
        pilot.load_embeddings(EMBEDDING_ID, EMBEDDING_REVISION)
        pilot.load_generator(GENERATOR_ID, GENERATOR_REVISION, max_new_tokens=256)
        import torch
        dtypes = {p.dtype for p in pilot.generator.parameters() if p.is_floating_point()}
        if dtypes != {torch.float32}:
            raise RuntimeError("Expected all generator parameters in float32.")
    return pilot, inputs

def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Fixed-source maternal-health retrieval research pilot; not a medical tool.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root (default: current folder)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Validate and describe the recorded artifacts, without model downloads")
    prep = sub.add_parser("prepare", help="Verify the source PDF and restore page text/footnotes")
    prep.add_argument("--pdf", type=Path, required=True)
    evaluate = sub.add_parser("evaluate", help="Compute page-level hit@3; no generator is loaded")
    evaluate.add_argument("--method", choices=["bm25", "embedding"], default="bm25")
    sub.add_parser("sanity", help="Fresh float32 run: print nine sanity answers and stop")
    run = sub.add_parser("run", help="Continue a reviewed float32 sanity run in priority order")
    run.add_argument("--run-dir", type=Path, required=True)
    run.add_argument("--approve-sanity", action="store_true", help="Set only after reading the nine sanity outputs")
    prefill = sub.add_parser("prefill", help="Apply only the explicit mechanical refusal rules")
    prefill.add_argument("--input", type=Path, required=True)
    prefill.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == "status":
        print(json.dumps(validate(root), indent=2))
    elif args.command == "prepare":
        from .preparation import restore
        source = args.pdf.resolve()
        canonical = root / "data/source/Bookshelf_NBK409108.pdf"
        canonical.parent.mkdir(parents=True, exist_ok=True)
        if source != canonical:
            if canonical.exists() and sha256(canonical) != sha256(source):
                raise FileExistsError("A different source PDF already exists; it was not overwritten.")
            if not canonical.exists():
                shutil.copyfile(source, canonical)
        report = restore(canonical, root / "data/processed", provenance_path=root / "data/question_provenance_v2.json")
        recorded = json.loads((root / "provenance/corpus_manifest.json").read_text(encoding="utf-8"))
        if report["files_sha256"] != recorded["files_sha256"]:
            raise ValueError("Extraction differs from the recorded corpus. Review package/font differences before comparing runs.")
        print("PASS: rebuilt pages and chunks match the recorded corpus fingerprints.")
    elif args.command == "evaluate":
        from .retrieval_metrics import evaluate as compute, load_inputs
        run_dir = new_run(root, "retrieval_" + args.method)
        pilot, inputs = make_pilot(root, run_dir)
        if args.method == "embedding":
            pilot.load_embeddings(EMBEDDING_ID, EMBEDDING_REVISION)
        questions, provenance = load_inputs(inputs)
        compute(pilot, questions, provenance, "B" if args.method == "bm25" else "C", run_dir, inputs)
        print("OUTPUT:", run_dir)
    elif args.command == "sanity":
        from . import run_batch, sanity_checks
        run_dir = new_run(root, "float32")
        run_batch.atomic_json(run_dir / "fresh_run.json", {"run_kind": "float32_recovery_v1", "old_answers_imported": 0, "generator_dtype": "float32"})
        print("NEW RUN:", run_dir, flush=True)
        pilot, inputs = make_pilot(root, run_dir, generator=True)
        questions = run_batch.load_questions(inputs)
        try:
            sanity_checks.run_sanity(pilot, questions, inputs, run_dir)
        finally:
            run_batch.export_checkpoint(run_dir, run_dir / "sanity_outputs.zip")
            print("OUTPUT:", run_dir, flush=True)
    elif args.command == "run":
        from . import run_batch
        run_dir = args.run_dir.resolve()
        if not args.approve_sanity:
            parser.error("Read sanity outputs, then explicitly pass --approve-sanity.")
        if not (run_dir / "fresh_run.json").exists():
            parser.error("Use the new run folder printed by the sanity command.")
        pilot, inputs = make_pilot(root, run_dir, generator=True)
        questions = run_batch.load_questions(inputs)
        try:
            run_batch.run_all(pilot, questions, inputs, run_dir, user_reviewed=True)
        finally:
            run_batch.export_checkpoint(run_dir, run_dir / "run_outputs.zip")
            print("OUTPUT:", run_dir, flush=True)
    elif args.command == "prefill":
        print(json.dumps(prefill_file(args.input, root / "data/test_set_30_DRAFT_v2.csv", args.output), indent=2))
