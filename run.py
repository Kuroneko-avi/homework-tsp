import time
_START = time.perf_counter()
from tsp_pk.cli import main
if __name__ == '__main__':
    raise SystemExit(main(_START))
