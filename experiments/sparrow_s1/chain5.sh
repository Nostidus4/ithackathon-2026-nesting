cd /Users/mac/Documents/ITHackathon; source .venv/bin/activate; cd experiments/sparrow_s1
while pgrep -f chain3.sh >/dev/null; do sleep 20; done
python -u drive.py ceilfix
echo FIX_DONE
