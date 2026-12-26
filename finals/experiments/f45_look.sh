#!/bin/bash
# F45 (#120, experiments/F45.md): main against the look-ahead options, on this computer, started by a person.
#   bash experiments/f45_look.sh --dry       the list of runs and the expected finishing time; runs nothing
#   bash experiments/f45_look.sh             runs; the same command again continues after an interruption
#   bash experiments/f45_look.sh --report    the report of what is finished so far
# Settings by environment variables: NAMES (or all), SEEDS, BUDGET, ARMS, LIMITS, MODE, THREADS, STAGE (1 = development, 2 = decision on all orders), TAG.
# Two orders at a time, each on its own half of the cores. All arms of one (order, seed) run one after another on the same half; their order rotates with
# the seed. ENGINE_BIN set: that engine is used, nothing is built (tests with the fake engine).
cd "$(dirname "$0")/.." || exit 1
WHAT=${1:-run}; case "$WHAT" in run|--dry|--report) ;; *) sed -n '2,9p' experiments/f45_look.sh; exit 2;; esac
ALL=9968,V3207-BLUE,228,PPJ-QJM-002-100CT,232161,44720,54304,IN51,282626,Z80252,dev3-105-pcs
export NAMES=${NAMES:-9968,V3207-BLUE} BUDGET=${BUDGET:-1800} ARMS=${ARMS:-base,look,roll,both} MODE=${MODE:-free} THREADS=${THREADS:-16} STAGE=${STAGE:-1}
[ "$NAMES" = all ] && NAMES=$ALL
if [ "$STAGE" = 2 ]; then SEEDS=${SEEDS:-20,21,22}; else SEEDS=${SEEDS:-0,1}; fi; export SEEDS
export LIMITS=${LIMITS:-'{"max_length":8000,"max_layers":80}'}
CFGS=${CFGS:-'{"base":{},"look":{"look":0.6},"roll":{"rollout":16,"roll_secs":5},"both":{"look":0.6,"rollout":16,"roll_secs":5}}'}
PY=${PY:-$HOME/finals-venv/bin/python}; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 SOLVER_PROCS=$THREADS
die() { echo "$*" >&2; exit 1; }
CPUS=$(nproc --all); [ $((2 * THREADS)) -le "$CPUS" ] || die "THREADS=$THREADS cần $((2 * THREADS)) luồng, máy chỉ có $CPUS."                # plain nproc obeys OMP_NUM_THREADS
CFGS=$(CFGS=$CFGS $PY -c 'import json,os; c = json.loads(os.environ["CFGS"]); print(json.dumps({a: c[a] for a in dict.fromkeys(os.environ["ARMS"].split(","))}))') || die "ARMS=$ARMS: có tên không nằm trong CFGS."; export CFGS
if [ "$STAGE" = 2 ]; then
  [ "$(tr , '\n' <<< "$NAMES" | sort)" = "$(tr , '\n' <<< "$ALL" | sort)" ] || die "STAGE=2 là lần quyết định: cần NAMES=all."
  [[ ",$SEEDS," =~ ,(0|1|10|11|12|13|14), ]] && die "STAGE=2 cần seed chưa từng dùng (0, 1, 10-14 đã dùng)."
fi
N=$(cksum <<< "$NAMES|$SEEDS|$BUDGET|$MODE|$THREADS|$LIMITS|$CFGS" | cut -d' ' -f1)
DIR=runs/f45/${TAG:-s$STAGE-b$BUDGET-$N}; A=$(tr , '\n' <<< "$NAMES" | sed -n '1~2p' | paste -sd,); B=$(tr , '\n' <<< "$NAMES" | sed -n '2~2p' | paste -sd,); export DIR A B
log() { echo "$(date '+%d/%m %T') $*" | tee -a "$DIR/f45.log"; }

plan() { $PY - <<'P'
import json, math, os, sys, time
sys.path.insert(0, "experiments"); import f22_orders as F
E = os.environ; cfgs = json.loads(E["CFGS"]); budget = float(E["BUDGET"]); seeds = [int(s) for s in E["SEEDS"].split(",")]; code = F.code_hash(); ends = [0]; now = time.time(); T = int(E["THREADS"]); left = 0
clock = lambda s: time.strftime("%d/%m %H:%M", time.localtime(now + s))
if "base" not in cfgs: sys.exit("ARMS phải có base.")
print(f"Thư mục {E['DIR']}, code {code}, {budget:g} s mỗi lượt, {T} luồng mỗi đơn, chế độ {E['MODE']}, giới hạn {E['LIMITS']}\nNhánh: {json.dumps(cfgs)}")
for i, g in enumerate("AB"):
    if not E[g]: continue
    jobs = F.make_jobs(F.load_orders(F.FIN / "data", E[g], E["MODE"], json.loads(E["LIMITS"])), seeds, cfgs, budget, T, f"local {os.uname().nodename}", "known", code, ""); t = 0
    rows = [r for r in F.read_rows(f"{E['DIR']}/{g.lower()}.jsonl") if r["status"] != "lost"]; have = {F.key(r) for r in rows}
    print(f"\nLuồng {i * T}-{(i + 1) * T - 1}:")
    for j in jobs:
        names = list(j["cfgs"]); k = j["rotate"] % len(names)
        for c in names[k:] + names[:k]:
            ok = F.key(F.tags(j, c)) in have; print(f"  {'xong rồi   ' if ok else clock(t)}  {j['dataset']:20s} seed {j['seed']:<3d} {c}")
            if not ok: t += budget + F.OVERHEAD; left += 1
    ends.append(t)
unknown = F.unknown_keys(cfgs)
if unknown: sys.exit("Code chưa dùng các khóa: " + ", ".join(unknown))
from server import endgame, planner                       # "look" works in the endgame, which a short budget or few threads leave out
ahead = budget - min(17.0, .13 * budget); share = planner.CFG["end_share"]
if any(c.get("look") for c in cfgs.values()) and (T < endgame.WORKERS or share * ahead < endgame.MIN_SECONDS): print(f"\nCHÚ Ý: BUDGET hoặc THREADS quá nhỏ nên không có bước nén cuối giờ, look sẽ không chạy (cần từ {math.ceil(endgame.MIN_SECONDS / share / .87)} s và {endgame.WORKERS} luồng).")
print(f"\nCòn {left} lượt chạy, khoảng {max(ends) / 3600:.1f} giờ, xong lúc {clock(max(ends))}.")
P
}

merge() { cat "$DIR/a.jsonl" "$DIR/b.jsonl" 2>/dev/null > "$DIR/all.jsonl"; [ -s "$DIR/all.jsonl" ]; }
report() { merge || die "Chưa có kết quả trong $DIR."; $PY experiments/f22_orders.py report "$DIR/all.jsonl" | tee "$DIR/report.txt"; }

[ "$WHAT" = --report ] && { report; exit; }
SET="names=$NAMES seeds=$SEEDS budget=$BUDGET mode=$MODE threads=$THREADS limits=$LIMITS cfgs=$CFGS stage=$STAGE code=$($PY -c 'import sys; sys.path.insert(0, "experiments"); import f22_orders as F; print(F.code_hash())')"
[ -f "$DIR/settings.txt" ] && [ "$(cat "$DIR/settings.txt")" != "$SET" ] && die "$DIR đã có kết quả với cài đặt hoặc code khác:
  cũ:  $(cat "$DIR/settings.txt")
  mới: $SET
Trả code và cài đặt về như cũ để chạy tiếp, hoặc đặt TAG=<tên mới> để đo lại từ đầu."
plan || exit 1
[ "$WHAT" = --dry ] && exit 0

exec 9> /tmp/f45_look.lock; flock -n 9 || die "Một lượt đo F45 khác đang chạy trên máy này."
mkdir -p "$DIR" || exit 1; echo "$SET" > "$DIR/settings.txt"
if [ -z "$ENGINE_BIN" ]; then
  export CARGO_TARGET_DIR=$HOME/main-target; ENGINE_BIN=$PWD/$DIR/marker                # an own copy: another worktree may build into the same target folder meanwhile
  [ -x "$ENGINE_BIN" ] || { (cd engine && ~/.cargo/bin/cargo build --release -q -p marker) && cp "$CARGO_TARGET_DIR/release/marker" "$ENGINE_BIN.tmp" && mv "$ENGINE_BIN.tmp" "$ENGINE_BIN"; } || die "Build engine lỗi."
fi; export ENGINE_BIN
awk '$1 > 4 {print "CHÚ Ý: máy đang bận (tải " $1 "); đóng chương trình nặng để kết quả công bằng."}' /proc/loadavg
go() { exec 9>&-; exec taskset -c "$1" "$PY" experiments/f22_orders.py run --stage "$STAGE" --names "$2" --seeds "$SEEDS" --budget "$BUDGET" --mode "$MODE" --limits "$LIMITS" --cfgs "$CFGS" \
         --procs "$THREADS" --max-core-hours 1000000 --out "$DIR/$3.jsonl" >> "$DIR/$3.log" 2>&1; }      # the limit in core-hours guards the bill of Modal, not this computer
PA= PB=
halt() { trap '' INT TERM HUP; kill -TERM $PA $PB 2>/dev/null; wait; log "DỪNG GIỮA CHỪNG: các lượt đã xong được giữ, gõ lại đúng lệnh cũ để chạy tiếp."; exit 130; }
trap halt INT TERM HUP
log "BẮT ĐẦU $DIR (tiến độ: tail -f finals/$DIR/a.log, b.log)"
go "0-$((THREADS - 1))" "$A" a & PA=$!
[ -n "$B" ] && { go "$THREADS-$((2 * THREADS - 1))" "$B" b & PB=$!; }
wait $PA; RA=$?; RB=0; [ -n "$PB" ] && { wait $PB; RB=$?; }
trap - INT TERM HUP
[ $RA = 0 ] && [ $RB = 0 ] || { log "LỖI: chương trình đo dừng sớm (mã $RA, $RB); xem cuối $DIR/a.log và b.log."; tail -n 5 "$DIR/a.log" "$DIR/b.log" 2>/dev/null; exit 1; }
report
for c in $(tr , ' ' <<< "$ARMS"); do echo; echo "== xuất JSON của nhánh $c"; $PY experiments/f22_orders.py export "$DIR/all.jsonl" --arm "$c" --out-dir "$DIR/json-$c" || log "CHÚ Ý: nhánh $c có file không hợp lệ, xem $DIR/json-$c/summary.json"; done
grep -q '"status": "lost"\|FAILED JOB' "$DIR/all.jsonl" "$DIR/a.log" "$DIR/b.log" 2>/dev/null && log "CHÚ Ý: có lượt từng bị mất; chạy --dry để xem còn lượt nào."
log "XONG $DIR. Báo cáo: $DIR/report.txt, file JSON: $DIR/json-<nhánh>/"
