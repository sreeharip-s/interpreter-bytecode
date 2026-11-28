# main.py - command line entry point.
# usage:
#   python main.py sample.py
#   python main.py program.asm
#   python main.py --dump sample.py
# argparse handles the boring part.

import argparse
import sys
from pathlib import Path

import virtual_machine._hardware.ram as RAM
from virtual_machine.kernel import Kernel


def build_parser():
    parser = argparse.ArgumentParser(
        prog="interpreter-bytecode",
        description="A tiny bytecode interpreter for a python-ish toy language.",
    )
    parser.add_argument("program", nargs="?", default="sample.py",
                        help="source (.py) or assembly (.asm) file to run")
    parser.add_argument("--asm", action="store_true",
                        help="treat the input file as assembly")
    parser.add_argument("--trace", action="store_true",
                        help="print every instruction as it runs")
    parser.add_argument("--dump", action="store_true",
                        help="show the assembled bytecode before running")
    parser.add_argument("--show-acc", action="store_true",
                        help="print the final accumulator value")
    parser.add_argument("--max-steps", type=int, default=100_000,
                        help="bail out after this many instructions")
    parser.add_argument("--ram-size", type=int, default=None,
                        help="number of addressable ram slots")
    parser.add_argument("--quiet", action="store_true",
                        help="hide the boot messages")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.ram_size is not None:
        try:
            RAM.resize(args.ram_size)
        except ValueError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1

    kernel = Kernel().boot(verbose=not args.quiet)
    assembly = args.asm or Path(args.program).suffix.lower() in (".asm", ".s", ".bytecode")

    try:
        program = kernel.load_file(args.program, assembly=assembly)
        if args.dump:
            print(program.disassemble())
        result = kernel.run(trace=args.trace, max_steps=args.max_steps)
    except (OSError, SyntaxError, ValueError, RuntimeError, ZeroDivisionError) as error:
        # catch the usual suspects so the user gets a real message
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.show_acc:
        print(f"[RESULT] accumulator = {result}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
