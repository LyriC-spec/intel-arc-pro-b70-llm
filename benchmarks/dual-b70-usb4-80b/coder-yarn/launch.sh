#!/usr/bin/env bash
set -euo pipefail
export GGML_SYCL_FA_XMX_D256=1 GGML_SYCL_FA_XMX_D256_MIN_KV=65536
export GGML_SYCL_FA_XMX_D256_AB_DIAG=0 GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0
file=Qwen3-Coder-Next-Q4_K_M-00001-of-00004.gguf
override=token_embd.weight=SYCL0
exec "${LLAMA_SERVER:-llama-server}" -m "${MODEL_DIR:-.}/$file" --alias bench \
  --host 127.0.0.1 --port 18886 --gpu-layers all --main-gpu 0 -fit off --parallel 1 \
  --cache-ram 0 --no-context-shift --ctx-size 1015808 --batch-size 512 --ubatch-size 128 \
  --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0 --rope-scaling yarn --rope-scale 4 --yarn-orig-ctx 262144 -lv 4 --jinja --temp 0 --no-host \
  --split-mode layer --device SYCL0,SYCL1 --tensor-split 47,53 --override-tensor "$override"
