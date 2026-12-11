---
title: Koharu
emoji: 🌸
colorFrom: pink
colorTo: indigo
sdk: gradio
sdk_version: 6.33.0
python_version: "3.13"
app_file: app.py
pinned: false
short_description: Koharu's manga translation pipeline on ZeroGPU
---

# Koharu on Hugging Face

A demo of [Koharu](https://koharu.rs)'s pipeline, as the ZeroGPU Space
[mayocream/koharu](https://huggingface.co/spaces/mayocream/koharu): it runs
Koharu's `koharu-pipeline` `run` example on uploaded pages and shows them
translated into the language picked, lettered in Koharu's bundled fonts.
Scripts those don't cover take the system's Noto fonts, as the app takes the
platform's.

The Deploy workflow builds the `run` example from Koharu's `main`, or the ref
it's given, and uploads it with `app.py` to the Space, on every push and once a
day. It needs the
`HF_TOKEN` secret, a token that can write to the Space.

ZeroGPU's image is Debian 12, older than the glibc 2.38 and GCC 13 `libstdc++`
that Koharu's runtime libraries need, so `app.py` starts the binary through
Debian 13's loader with Debian 13's C and C++ libraries, `glibc/`, first on its
library path. Ahead of those goes `cuda-compat/`, NVIDIA's CUDA 13.3 forward
compatibility driver: Koharu's runtime bundles CUDA 13.3, and ZeroGPU's host
driver is 13.2. Models run on the GPU's CUDA; pages are drawn on Mesa's
llvmpipe, since a MIG slice has no graphics.
