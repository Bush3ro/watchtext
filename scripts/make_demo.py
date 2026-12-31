"""Draws docs/demo.gif from a real Claude Code session (shortened): uv run --with pillow scripts/make_demo.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, PAD = 960, 560, 40
BG, CARD, TEXT, DIM, ACCENT, GREEN = "#0f1117", "#1b1e29", "#e8eaf0", "#8b91a3", "#8ab4ff", "#7ee2a8"
font = lambda size, name="segoeui.ttf": ImageFont.truetype(name, size)
BODY, BOLD, MONO, SMALL = font(21), font(21, "segoeuib.ttf"), font(18, "consola.ttf"), font(17)

QUESTION = "Where does this NASA film talk about problems with the sunshield?"
STEPS = [("transcribe", "youtube.com/watch?v=uSMGENDH_QI, 1:36:45", 900), ("search_transcripts", '"sunshield"', 800),
         ("read_transcript", "52:30 to 1:05:00", 1000)]
ANSWER = [("53:23", "Why the sunshield is called the toughest deployment."),
          ("55:28", "Five thin layers, held for launch by 107 release devices."),
          ("58:02", "Screws and washers found on the clean room floor after a test."),
          ("59:05", "The fastener problem cost about 11 months.")]
frames, times = [], []


def draw(question, steps=0, answer=0, cursor=False, ms=60):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((PAD, 30, W - PAD, 86), 14, fill="#2a3350")
    d.text((PAD + 20, 44), question + ("|" if cursor else ""), font=BODY, fill=TEXT)
    y = 108
    for i, (tool, detail, _) in enumerate(STEPS[:steps]):
        done = i < steps - 1 or answer
        d.text((PAD + 6, y), "✓" if done else "•", font=font(18, "seguisym.ttf"), fill=GREEN if done else ACCENT)
        d.text((PAD + 32, y + 1), "watchtext", font=MONO, fill=DIM)
        d.text((PAD + 140, y + 1), tool, font=MONO, fill=ACCENT)
        d.text((PAD + 140 + d.textlength(tool + "  ", font=MONO), y + 1), detail, font=MONO, fill=DIM)
        y += 30
    if answer:
        d.rounded_rectangle((PAD, 224, W - PAD, 480), 14, fill=CARD)
        d.text((PAD + 22, 240), "There are four places:", font=BODY, fill=TEXT)
        for i, (t, line) in enumerate(ANSWER[:answer]):
            yy = 284 + i * 46
            d.text((PAD + 22, yy), t, font=BOLD, fill=ACCENT)
            w = d.textlength(t, font=BOLD)
            d.line((PAD + 22, yy + 28, PAD + 22 + w, yy + 28), fill=ACCENT, width=2)
            d.text((PAD + 112, yy), line, font=BODY, fill=TEXT)
    d.text((PAD, 510), "Real Claude Code session, shortened. Film: Cosmic Dawn, NASA.", font=SMALL, fill=DIM)
    frames.append(im)
    times.append(ms)


for n in range(0, len(QUESTION) + 1, 4):
    draw(QUESTION[:n], cursor=True, ms=70)
draw(QUESTION, ms=500)
for n, step in enumerate(STEPS, 1):
    draw(QUESTION, steps=n, ms=step[2])
for n in range(1, len(ANSWER) + 1):
    draw(QUESTION, steps=len(STEPS), answer=n, ms=650 if n < len(ANSWER) else 5000)
target = Path(__file__).resolve().parent.parent / "docs" / "demo.gif"
small = [f.quantize(48, dither=Image.Dither.NONE) for f in frames]
small[0].save(target, save_all=True, append_images=small[1:], duration=times, loop=0, optimize=True)
print(target, target.stat().st_size // 1000, "kB", len(frames), "frames")
