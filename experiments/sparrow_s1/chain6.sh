cd /Users/mac/Documents/ITHackathon; source .venv/bin/activate; cd experiments/sparrow_s1
while pgrep -f chain5.sh >/dev/null; do sleep 20; done
python -u drive.py c3
echo C3_DONE
