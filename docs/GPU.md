# Whisper device selection and recovery

With `transcribe.device=auto`, GuideForge asks `ctranslate2.get_cuda_device_count()` whether CUDA is usable. A positive count selects CUDA, the configured gpu_model (medium by default), and float16. Otherwise it selects CPU, cpu_model (small by default), and int8. An explicitly configured model name is passed unchanged.

macOS runs on CPU in this design. It does not use Metal/MPS for Whisper. Run `python run.py doctor` to see the installed yt-dlp version, faster_whisper import status, usable CUDA count and selected Whisper model/device/compute type. CUDA being unavailable is a warning; CPU operation is supported.

On Windows, setup installs `requirements-cuda.txt` when nvidia-smi is present. Before importing faster_whisper, GuideForge adds installed NVIDIA cublas/bin and cudnn/bin directories to DLL search paths and retains their handles with the cached model. If CUDA model initialization or inference fails, it logs the original error and retries on CPU/int8 using cpu_model.

From an activated environment, repair missing NVIDIA runtime packages with:

```text
python -m pip install --force-reinstall -r requirements-cuda.txt
python run.py doctor
```

Also update the NVIDIA driver using NVIDIA's official installer for your GPU. The Python packages supply user-space CUDA libraries; a working driver is still required.

## Actual fallback test on this Mac, 2026-12-09

I explicitly requested CUDA with both gpu_model and cpu_model set to tiny for this diagnostic only. The normal committed auto/small/medium defaults were unchanged. The real faster-whisper model constructor raised:

```text
This CTranslate2 package was not compiled with CUDA support
```

GuideForge logged that exact error plus `see docs/GPU.md`, then successfully returned a real WhisperModel on cpu/int8. Doctor independently reported zero usable CUDA devices and selected small/cpu/int8 for the normal auto configuration. This was an actual model-loading test, not the simulated fallback used by the offline suite.

## Decoder compatibility

The first live transcription exposed faster-whisper 1.2.1 passing metadata_errors to PyAV 19, which removed that argument. `requirements.txt` includes `av<19`; PyAV 18.1.1 successfully replaced 19.0.2 locally. See the [upstream compatibility issue](https://github.com/SYSTRAN/faster-whisper/issues/1589). Reinstall requirements after pulling so a fresh machine receives a compatible decoder.

## Part 6 images and depth

The default image provider is codex_imagegen: image generation uses the saved Codex login and imagegen tool, with no SDXL download and no local image GPU requirement. `python run.py images setup` performs one real Codex image test and writes docs/CODEX_IMAGEGEN.md; `python run.py images test "a red sports car on a coastal highway at sunset"` writes data/previews/image_test.png. If the current login or CLI cannot generate images, the command reports that limitation rather than silently selecting a different provider.

Both setup scripts install torch/torchvision from PyPI and requirements-depth.txt. The depth model is small (roughly 100 MB of weights) and CPU is supported. The model is loaded lazily when a scene actually needs depth; an unavailable model yields a warned gradient, while flat/UI/background scenes skip it. GPU caches and registered Whisper/image/depth models are released before and after GPU stages.

Local SDXL is optional. Set providers.image to diffusers_local in config/local.json, then run `scripts/setup_mac.sh --with-local-images` or `scripts/setup_windows.ps1 -WithLocalImages`. On Windows this optional flag selects cu124 for a driver reporting CUDA 12.4+, or cu121 for an older CUDA report, and records the chosen wheel index here. Without the flag neither script installs Diffusers or a CUDA-index torch wheel.

The optional SDXL weights require about 7 GB under images.hf_cache (default data/cache/hf), plus package and temporary download space. On an 8 GB NVIDIA GPU with CPU offload, allow roughly 20–90 seconds per image at 25 steps; this is a planning estimate, not a measurement on this machine. Lower images.steps for faster drafts. For out-of-memory reduce images.gen_vertical/gen_landscape, keep CPU offload auto, close GPU applications, and resume the job; the provider tries one 25-percent smaller generation before reporting a clear error. MPS uses slicing and retries flat float16 images with float32.

No SDXL weights were downloaded for Part 6 implementation or acceptance. Windows VRAM measurements must be run on the target PC with `nvidia-smi --query-gpu=memory.used --format=csv,noheader` before and after the visuals command.
