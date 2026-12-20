"""More models from Hugging Face, chosen to fit this computer. Prepared for the next step.

Ollama runs GGUF files straight from Hugging Face (ollama pull hf.co/OWNER/REPO:QUANT).
This module searches the public API for GGUF repositories, reads their file sizes and picks
the best quantization that fits the memory KLART would give a model. It only reads public
data and sends nothing but the search words. The command klart-ai uses it today; the AI
settings will show it later.
"""
import json
import re
import urllib.parse
import urllib.request

API = "https://huggingface.co/api/models"
# Best first. Q4_K_M is the usual balance of size and quality for small computers.
QUANTS = ("Q4_K_M", "Q4_K_S", "Q5_K_M", "Q4_0", "IQ4_XS", "Q3_K_M", "Q6_K", "Q8_0")
QUANT = re.compile(r"(?i)[-_.](I?Q\d(?:_K)?(?:_[A-Z]+)?|Q\d_\d|F16|BF16)\.gguf$")


def search_url(words, limit=20):
    query = urllib.parse.urlencode({"search": words, "filter": "gguf", "sort": "downloads",
                                    "direction": "-1", "limit": limit})
    return f"{API}?{query}"


def files_url(repo):
    return f"{API}/{urllib.parse.quote(repo, safe='/')}/tree/main"


def quant_of(filename):
    found = QUANT.search(filename)
    return found.group(1).upper() if found else None


def pick(files, budget_gb):
    """(quant, size in GB) of the best single-file GGUF that fits, or None.

    Split files (-00001-of-00003) and vision projectors (mmproj) are skipped: Ollama needs
    the model in one file, and the projector is fetched with it.
    """
    sizes = {}
    for item in files:
        path, size = item.get("path", ""), item.get("size") or 0
        if not path.endswith(".gguf") or "mmproj" in path.lower() or re.search(r"-\d{5}-of-\d{5}", path):
            continue
        quant = quant_of(path)
        if quant and size:
            sizes[quant] = size / 1000 ** 3
    for quant in QUANTS:
        if quant in sizes and sizes[quant] <= budget_gb:
            return quant, round(sizes[quant], 1)
    return None


def candidates(found, trees, budget_gb):
    """found: the search answer. trees: repo -> file list. Returns Ollama names that fit."""
    result = []
    for model in found:
        repo = model.get("id") or model.get("modelId")
        if not repo or repo not in trees or model.get("private") or model.get("gated"):
            continue
        choice = pick(trees[repo], budget_gb)
        if choice:
            quant, size = choice
            result.append({"name": f"hf.co/{repo}:{quant}", "repo": repo, "size_gb": size,
                           "downloads": model.get("downloads", 0)})
    return result


def budget(ram_gb):
    """Leave room for the desktop and a browser: about half the memory, at least 1 GB."""
    return max(1.0, round(ram_gb * 0.5, 1))


def fetch_json(url, opener=urllib.request.urlopen):
    req = urllib.request.Request(url, headers={"User-Agent": "KLART-OS"})
    with opener(req, timeout=20) as response:
        return json.load(response)


def search(words, ram_gb, opener=urllib.request.urlopen, limit=10):
    found = fetch_json(search_url(words, limit), opener)
    trees = {}
    for model in found:
        repo = model.get("id")
        if repo:
            try:
                trees[repo] = fetch_json(files_url(repo), opener)
            except OSError:
                continue
    return candidates(found, trees, budget(ram_gb))
