# JAWS Migration Assistant for Linda
# Copyright (C) 2026 Josh Kennedy
# This file is covered by the MIT License.
"""Would Sona Community take this package? Its own checker (tools/check-program.py of its catalog) looks at the recipe,
builds it with the catalog's nixpkgs, where nothing that is not free is allowed, and looks at what came out.

	python3 linux/tests/check_community.py CATALOG REPOSITORY COMMIT NAME LICENSE ABOUT

CATALOG: a checkout of github.com/sona-linux/sona-community. COMMIT: the commit of joshknnd1982/REPOSITORY, which must be on
GitHub. Sona Community also wants the commit on the main branch or with a tag. That is said here, but it is no failure, because
this runs on a branch, before there is a release.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

catalog, repository, commit, name, license_, about = sys.argv[1:]
spec = importlib.util.spec_from_file_location("checker", Path(catalog, "tools", "check-program.py"))
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

source = {"type": "github", "owner": "joshknnd1982", "repo": repository, "rev": commit}
fetched = subprocess.run(
	["nix", "flake", "prefetch", "--json", f"github:joshknnd1982/{repository}/{commit}"], capture_output=True, text=True, check=True)
program = {
	"name": name, "about": about, "author": "joshknnd1982", "homepage": f"https://github.com/joshknnd1982/{repository}",
	"license": license_, "source": dict(source, hash=json.loads(fetched.stdout)["hash"]), "recipe": {"kind": "package.nix"}}
path = Path(tempfile.mkdtemp(), name + ".json")
path.write_text(json.dumps(program, indent=2), encoding="utf-8")

started = time.monotonic()
root = checker.check_source(program) if checker.check_contents(program, path.name) else None
if root:
	checker.check_recipe_files(program, root, catalog)
	paths = checker.check_build(program, str(path), catalog)
	if paths:
		checker.check_output(paths)
print(f"It took {(time.monotonic() - started) / 60:.0f} minutes; the check on GitHub may take 60.")
found = list(checker.problems)
if root:
	checker.check_reachable(program)
print("\nNOT READY: " + "; ".join(found) if found else "\nREADY: apart from the tag, Sona Community's check passes.")
sys.exit(1 if found else 0)
