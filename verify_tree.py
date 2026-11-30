"""Structural guard for AlphaX Trust. Run before every release:
	python3 -I verify_tree.py
Fails (exit 1) on anything that commonly breaks `bench install-app` / migrate."""
import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = "alphax_trust"
PKG = os.path.join(ROOT, APP)
CORE_LINKS = {"User", "Role", "DocType", "File"}  # frappe only: AlphaX Trust must install without ERPNext
errors = []


def err(msg):
	errors.append(msg)


def scrub(s):
	return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


modules = [m.strip() for m in open(os.path.join(PKG, "modules.txt")).read().splitlines() if m.strip()]
doctypes = {}
for mod in modules:
	mdir = os.path.join(PKG, scrub(mod))
	if not os.path.isfile(os.path.join(mdir, "__init__.py")):
		err(f"module {mod}: missing __init__.py")
	ddir = os.path.join(mdir, "doctype")
	if not os.path.isdir(ddir):
		continue
	for name in sorted(os.listdir(ddir)):
		p = os.path.join(ddir, name)
		if not os.path.isdir(p) or name.startswith("__"):
			continue
		for f in ("__init__.py", f"{name}.py", f"{name}.json"):
			if not os.path.isfile(os.path.join(p, f)):
				err(f"{mod}/{name}: missing {f}")
		try:
			d = json.load(open(os.path.join(p, f"{name}.json")))
		except Exception as e:
			err(f"{name}.json invalid: {e}")
			continue
		if scrub(d["name"]) != name:
			err(f"{name}: folder does not match doctype name {d['name']}")
		if d.get("module") != mod:
			err(f"{d['name']}: module {d.get('module')} != folder module {mod}")
		doctypes[d["name"]] = d
		src = open(os.path.join(p, f"{name}.py")).read()
		cls = d["name"].replace(" ", "")
		if f"class {cls}(" not in src:
			err(f"{d['name']}: controller class {cls} not found")
		try:
			ast.parse(src)
		except SyntaxError as e:
			err(f"{name}.py syntax: {e}")

for name, d in doctypes.items():
	fns = [f["fieldname"] for f in d["fields"]]
	if len(fns) != len(set(fns)):
		err(f"{name}: duplicate fieldnames")
	if d.get("field_order") != fns:
		err(f"{name}: field_order out of sync")
	for f in d["fields"]:
		if f["fieldtype"] in ("Link", "Table", "Table MultiSelect"):
			tgt = f.get("options")
			if not tgt:
				err(f"{name}.{f['fieldname']}: {f['fieldtype']} without options")
			elif tgt not in doctypes and tgt not in CORE_LINKS:
				err(f"{name}.{f['fieldname']}: unknown target {tgt}")
			if f["fieldtype"] == "Table" and tgt in doctypes and not doctypes[tgt].get("istable"):
				err(f"{name}.{f['fieldname']}: {tgt} is not a child table")
		if f["fieldtype"] == "Dynamic Link" and f.get("options") not in fns:
			err(f"{name}.{f['fieldname']}: dynamic link source {f.get('options')} missing")
		if f.get("fetch_from"):
			src_field = f["fetch_from"].split(".")[0]
			if src_field not in fns:
				err(f"{name}.{f['fieldname']}: fetch_from source {src_field} missing")
		if f["fieldtype"] == "Select" and f.get("default") and f.get("options"):
			if f["default"] not in f["options"].split("\n"):
				err(f"{name}.{f['fieldname']}: default '{f['default']}' not in options")
		if len(f["fieldname"]) > 64:
			err(f"{name}.{f['fieldname']}: fieldname too long")
	if d.get("title_field") and d["title_field"] not in fns:
		err(f"{name}: title_field {d['title_field']} missing")
	an = d.get("autoname") or ""
	if an.startswith("field:") and an[6:] not in fns:
		err(f"{name}: autoname field {an[6:]} missing")
	for token in re.findall(r"\{(\w+)\}", an):
		if not token.startswith("#") and token not in fns and not re.fullmatch(r"#+", token):
			err(f"{name}: autoname token {token} missing")
	if d.get("sort_field") not in fns + ["modified", "creation", "name"]:
		err(f"{name}: sort_field {d.get('sort_field')} missing")
	if not d.get("istable") and not d.get("permissions"):
		err(f"{name}: no permissions")

# hooks references resolve to real functions
hooks_src = open(os.path.join(PKG, "hooks.py")).read()
for dotted in set(re.findall(r'"(alphax_trust\.[\w\.]+)"', hooks_src)):
	mod, _, fn = dotted.rpartition(".")
	path = os.path.join(ROOT, *mod.split(".")) + ".py"
	if not os.path.isfile(path):
		err(f"hooks: module for {dotted} not found")
		continue
	if not re.search(rf"^def {fn}\(", open(path).read(), re.M):
		err(f"hooks: function {fn} not in {path}")

# every python file parses
for dirpath, _d, files in os.walk(PKG):
	for f in files:
		if f.endswith(".py"):
			try:
				ast.parse(open(os.path.join(dirpath, f)).read())
			except SyntaxError as e:
				err(f"{f}: {e}")
		if f.endswith(".json"):
			try:
				json.load(open(os.path.join(dirpath, f)))
			except Exception as e:
				err(f"{f}: invalid JSON {e}")

# no stray runtime or secret files in the release
FORBIDDEN = (".rdb", ".sqlite", ".sqlite3", ".db", ".log", ".pyc", ".env", ".pem", ".key", ".p12", ".pfx")
for dirpath, dirs, files in os.walk(ROOT):
	dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
	for f in files:
		if f.endswith(FORBIDDEN) or f in ("site_config.json", "common_site_config.json"):
			err(f"stray file in release: {os.path.relpath(os.path.join(dirpath, f), ROOT)}")

# independence: no imports of other AlphaX apps (integration happens through hooks only)
for dirpath, _d, files in os.walk(PKG):
	for f in files:
		if f.endswith((".py", ".js", ".html")):
			src = open(os.path.join(dirpath, f), encoding="utf-8").read()
			if "alphax_grc" in src:
				err(f"{f}: references another AlphaX app; use the alphax_trust_providers hook instead")

# reports have py + js + json
for dirpath, dirs, files in os.walk(PKG):
	if os.path.basename(os.path.dirname(dirpath)) == "report":
		n = os.path.basename(dirpath)
		for ext in (".py", ".js", ".json"):
			if n + ext not in files:
				err(f"report {n}: missing {ext}")

if errors:
	print("verify_tree: FAILED")
	for e in errors:
		print("  -", e)
	sys.exit(1)
print(f"verify_tree: OK — {len(doctypes)} doctypes, {len(modules)} modules")
