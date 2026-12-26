#!/usr/bin/env bash
# Run in a shell that can see just the intended eGPU(s).
# On our two-GPU setup SYCL0 was rear (40 Gbit/s), SYCL1 front (80 Gbit/s).
set -euo pipefail
mode=${1:?pass the mode column from requests.csv}
model_dir=${MODEL_DIR:-.}
export GGML_SYCL_FA_XMX_D256=1 GGML_SYCL_FA_XMX_D256_MIN_KV=65536
export GGML_SYCL_FA_XMX_D256_AB_DIAG=0 GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0
case "$mode" in
    next-*) file=Qwen3-Next-80B-A3B-Instruct-Q4_K_M.gguf ;;
    q4-*) file=Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf ;;
    *) exit 2 ;;
esac
ctx=32768
if [[ $mode == next-rear-first-1-1-256k ]]; then ctx=262144; fi
args=(-m "$model_dir/$file" --alias bench --host 127.0.0.1 --port 18886
      --gpu-layers all --main-gpu 0 -fit off --parallel 1 --cache-ram 0
      --no-context-shift --ctx-size "$ctx" --batch-size 512 --ubatch-size 256
      --flash-attn on --cache-type-k f16 --cache-type-v f16 -lv 4 --jinja --temp 0 --no-host)
case "${mode#*-}" in
    front80|rear40) args+=(--split-mode none --device SYCL0) ;;
    rear-first-1-1|rear-first-1-1-256k) args+=(--split-mode layer --device SYCL0,SYCL1 --tensor-split 1,1) ;;
    front-first-1-1) args+=(--split-mode layer --device SYCL1,SYCL0 --tensor-split 1,1) ;;
    rear-first-3-2) args+=(--split-mode layer --device SYCL0,SYCL1 --tensor-split 3,2) ;;
    rear-first-2-3) args+=(--split-mode layer --device SYCL0,SYCL1 --tensor-split 2,3) ;;
    *) exit 2 ;;
esac
if [[ $mode == q4-* ]]; then
    args+=(--override-tensor per_layer_token_embd.weight=CPU,token_embd.weight=SYCL0
           --chat-template-kwargs '{"enable_thinking":false}')
else
    if [[ $mode == next-front80 || $mode == next-rear40 ]]; then
        args+=(--n-cpu-moe 18)
    fi
    args+=(--override-tensor token_embd.weight=SYCL0)
fi
exec "${LLAMA_SERVER:-llama-server}" "${args[@]}"
