# Codex image generation

Invocation (prompt on stdin, no model flag):

```text
codex exec --skip-git-repo-check --sandbox workspace-write -
```

Status: passed; seconds: 35.751; image quota charged: 1.
Result discovery: ./out.png in the isolated working directory.
Saved output: data/previews/image_setup.png.
Reference image: setup used none. The real Part 4–6 job successfully used downscaled reference images for scenes s2, s3 and s4; the provider invoked `codex exec --skip-git-repo-check --sandbox workspace-write -i <isolated reference.png> -`. Each passed the difference-hash threshold on its first attempt. A later weapon-reference scene was rejected by the service safety system; that is recorded as a failed scene, not an unavailable login.
The provider uses the saved Codex login and the imagegen skill. It never passes -m, and never downloads SDXL.

The red sports car acceptance test also succeeded: 35.783 seconds, one image call, saved to data/previews/image_test.png. The prompt and response audit is stored under data/logs/image_calls/.
