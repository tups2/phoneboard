#!/usr/bin/env bash
# Chạy Holo4-35B-A3B (NVFP4) trên DGX Spark thành API tương thích OpenAI.
# Dùng:  bash setup.sh          cài / khởi động lại
#        bash setup.sh stop     dừng và gỡ container
# Tuỳ chỉnh bằng biến môi trường: LAN_IP PORT MODEL IMAGE GPU_MEM MAX_LEN
set -euo pipefail

NAME=win-agent-llm
MODEL=${MODEL:-Hcompany/Holo4-35B-A3B-NVFP4}
SERVED=holo4-35b-a3b
IMAGE=${IMAGE:-vllm/vllm-openai:v0.28.0}   # Holo4 cần vLLM >= 0.28
PORT=${PORT:-8000}
GPU_MEM=${GPU_MEM:-0.5}
MAX_LEN=${MAX_LEN:-65536}
KEY_FILE="$HOME/.config/win-agent/api_key"

die() { echo "LỖI: $*" >&2; exit 1; }

command -v docker >/dev/null || die "chưa có Docker."
DOCKER=(docker)
if ! docker info >/dev/null 2>&1; then
  echo "Docker cần quyền quản trị, có thể sẽ hỏi mật khẩu sudo."
  DOCKER=(sudo docker)
  "${DOCKER[@]}" info >/dev/null || die "không kết nối được Docker."
fi

if [ "${1:-}" = stop ]; then
  "${DOCKER[@]}" rm -f "$NAME"
  exit 0
fi

command -v nvidia-smi >/dev/null || die "không thấy GPU NVIDIA. Script này phải chạy trên DGX Spark."

# Chỉ mở cổng trên địa chỉ LAN, không mở trên mọi card mạng.
LAN_IP=${LAN_IP:-$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')}
[[ "$LAN_IP" =~ ^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.) ]] ||
  die "không tìm được IP mạng nội bộ. Chạy lại: LAN_IP=192.168.x.x bash setup.sh"

mkdir -p "$(dirname "$KEY_FILE")" "$HOME/.cache/huggingface"
[ -s "$KEY_FILE" ] || (umask 077; od -An -N24 -tx1 /dev/urandom | tr -d ' \n' > "$KEY_FILE")
VLLM_API_KEY=$(cat "$KEY_FILE")

echo "Tải $IMAGE ..."
"${DOCKER[@]}" pull "$IMAGE"
"${DOCKER[@]}" rm -f "$NAME" >/dev/null 2>&1 || true

# Khoá truyền qua file để không lộ trong danh sách tiến trình.
ENV_FILE=$(mktemp); trap 'rm -f "$ENV_FILE"' EXIT
echo "VLLM_API_KEY=$VLLM_API_KEY" > "$ENV_FILE"

"${DOCKER[@]}" run -d --name "$NAME" --restart unless-stopped \
  --gpus all --ipc=host -p "$LAN_IP:$PORT:8000" --env-file "$ENV_FILE" \
  -v "$HOME/.cache/huggingface:/root/.cache/huggingface" \
  "$IMAGE" "$MODEL" \
  --served-model-name "$SERVED" --host 0.0.0.0 --port 8000 \
  --max-model-len "$MAX_LEN" --gpu-memory-utilization "$GPU_MEM" \
  --max-num-seqs 4 --enable-prefix-caching \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder \
  --reasoning-parser qwen3 >/dev/null

echo "Đang tải và nạp mô hình (lần đầu khoảng 23 GB)..."
echo "Xem tiến độ ở cửa sổ khác: ${DOCKER[*]} logs -f $NAME"
until curl -sf "http://$LAN_IP:$PORT/health" >/dev/null 2>&1; do
  restarts=$("${DOCKER[@]}" inspect -f '{{.RestartCount}}' "$NAME")
  if [ "$restarts" -gt 0 ]; then
    "${DOCKER[@]}" logs --tail 60 "$NAME" >&2
    "${DOCKER[@]}" rm -f "$NAME" >/dev/null
    die "mô hình không khởi động được, xem log ở trên."
  fi
  sleep 5
done

cat <<EOF

XONG. Nhập hai giá trị này trên máy Windows khi run.bat hỏi:
  Địa chỉ : http://$LAN_IP:$PORT/v1
  API key : $VLLM_API_KEY
EOF
