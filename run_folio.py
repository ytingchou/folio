from time import perf_counter
_started = perf_counter()
import sys

if __name__ == "__main__":
    if "--benchmark" in sys.argv:
        from folio.benchmark import run
        i = sys.argv.index("--benchmark")
        raise SystemExit(run(sys.argv[i+1], _started))
    from folio.app import main
    raise SystemExit(main())
