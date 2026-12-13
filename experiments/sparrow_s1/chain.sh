cd /Users/mac/Documents/ITHackathon; source .venv/bin/activate; cd experiments/sparrow_s1
python -u drive.py s4 && python pick_split.py && python -u drive.py b && python -u drive.py c && python -u drive.py ceil && python -u drive.py a
echo CHAIN_DONE
