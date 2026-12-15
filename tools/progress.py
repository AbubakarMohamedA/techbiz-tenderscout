#!/usr/bin/env python3
"""TenderScout build progress from docs/FR_REGISTER.md.

Usage:
  python tools/progress.py                 # print progress report
  python tools/progress.py --check FR-012  # exit 1 unless every box in FR-012 is ticked
  python tools/progress.py --done FR-012   # set FR-012 status to DONE (only if all boxes ticked)
  python tools/progress.py --start FR-012  # set FR-012 to IN PROGRESS (only if its dependencies are DONE)
"""
import re, sys, pathlib

REG = pathlib.Path(__file__).resolve().parent.parent / "docs" / "FR_REGISTER.md"
HEAD = re.compile(r"^##### (FR-\d{3}): (.+)$", re.M)
META = re.compile(r"\*\*Status:\*\* (TODO|IN PROGRESS|DONE|BLOCKED) · \*\*Release:\*\* (R\d) .*?\*\*Depends on:\*\* ([^·]+) ·")

def parse(text):
    frs, heads = {}, list(HEAD.finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[h.start():end]
        m = META.search(body)
        deps = [] if m.group(3).strip() == "none" else [d.strip() for d in m.group(3).split(",")]
        frs[h.group(1)] = dict(title=h.group(2), status=m.group(1), release=m.group(2), deps=deps,
                               ticked=len(re.findall(r"^- \[x\]", body, re.M)),
                               total=len(re.findall(r"^- \[[ x]\]", body, re.M)))
    return frs

def pct(a, b): return 100.0 * a / b if b else 0.0

def report(frs):
    items_done = sum(f["ticked"] for f in frs.values()); items = sum(f["total"] for f in frs.values())
    done = [k for k, f in frs.items() if f["status"] == "DONE"]
    print(f"TenderScout build progress\n  Overall (checklist items): {pct(items_done, items):5.1f}%  ({items_done}/{items})")
    print(f"  FRs complete:              {pct(len(done), len(frs)):5.1f}%  ({len(done)}/{len(frs)})")
    for r in sorted({f['release'] for f in frs.values()}):
        rf = [f for f in frs.values() if f["release"] == r]
        print(f"  {r}: {pct(sum(f['ticked'] for f in rf), sum(f['total'] for f in rf)):5.1f}% of items, "
              f"{sum(f['status']=='DONE' for f in rf)}/{len(rf)} FRs done")
    for k, f in frs.items():
        if f["status"] == "IN PROGRESS":
            print(f"  In progress: {k} {f['title']} ({f['ticked']}/{f['total']} items)")
    nxt = next((k for k, f in frs.items() if f["status"] == "TODO"
                and all(frs[d]["status"] == "DONE" for d in f["deps"])), None)
    print(f"  Next FR:     {nxt} {frs[nxt]['title']}" if nxt else "  Next FR:     none available")
    bad = [k for k, f in frs.items() if f["status"] == "DONE" and f["ticked"] != f["total"]]
    if bad: print("  WARNING: marked DONE with unticked items:", ", ".join(bad))

def set_status(text, fr, new):
    h = re.search(rf"^##### {fr}: .+$", text, re.M)
    i = text.index("**Status:** ", h.end())
    j = text.index(" ·", i)
    return text[:i] + f"**Status:** {new}" + text[j:]

def main(argv):
    text = REG.read_text(encoding="utf-8"); frs = parse(text)
    if len(argv) == 3 and argv[1] in ("--check", "--done", "--start"):
        fr = argv[2]; f = frs[fr]
        if argv[1] == "--start":
            missing = [d for d in f["deps"] if frs[d]["status"] != "DONE"]
            if missing: sys.exit(f"{fr} cannot start: dependencies not DONE: {', '.join(missing)}")
            REG.write_text(set_status(text, fr, "IN PROGRESS"), encoding="utf-8"); print(f"{fr} IN PROGRESS"); return
        complete = f["ticked"] == f["total"] - 1  # the final 'Commit' box is ticked by fr_commit.sh itself
        if argv[1] == "--check":
            sys.exit(0 if complete or f["ticked"] == f["total"] else f"{fr}: {f['total']-f['ticked']} checklist items not ticked")
        if not (complete or f["ticked"] == f["total"]): sys.exit(f"{fr} cannot be DONE: checklist incomplete")
        text = set_status(text, fr, "DONE")
        start = re.search(rf"^##### {fr}: .+$", text, re.M).start()
        nxt = HEAD.search(text, start + 1)
        end = nxt.start() if nxt else len(text)
        block = text[start:end].replace("- [ ] **Commit:**", "- [x] **Commit:**")
        text = text[:start] + block + text[end:]
        REG.write_text(text, encoding="utf-8"); print(f"{fr} DONE"); return
    report(frs)

if __name__ == "__main__":
    main(sys.argv)
