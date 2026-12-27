"""Contact sheet of a deck's slide renders: out/<run>/contact.png (2 columns x 3 rows)."""
import sys, pathlib
from PIL import Image
for run in sys.argv[1:]:
    d = pathlib.Path("out") / run
    ims = [Image.open(d / f"credit-research-slide-{i}.png").convert("RGB") for i in range(1, 7)]
    w = 640; ims = [im.resize((w, int(im.height * w / im.width))) for im in ims]; h = max(im.height for im in ims)
    sheet = Image.new("RGB", (2 * w + 30, 3 * h + 40), "white")
    for i, im in enumerate(ims):
        sheet.paste(im, (10 + (i % 2) * (w + 10), 10 + (i // 2) * (h + 10)))
    sheet.save(d / "contact.png"); print(d / "contact.png", sheet.size)
