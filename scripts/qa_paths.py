from pathlib import Path


QA_ROOT = Path(__file__).resolve().parents[1] / 'tmp' / 'tests' / 'qa'
QA_ROOT.mkdir(parents=True, exist_ok=True)
