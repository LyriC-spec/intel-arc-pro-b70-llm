#!/usr/bin/env bash
set -euo pipefail
export GGML_SYCL_FA_XMX_D256=1 GGML_SYCL_FA_XMX_D256_MIN_KV=65536
export GGML_SYCL_FA_XMX_D256_AB_DIAG=0 GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0
case "${1:-}" in
  27B)
    file=Qwen3.8-27B-UD-Q5_K_M.gguf
    override=token_embd.weight=SYCL0
    kwargs=(--chat-template-kwargs '{"enable_thinking":false}') ;;
  Next)
    file=Qwen3-Next-80B-A3B-Instruct-Q4_K_M.gguf
    override=token_embd.weight=SYCL0
    kwargs=() ;;
  Coder)
    file=Qwen3-Coder-Next-Q4_K_M-00001-of-00004.gguf
    override=token_embd.weight=SYCL0
    kwargs=() ;;
  35B)
    file=Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
    override=per_layer_token_embd.weight=CPU,token_embd.weight=SYCL0
    kwargs=(--chat-template-kwargs '{"enable_thinking":false}') ;;
  *) echo 'Usage: bash launch.sh Coder|Next|35B|27B' >&2; exit 2 ;;
esac
exec "${LLAMA_SERVER:-llama-server}" -m "${MODEL_DIR:-.}/$file" --alias bench \
  --host 127.0.0.1 --port 18886 --gpu-layers all --main-gpu 0 -fit off --parallel 1 \
  --cache-ram 0 --no-context-shift --ctx-size 262144 --batch-size 512 --ubatch-size 256 \
  --flash-attn on --cache-type-k f16 --cache-type-v f16 -lv 4 --jinja --temp 0 --no-host \
  --split-mode layer --device SYCL0,SYCL1 --tensor-split 1,1 --override-tensor "$override" "${kwargs[@]}"
