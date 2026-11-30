"""Lightweight TF-IDF cosine matching for questionnaire questions (English and Arabic).
No external dependencies; fast enough for a few thousand library answers."""

import math
import re
from collections import Counter

STOP = set("""a an and are as at be by can do does for from has have how if in is it its of on or our please
provide describe the their there this to us we what when where which who will with you your yes no any all
organisation organization company vendor supplier service services do you have""".split())
AR_STOP = set("في من على إلى عن هل ما هي هو أن او أو و يتم لدى لديكم لديك التي الذي مع كل".split())
SYN = {"mfa": "multifactor", "2fa": "multifactor", "two-factor": "multifactor", "multi-factor": "multifactor",
	"pentest": "penetration", "pen-test": "penetration", "dr": "disaster", "bcp": "continuity", "bcm": "continuity",
	"encrypted": "encrypt", "encryption": "encrypt", "backups": "backup", "logs": "log", "logging": "log",
	"vulnerabilities": "vulnerability", "patching": "patch", "patches": "patch", "policies": "policy",
	"pii": "personal", "sso": "singlesignon", "siem": "monitor", "monitoring": "monitor", "subprocessors": "subprocessor",
	"sub-processors": "subprocessor", "third-party": "vendor", "suppliers": "vendor", "vendors": "vendor"}
_AR_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})


def tokens(text):
	text = (text or "").lower().translate(_AR_NORM)
	text = re.sub(r"[ً-ْ]", "", text)  # Arabic diacritics
	out = []
	for t in re.findall(r"[a-z0-9\-]+|[؀-ۿ]+", text):
		t = SYN.get(t, t)
		if t in STOP or t in AR_STOP or len(t) < 2:
			continue
		if re.match(r"^[a-z]+$", t) and len(t) > 4:
			t = re.sub(r"(ing|ed|es|s)$", "", t)
		if re.match(r"^[؀-ۿ]+$", t) and t.startswith("ال") and len(t) > 4:
			t = t[2:]
		out.append(t)
	return out


class Index:
	def __init__(self, docs):
		"""docs: list of (key, text)"""
		self.keys = [k for k, _t in docs]
		toks = [Counter(tokens(t)) for _k, t in docs]
		n = len(toks) or 1
		df = Counter(t for c in toks for t in c)
		self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
		self.vecs = [self._vec(c) for c in toks]

	def _vec(self, counts):
		v = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in counts.items()}
		norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
		return {t: x / norm for t, x in v.items()}

	def search(self, text, top=3):
		q = self._vec(Counter(tokens(text)))
		scored = []
		for key, v in zip(self.keys, self.vecs):
			s = sum(w * v.get(t, 0.0) for t, w in q.items())
			if s > 0:
				scored.append((key, round(s * 100, 1)))
		scored.sort(key=lambda x: -x[1])
		return scored[:top]
