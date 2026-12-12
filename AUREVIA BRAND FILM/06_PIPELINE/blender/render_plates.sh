#!/bin/bash
# Renders every CG plate of the film into ../work/render/<shot>/f####.png.
# Resumable: frames that already exist are skipped, so after an interruption
# simply run it again.   usage: ./render_plates.sh [S0102] [S04B] [S04A]
set -u
cd "$(dirname "$0")"
OUT=../work/render
mkdir -p "$OUT"
JOBS=("$@"); [ ${#JOBS[@]} -eq 0 ] && JOBS=(S0102 S04B S04A)
for job in "${JOBS[@]}"; do
  case "$job" in
    S0102) python3 s0102_monolith.py -- out=$OUT/S0102 res=1080 spp=24 frames=0-215 >> $OUT/S0102.log 2>&1 ;;
    S04B)  python3 s04b_mark.py      -- out=$OUT/S04B  res=1080 spp=24 frames=0-96  >> $OUT/S04B.log 2>&1 ;;   # 96: the edit slips S04-B one frame
    S04A)  python3 s04a_nave.py      -- out=$OUT/S04A  res=900  spp=20 frames=0-95  >> $OUT/S04A.log 2>&1 ;;
    *) echo "unknown shot $job" >&2; exit 1 ;;
  esac || { echo "$job failed, see $OUT/$job.log" >&2; exit 1; }
  echo "$job done $(date -u +%FT%TZ)" >> $OUT/render_plates.done
done
