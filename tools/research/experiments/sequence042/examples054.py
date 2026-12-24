"""Check greeting names on internal demonstrations, two isolated pairs and fifteen supplementary videos."""
from current043 import HERE, ROOT, WORK, check, check_examples

if __name__ == '__main__':
    check.WORK = WORK
    WORK.mkdir(exist_ok=True)
    check_examples(ROOT/'tools/research', ROOT, HERE/'examples054.json')
