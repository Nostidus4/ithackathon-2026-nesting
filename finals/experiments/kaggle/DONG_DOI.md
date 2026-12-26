# Chạy giúp thực nghiệm bằng tài khoản Kaggle của chính bạn

Mỗi người dùng tài khoản của mình, trên máy của mình. Không gửi token cho nhau. Mọi thứ tải lên đều để private.

1. Cài: `pip install kaggle`, rồi tạo API token trong Kaggle > Settings và lưu vào `~/.kaggle/my_token` (không commit file này).
2. Lấy code: `git fetch && git switch finals/f4-prior && cd finals/experiments/kaggle`
3. Chạy (đổi SEED theo bảng; 4 phiên, mỗi phiên khoảng 70 phút cộng thời gian build lần đầu):

```bash
export KAGGLE_TOKEN_FILE=~/.kaggle/my_token KAGGLE_BIN=$(which kaggle) SEED=3
python kr.py run origin/finals/f1-schedule --name arms-seed$SEED --extra arms --shards 4 --max-parallel 4 \
  --cmd "python \$EXTRA/arms.py \$OUT/arms.jsonl $SEED 700 {i}"
```

4. Kết quả nằm ở `.cache/arms-seed$SEED/*/arms.jsonl`. Kéo các file đó vào một comment ở issue #44.

| Người | SEED |
|---|---|
| Bạn thứ nhất | 3 |
| Bạn thứ hai | 4 |

Vì sao 700 giây: CPU cloud chậm hơn máy M1 Pro của nhóm nhiều lần (đo trên Colab), chạy 240 giây sẽ bất lợi cho các hướng cần thời gian.
