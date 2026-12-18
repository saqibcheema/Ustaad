"""Write the blind listening page for the TTS ear test.

  uv run python -m spikes.tts.make_listen_page [--dry-run]

The page (spikes/outputs/tts/listen.html) is one self-contained file that uses relative
`clips/<candidate>/<id>.wav` paths, so it opens from disk (file://) in Edge or Chrome.

WHY blind: a known brand name biases ratings. Each sentence shows its clips under the labels
A, B, C... in an order shuffled per sentence (seeded, so a rebuild gives the same order); the
candidate names appear only after "Reveal". Ratings and notes live in the browser's
localStorage, keyed by candidate and sentence (not by label), so they survive a reload.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

from spikes.tts.make_sentences import DRYRUN_SENTENCES_PATH, SENTENCES_PATH, load_jsonl
from spikes.tts.tts_bench import DRYRUN_OUTPUT_DIR, OUTPUT_DIR

SEED = "ustaad-listen-v1"


def build_page_data(
    rows: list[dict[str, Any]], clips_dir: Path, seed: str = SEED
) -> list[dict[str, Any]]:
    """For each sentence: its text and the existing clips, shuffled and labelled A, B, C..."""
    candidates = (
        sorted(p.name for p in clips_dir.iterdir() if p.is_dir()) if clips_dir.exists() else []
    )
    data = []
    for row in rows:
        available = [c for c in candidates if (clips_dir / c / f"{row['id']}.wav").exists()]
        random.Random(f"{seed}|{row['id']}").shuffle(available)
        clips = [
            {
                "label": chr(ord("A") + i),
                "candidate": cand,
                "path": f"clips/{cand}/{row['id']}.wav",
                "key": f"{cand}|{row['id']}",
            }
            for i, cand in enumerate(available)
        ]
        data.append({"id": row["id"], "text": row["roman"], "clips": clips})
    return data


def render_page(data: list[dict[str, Any]]) -> str:
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return PAGE_TEMPLATE.replace("__DATA__", payload)


PAGE_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Ustaad TTS ear test</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:860px;
    margin:2rem auto;padding:0 1rem;color:#1b1b1b}
 .sentence{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}
 .text{font-size:1.05rem;margin:0 0 .8rem}
 .clip{display:flex;flex-wrap:wrap;align-items:center;
    gap:.6rem;padding:.4rem 0;border-top:1px solid #eee}
 .label{font-weight:700;width:2rem}
 .name{color:#a00;font-weight:600}
 .hidden{display:none}
 button{padding:.4rem .8rem;margin-right:.5rem;cursor:pointer}
 input[type=text]{flex:1;min-width:12rem;padding:.3rem}
 #summary{white-space:pre-wrap;background:#f6f6f6;padding:1rem;border-radius:8px}
 #export{width:100%;height:8rem}
</style></head><body>
<h1>TTS ear test</h1>
<p>Listen to each clip and give it 1 (bad) to 5 (great). Names are hidden until you press
Reveal. Ratings are saved in this browser automatically.</p>
<p><button id="reveal">Reveal</button><button id="copy">Copy results JSON</button>
<button id="clear">Clear ratings</button></p>
<pre id="summary" class="hidden"></pre>
<textarea id="export" class="hidden" readonly></textarea>
<div id="root"></div>
<script>
const DATA = __DATA__;
const STORE = "ustaad-tts-ratings-v1";
// Some viewers (embedded previews, strict privacy modes) deny localStorage; the page must
// still work then, keeping ratings in memory only (use "Copy results JSON" before closing).
let store = null;
try { store = window.localStorage; store.getItem(STORE); } catch (e) { store = null; }
const saved = JSON.parse((store && store.getItem(STORE)) || "{}");
const save = () => { if (store) store.setItem(STORE, JSON.stringify(saved)); };
let revealed = false;

function render() {
  const root = document.getElementById("root");
  root.innerHTML = "";
  for (const s of DATA) {
    const box = document.createElement("div");
    box.className = "sentence";
    const p = document.createElement("p");
    p.className = "text";
    p.textContent = s.id + ": " + s.text;
    box.appendChild(p);
    for (const c of s.clips) {
      const row = document.createElement("div");
      row.className = "clip";
      const cur = saved[c.key] || {};
      const label = document.createElement("span");
      label.className = "label";
      label.textContent = c.label;
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = c.path;
      const sel = document.createElement("select");
      sel.innerHTML = "<option value=''>rate</option>" +
        [1, 2, 3, 4, 5].map(n => "<option value='" + n + "'>" + n + "</option>").join("");
      sel.value = cur.rating || "";
      sel.onchange = () => { (saved[c.key] = saved[c.key] || {}).rating = sel.value; save(); };
      const note = document.createElement("input");
      note.type = "text";
      note.placeholder = "note (optional)";
      note.value = cur.note || "";
      note.oninput = () => { (saved[c.key] = saved[c.key] || {}).note = note.value; save(); };
      const name = document.createElement("span");
      name.className = "name" + (revealed ? "" : " hidden");
      name.textContent = c.candidate;
      row.append(label, audio, sel, note, name);
      box.appendChild(row);
    }
    root.appendChild(box);
  }
}

function results() {
  const sums = {};
  const items = [];
  for (const s of DATA) for (const c of s.clips) {
    const r = saved[c.key] || {};
    items.push({candidate: c.candidate, sentence: s.id, label: c.label,
                rating: r.rating ? Number(r.rating) : null, note: r.note || ""});
    if (r.rating) {
      const a = sums[c.candidate] = sums[c.candidate] || {sum: 0, n: 0};
      a.sum += Number(r.rating); a.n += 1;
    }
  }
  const means = {};
  for (const k of Object.keys(sums)) {
    means[k] = {mean: +(sums[k].sum / sums[k].n).toFixed(2), n: sums[k].n};
  }
  return {means, items};
}

document.getElementById("reveal").onclick = () => {
  revealed = true;
  render();
  const m = results().means;
  const lines = Object.entries(m).sort((a, b) => b[1].mean - a[1].mean)
    .map(([k, v]) => k + ": mean " + v.mean + " (" + v.n + " rated)");
  const box = document.getElementById("summary");
  box.textContent = lines.length ? lines.join("\\n") : "No ratings yet.";
  box.classList.remove("hidden");
};
document.getElementById("copy").onclick = async () => {
  const text = JSON.stringify(results(), null, 2);
  try { await navigator.clipboard.writeText(text); alert("Copied."); return; } catch (e) {}
  const ta = document.getElementById("export");
  ta.value = text; ta.classList.remove("hidden"); ta.select();
  try { document.execCommand("copy"); alert("Copied."); }
  catch (e) { alert("Select and copy the text box."); }
};
document.getElementById("clear").onclick = () => {
  if (confirm("Delete all saved ratings?")) {
    for (const k of Object.keys(saved)) delete saved[k];
    save(); render();
  }
};
render();
</script></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="use the dry-run sentences/clips")
    args = parser.parse_args(argv)
    sentences = DRYRUN_SENTENCES_PATH if args.dry_run else SENTENCES_PATH
    out_dir = DRYRUN_OUTPUT_DIR if args.dry_run else OUTPUT_DIR
    rows = load_jsonl(sentences)
    if not rows:
        print(f"no sentences in {sentences}")
        return 1
    data = build_page_data(rows, out_dir / "clips")
    n_clips = sum(len(s["clips"]) for s in data)
    out = out_dir / "listen.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_page(data), "utf-8")
    print(f"wrote {out} ({len(data)} sentences, {n_clips} clips)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
