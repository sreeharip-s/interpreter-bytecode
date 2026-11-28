# kernel.py - glues the hardware + assembler/compiler together.
# boot -> load a program -> run it.
# the entire "os" is like 50 lines and honestly that's fine.

from pathlib import Path

import virtual_machine._hardware.ram as RAM  # imports ma ram.py module
from virtual_machine._hardware.cpu import CPU
from virtual_machine.assembler import Assembler
from virtual_machine.bin.fileop import FileOpHandler
from virtual_machine.compiler import compile_source


class Kernel:
    def __init__(self, ram=None):
        self.ram = ram if ram is not None else RAM
        self.cpu = None
        self.file_ops = FileOpHandler()
        self.program = None

    def boot(self, verbose=True):
        if verbose:
            print("[BOOT] Initializing hardware layers...")
            # we can count its keysssssssssssssssssss
            total_slots = len(self.ram.memory_space)
            print(f"[KERNEL] Detected RAM capacity: {total_slots} addressable slots.")

        self.ram.reset()
        # boot up cpu
        self.cpu = CPU(self.ram)
        self.program = None
        return self

    def load(self, source, assembly=False):
        # reset ram first so old programs don't stick around
        # (memory leaks are a real os problem, we're not doing that today)
        self.ram.reset()

        if assembly:
            program = Assembler().assemble(source)
        else:
            program = Assembler().assemble(compile_source(source))

        program.load_into(self.ram, reset=False)
        self.program = program
        return program

    def load_file(self, path, assembly=None):
        if assembly is None:
            assembly = Path(path).suffix.lower() in (".asm", ".s", ".bytecode")
        text = self.file_ops.read(path)
        return self.load(text, assembly=assembly)

    def run(self, trace=False, max_steps=100_000):
        if self.cpu is None:
            self.boot(verbose=False)

        # fresh cpu every run, no leftover state
        self.cpu = CPU(self.ram, trace=trace)
        return self.cpu.run(max_steps=max_steps)

    # little convenience wrappers so main.py stays short
    def run_source(self, source, assembly=False, trace=False, max_steps=100_000):
        self.load(source, assembly=assembly)
        return self.run(trace=trace, max_steps=max_steps)

    def run_file(self, path, assembly=None, trace=False, max_steps=100_000):
        self.load_file(path, assembly=assembly)
        return self.run(trace=trace, max_steps=max_steps)
