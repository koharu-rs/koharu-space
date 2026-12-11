import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import gradio as gr
import spaces

HERE = Path(__file__).parent
RUN = HERE / "bin" / "run"
RUNTIME = HERE / "glibc"
COMPAT = HERE / "cuda-compat"
TEMP = Path(tempfile.gettempdir())
WORK = TEMP / "koharu-runs"
READY = TEMP / "koharu-ready"
MAX_PAGES = 8
KEEP = 30 * 60

# Koharu's translation targets, packages/koharu/lib/translation.ts's, by their
# English names as its interface in English lists them.
LANGUAGES = [
    ("Arabic", "ar"),
    ("Bangla", "bn"),
    ("Belarusian", "be"),
    ("Brazilian Portuguese", "pt-BR"),
    ("Bulgarian", "bg"),
    ("Burmese", "my"),
    ("Cantonese", "yue"),
    ("Czech", "cs"),
    ("Dutch", "nl"),
    ("English", "en"),
    ("Filipino", "fil"),
    ("French", "fr"),
    ("German", "de"),
    ("Gujarati", "gu"),
    ("Hebrew", "he"),
    ("Hindi", "hi"),
    ("Hungarian", "hu"),
    ("Indonesian", "id"),
    ("Italian", "it"),
    ("Japanese", "ja"),
    ("Kazakh", "kk"),
    ("Khmer", "km"),
    ("Korean", "ko"),
    ("Malay", "ms"),
    ("Marathi", "mr"),
    ("Mongolian", "mn"),
    ("Persian", "fa"),
    ("Polish", "pl"),
    ("Portuguese", "pt"),
    ("Russian", "ru"),
    ("Simplified Chinese", "zh-Hans"),
    ("Spanish", "es"),
    ("Tamil", "ta"),
    ("Telugu", "te"),
    ("Thai", "th"),
    ("Tibetan", "bo"),
    ("Traditional Chinese", "zh-Hant"),
    ("Turkish", "tr"),
    ("Ukrainian", "uk"),
    ("Urdu", "ur"),
    ("Uyghur", "ug"),
    ("Vietnamese", "vi"),
]

# The binary starts through Debian 13's loader, with NVIDIA's CUDA 13.3 forward
# compatibility driver and Debian 13's C and C++ libraries ahead of the image's
# own; README.md says why. Repository files lose their executable bit, so the
# loader runs from a copy.
LOADER = TEMP / "ld-linux-x86-64.so.2"
shutil.copyfile(RUNTIME / "ld-linux-x86-64.so.2", LOADER)
LOADER.chmod(0o755)
LIBRARY_PATH = ":".join(
    [str(COMPAT), str(RUNTIME), "/usr/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu"]
)
WORK.mkdir(exist_ok=True)


def sweep():
    """Deletes runs older than KEEP, every few minutes, uploads included."""
    while True:
        for run in WORK.iterdir():
            if time.time() - run.stat().st_mtime > KEEP:
                shutil.rmtree(run, ignore_errors=True)
        time.sleep(300)


threading.Thread(target=sweep, daemon=True).start()


def gpu_time(files, language):
    # The first run after the Space starts downloads the runtime, models and
    # fonts: about 55 s for two pages, against 7 s once they're in the store.
    if not READY.exists():
        return 120
    return min(120, 30 + 5 * len(files or []))


@spaces.GPU(duration=gpu_time)
def translate(files, language):
    if not files:
        raise gr.Error("Add at least one page.")
    if len(files) > MAX_PAGES:
        raise gr.Error(f"Up to {MAX_PAGES} pages at a time.")
    run = Path(tempfile.mkdtemp(dir=WORK))
    pages, out = run / "pages", run / "out"
    pages.mkdir()
    for number, file in enumerate(files, 1):
        shutil.copyfile(file, pages / f"{number:03}{Path(file).suffix.lower()}")
    command = [
        str(LOADER),
        "--library-path",
        LIBRARY_PATH,
        str(RUN),
        "--target",
        language,
        "--out",
        str(out),
        str(pages),
    ]
    log = []
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={**os.environ, "RUST_LOG": "warn"},
    ) as process:
        for line in process.stdout:
            log.append(line.rstrip())
            yield None, "\n".join(log[-40:])
    shutil.rmtree(pages, ignore_errors=True)
    if process.returncode:
        raise gr.Error("The run failed; the log shows why.")
    READY.touch()
    yield [str(final) for final in sorted(out.glob("*_final.png"))], "\n".join(log[-40:])


NOTE = f"""
# Koharu

[Koharu](https://koharu.rs) is a manga translator that runs on your own
computer. This demo runs its pipeline on a shared Hugging Face GPU: it finds
the text on each page, reads it, cleans it from the art, translates it, and
letters the translation.

Up to {MAX_PAGES} pages at a time. Uploaded pages and results are deleted
within an hour. The first run after the Space wakes downloads the models and
takes a few minutes. This demo isn't supported: to translate for real,
[download Koharu](https://github.com/koharu-rs/koharu/releases).
"""

with gr.Blocks(title="Koharu", delete_cache=(600, 1800)) as demo:
    gr.Markdown(NOTE)
    with gr.Row():
        with gr.Column():
            files = gr.File(label="Pages", file_count="multiple", file_types=["image"])
            language = gr.Dropdown(LANGUAGES, value="en", label="Translate into")
            button = gr.Button("Translate", variant="primary")
        with gr.Column():
            gallery = gr.Gallery(label="Translated", columns=2, height="auto")
    log = gr.Textbox(label="Log", lines=8, max_lines=8, autoscroll=True)
    button.click(translate, inputs=[files, language], outputs=[gallery, log], api_name="translate")

demo.queue(default_concurrency_limit=1).launch()
