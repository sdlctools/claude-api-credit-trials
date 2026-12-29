#!/usr/bin/env python3
"""What does looking at an image in the sandbox cost? Same pixels, different file sizes, viewed with the text editor tool.

Run through the profile:  env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits uv run -q --no-project --with anthropic python viewcost.py
"""
import json, pathlib
import anthropic

RAW = pathlib.Path(__file__).resolve().parent / "raw-5.6"
MAKE = {  # all 1000 x 700 px
    "flat-png": "Image.new('RGB',(1000,700),(200,220,210)).save('/tmp/v.png')",
    "noise-jpg-q5": "Image.frombytes('RGB',(1000,700),os.urandom(2100000)).save('/tmp/v.jpg',quality=1)",
    "noise-jpg-q20": "Image.frombytes('RGB',(1000,700),os.urandom(2100000)).resize((1000,700)).filter(ImageFilter.GaussianBlur(2)).save('/tmp/v.jpg',quality=60)",
}
c = anthropic.Anthropic()
rows = []
for name, code in MAKE.items():
    path = "/tmp/v.png" if "png" in name else "/tmp/v.jpg"
    prompt = (f"Two steps, nothing else. 1) Run in bash exactly: python3 -c \"import os; from PIL import Image, ImageFilter; {code}\" && "
              f"stat -c %s {path}\n2) Use the text editor tool's view command once on {path}. Then reply 'done'.")
    with c.messages.stream(model="claude-haiku-5-5", max_tokens=4000, output_config={"effort": "low"},
                           tools=[{"type": "code_execution_20260521", "name": "code_execution"}],
                           cache_control={"type": "ephemeral"}, messages=[{"role": "user", "content": prompt}]) as s:
        d = s.get_final_message().model_dump(mode="json")
    b64 = sum(len(b["content"]["content"]) for b in d["content"] if b["type"] == "text_editor_code_execution_tool_result"
              and b["content"].get("file_type") == "image")
    views = sum(b["type"] == "text_editor_code_execution_tool_result" for b in d["content"])
    u = d["usage"]
    rows.append({"image": name, "views": views, "base64_chars": b64, "input": u["input_tokens"],
                 "cache_write": u["cache_creation_input_tokens"], "cache_read": u["cache_read_input_tokens"], "out": u["output_tokens"]})
    print(rows[-1], flush=True)
(RAW / "viewcost.json").write_text(json.dumps(rows, indent=1))
