"""Publish this clean source bundle to a NEW public GitHub repository.

Run with py publish.py from a fresh extraction. No tokens are read by this script.
GitHub CLI owns sign-in and the Git credential exchange. No force pushes.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DEMO = "https://issuelens-qa-triage.miniaturefruit512.chatgpt.site"
FOLDERS = (".github/workflows", "config", "docs", "evals/fixtures", "src/ghtriage", "tests", "tools")
SINGLE = (".gitignore", ".env.example", "LICENSE", "README.md", "MODEL.md", "START-HERE.md", "pyproject.toml",
          "evals/thresholds.json", "publish.py")
EXTS = {".md", ".cjs", ".py", ".json", ".jsonl", ".yml", ".html", ".css", ".js", ".svg", ".gif", ".png"}

def run(*args, output=False):
    proc = subprocess.run(list(args), cwd=ROOT, check=True, text=True,
                          stdout=subprocess.PIPE if output else None)
    return proc.stdout.strip() if output else ""

def items():
    files = list(SINGLE)
    for folder in FOLDERS:
        for f in sorted((ROOT / folder).rglob("*")):
            if f.is_symlink():
                sys.exit("Unexpected symlink. Use a fresh extraction.")
            if f.is_file() and f.suffix in EXTS and not any(x.startswith(".") for x in f.relative_to(ROOT / folder).parts):
                files.append(f.relative_to(ROOT).as_posix())
    if any((ROOT/f).is_symlink() or not (ROOT/f).is_file() for f in files):
        sys.exit("Missing file or symlink detected. Extract the full ZIP again.")
    for k in ["docs/index.html", "docs/model.js", ".github/workflows/triage.yml", ".github/workflows/evals.yml"]:
        if k not in files:
            sys.exit("Missing " + k + ". Extract the full ZIP again.")
    return files

def main():
    if not all(shutil.which(tool) for tool in ("git","gh")):
        sys.exit("Install Git and GitHub CLI, reopen PowerShell and retry. See START-HERE.md.")
    os.environ["GH_HOST"] = "github.com"
    if (ROOT/".git").exists() or subprocess.run(["git","rev-parse","--show-toplevel"], cwd=ROOT,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode == 0:
        sys.exit("A Git repository already exists here. Use a fresh folder or follow the recovery steps in START-HERE.md.")
    files=items()
    if subprocess.run(["gh","auth","status","--hostname","github.com"],cwd=ROOT,
                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        run("gh","auth","login","--hostname","github.com","--web","--git-protocol","https","--scopes","workflow")
    account=json.loads(run("gh","api","user",output=True))
    user=account["login"]
    name=input("New repository name [AI-GitHub-Issue-Classifier]: ").strip() or "AI-GitHub-Issue-Classifier"
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,80}",name):
        sys.exit("Use letters, numbers, hyphens or underscores.")
    project=user+"/"+name
    print("Target: https://github.com/"+project+" (PUBLIC)")
    print("The following files will be made readable to everyone:")
    print("\n".join(files))
    print("Review these files. Never publish credentials. GitHub Actions will run the included checks.")
    if input("Type PUBLISH to create this public repository and push: ").strip()!="PUBLISH":
        print("Cancelled. No repository was created.")
        return
    if subprocess.run(["gh","repo","view",project],cwd=ROOT,stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode==0:
        sys.exit("Repository already exists. Choose a different name or use your existing repository.")
    run("git","init","-b","main")
    run("git","config","--local","user.name",user)
    run("git","config","--local","user.email",str(account["id"])+"+"+user+"@users.noreply.github.com")
    run("git","config","--local","credential.https://github.com.helper","!gh auth git-credential")
    run("git","add","--",*files)
    staged=run("git","diff","--cached","--name-only",output=True).splitlines()
    if set(staged)!=set(files):
        sys.exit("Staged files differ from the preview. Review git status before proceeding.")
    run("git","commit","-m","Add IssueLens demo, model training, Jev triage and tests")
    run("gh","repo","create",project,"--public","--source=.","--remote=origin","--push",
        "--homepage",DEMO,"--description","GitHub issue classification with a local text model and optional Jev automation.")
    remote=run("git","ls-remote","origin","refs/heads/main",output=True)
    if remote.split()[:1]!=[run("git","rev-parse","HEAD",output=True)]:
        sys.exit("Could not confirm the remote commit. Check the Code tab.")
    print("Published and verified: https://github.com/"+project)
    print("Live demo: "+DEMO)
if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit("Command failed: "+exc.cmd[0]+" "+exc.cmd[1]+". See START-HERE.md for recovery.")
