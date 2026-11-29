#!/usr/bin/env python3
"""ARE F1.22 — offline, read-only Git bundle genealogy and recovery triage."""
from __future__ import annotations
import argparse, json, subprocess, tempfile
from pathlib import Path
from collections import Counter, defaultdict

TEST_HINTS = ("test", "tests", "spec", "specs", "__tests__")
THEMES = {
    "geometry": ("geometry", "geom", "kernel", "shape", "solid", "mesh", "occt", "manifold"),
    "bim_digital_twin": ("bim", "ifc", "digitaltwin", "digital_twin", "revit", "gltf", "glb"),
    "urban_multiscale": ("urban", "city", "district", "region", "territory", "planning", "landscape"),
    "web_ar": ("ar", "webar", "reality", "geospatial", "geo", "leaflet"),
    "energy_simulation": ("energy", "simulation", "idf", "epw", "hvac", "thermal"),
    "ai_copilot": ("copilot", "llm", "prompt", "agent", "ai", "generation"),
    "standards_evidence": ("norm", "standard", "evidence", "validation", "compliance", "audit"),
    "architecture_design": ("architecture", "architect", "design", "funnel", "typology", "space"),
    "engines_integrations": ("engine", "integration", "adapter", "plugin", "external"),
}

def run_git(cwd, *args):
    p = subprocess.run(["git", *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"git {args[0]} failed: {p.stderr.strip()}")
    return p.stdout.strip()

def is_test_path(path):
    parts = [p.lower() for p in Path(path).parts]
    return any(any(h in part for h in TEST_HINTS) for part in parts) or Path(path).name.lower().startswith("test_")

def theme_for_path(path):
    p = path.lower().replace("-", "_")
    found = []
    for theme, terms in THEMES.items():
        if any(t in p for t in terms):
            found.append(theme)
    return found or ["unclassified"]

def bundle_analyze(bundle, output_dir):
    bundle = Path(bundle).resolve()
    output_dir = Path(output_dir).resolve()
    if not bundle.is_file():
        raise FileNotFoundError(bundle)
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="are_f122_") as td:
        mirror = Path(td) / "mirror.git"
        run_git(td, "bundle", "verify", str(bundle))
        run_git(td, "clone", "--mirror", str(bundle), str(mirror))
        refs_text = run_git(mirror, "for-each-ref", "--format=%(refname)%00%(objectname)", "refs/heads", "refs/remotes", "refs/tags")
        refs = {}
        for line in refs_text.splitlines():
            if "\x00" in line:
                name, sha = line.split("\x00", 1)
                if name and sha: refs[name] = sha
        heads = {r:s for r,s in refs.items() if r.startswith("refs/heads/") or r.startswith("refs/remotes/")}
        tags = {r:s for r,s in refs.items() if r.startswith("refs/tags/")}
        commits = {}
        branch_exclusive = {}
        for ref, sha in sorted(heads.items()):
            log = run_git(mirror, "rev-list", "--count", ref)
            all_ancestors = set(run_git(mirror, "rev-list", ref).splitlines())
            other_heads = [o for k,o in heads.items() if k != ref]
            other_ancestors = set()
            for other in other_heads:
                other_ancestors.update(run_git(mirror, "rev-list", other).splitlines())
            exclusive = sorted(all_ancestors-other_ancestors)
            branch_exclusive[ref] = exclusive
            for commit in all_ancestors:
                if commit in commits: continue
                meta = run_git(mirror, "show", "-s", "--format=%H%x00%P%x00%aI%x00%an%x00%s", commit)
                fields = meta.split("\x00")
                if len(fields) < 5: continue
                changed = run_git(mirror, "diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines()
                test_files = [f for f in changed if is_test_path(f)]
                src_files = [f for f in changed if not is_test_path(f)]
                cochange = [{"source_file": s, "test_files_same_commit": [t for t in test_files]} for s in src_files]
                themes = sorted(set(t for f in changed for t in theme_for_path(f)))
                commits[commit] = {"sha": fields[0], "parents": fields[1].split() if fields[1] else [],
                  "date": fields[2], "author": fields[3], "subject": fields[4],
                  "changed_files": changed, "test_files": test_files, "source_files": src_files,
                  "same_commit_test_links": cochange, "themes": themes}
        ancestry = []
        head_list = sorted(heads.items())
        for i,(a,sa) in enumerate(head_list):
            for b,sb in head_list[i+1:]:
                if sa == sb:
                    ancestry.append({"ref_a":a,"ref_b":b,"relation":"same_tip"})
                    continue
                p1=subprocess.run(["git","merge-base","--is-ancestor",sa,sb],cwd=mirror,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                p2=subprocess.run(["git","merge-base","--is-ancestor",sb,sa],cwd=mirror,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                if p1.returncode==0: relation="a_ancestor_of_b"
                elif p2.returncode==0: relation="b_ancestor_of_a"
                else: relation="diverged_or_unrelated"
                ancestry.append({"ref_a":a,"ref_b":b,"relation":relation})
        unique_counts={ref:len(sha_list) for ref,sha_list in branch_exclusive.items()}
        theme_counts=Counter()
        for c in commits.values():
            theme_counts.update(c["themes"])
        # Recovery triage only: commit carries changed source + test files, and theme tags.
        triage=[]
        for sha,c in commits.items():
            score=0
            reasons=[]
            if c["source_files"]: score+=1; reasons.append("source_changed")
            if c["test_files"]: score+=2; reasons.append("tests_changed")
            if len(c["themes"])>0 and "unclassified" not in c["themes"]: score+=1; reasons.append("theme_detected")
            if score>=2:
                triage.append({"sha":sha,"score":score,"reasons":reasons,"themes":c["themes"],"subject":c["subject"],"test_files":c["test_files"],"source_files":c["source_files"]})
        triage.sort(key=lambda x:(-x["score"],x["sha"]))
        report={"schema":"ARE.F1.22.bundle_genealogy.v1","bundle":str(bundle),"refs":refs,
          "branch_refs":heads,"tag_refs":tags,"branch_exclusive_commit_counts":unique_counts,
          "ancestry_relations":ancestry,"commits":commits,"theme_commit_counts":dict(theme_counts),
          "recovery_triage":triage,"limitations":["Branch-exclusive commits are computed against every other branch/remote-tracking ref tip; tags are not treated as competing branch tips.",
          "Test correlation is commit co-change only; it does not infer test coverage or causal validation.",
          "Theme classification is filename/path heuristics, not semantic code understanding."]}
    json_path=output_dir/"ARE-F1.22-genealogy.json"
    md_path=output_dir/"ARE-F1.22-genealogy.md"
    json_path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    lines=["# ARE F1.22 — Bundle Genealogy and Recovery Triage","",
      f"- Bundle: `{bundle.name}`",f"- Branch refs: **{len(heads)}**",f"- Tags: **{len(tags)}**",
      f"- Commits inspected: **{len(commits)}**",f"- Triage candidates: **{len(triage)}**","",
      "## Theme ranking","", "| Theme | Commit count |","|---|---:|"]
    lines.extend(f"| {k} | {v} |" for k,v in theme_counts.most_common())
    lines.extend(["","## Branch-exclusive commit counts","","| Branch ref | Exclusive commits |","|---|---:|"])
    lines.extend(f"| `{r}` | {n} |" for r,n in sorted(unique_counts.items(),key=lambda x:-x[1]))
    lines.extend(["","## Recovery triage candidates","","| Score | SHA | Theme | Subject | Tests changed |","|---:|---|---|---|---|"])
    lines.extend(f"| {x['score']} | `{x['sha'][:12]}` | {', '.join(x['themes'])} | {x['subject']} | {', '.join(x['test_files']) or 'none'} |" for x in triage[:300])
    lines.extend(["","## Limitations",""]+[f"- {l}" for l in report["limitations"]])
    md_path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    return json_path,md_path,report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("bundle",help="Verified Git bundle file")
    ap.add_argument("--out",default="are-f1.22-results",help="Output directory")
    args=ap.parse_args()
    jp,mp,report=bundle_analyze(args.bundle,args.out)
    print(f"ARE F1.22 complete: refs={len(report['branch_refs'])}, tags={len(report['tag_refs'])}, commits={len(report['commits'])}, candidates={len(report['recovery_triage'])}")
    print(f"JSON: {jp}\nMarkdown: {mp}")

if __name__=="__main__":
    main()
