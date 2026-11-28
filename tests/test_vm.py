# test_vm.py - quick checks for the hardware, assembler, compiler and cli.
# run with: python -m unittest discover -s tests -v

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import main as cli
import virtual_machine._hardware.ram as RAM
from virtual_machine._hardware.cpu import CPU
from virtual_machine.assembler import Assembler, AssemblerError
from virtual_machine.compiler import CompileError, compile_source
from virtual_machine.kernel import Kernel


def run_cpu():
    # tiny helper so the tests don't repeat themselves 50 times
    out = io.StringIO()
    with redirect_stdout(out):
        CPU(RAM).run()
    return out.getvalue().splitlines()


def run_asm(source):
    RAM.reset()
    program = Assembler().assemble(source)
    program.load_into(RAM, reset=False)
    return run_cpu()


def run_source(source):
    RAM.reset()
    program = Assembler().assemble(compile_source(source))
    program.load_into(RAM, reset=False)
    return run_cpu()


def src(*lines):
    # join lines so the test programs don't need triple quotes
    return "\n".join(lines)


class TestRam(unittest.TestCase):
    def setUp(self):
        RAM.resize(256)

    def test_load_read_write(self):
        RAM.reset()
        RAM.load(3, ["LDA", 5])
        self.assertEqual(RAM.read(3), ["LDA", 5])

        RAM.write(4, 42)
        self.assertEqual(RAM.peek(4), 42)

        RAM.reset()
        self.assertEqual(RAM.read(3), [])

    def test_bad_address(self):
        with self.assertRaises(KeyError):
            RAM.write(9999, 1)

    def test_memory_address_free(self):
        # async free just clears the slot after sleeping
        import asyncio

        RAM.write(5, 10)
        handle = RAM.init(5)
        asyncio.run(handle.free())
        self.assertEqual(RAM.read(5), [])


class TestCpu(unittest.TestCase):
    def setUp(self):
        RAM.resize(256)

    def test_arithmetic(self):
        lines = run_asm(src(
            "LDA 5",
            "ADD 3",
            "SUBT 2",
            "OUT",
            "HLT",
        ))
        self.assertEqual(lines, ["6"])

    def test_labels_and_data(self):
        lines = run_asm(src(
            ".DATA",
            "x: .word 7",
            ".CODE",
            "LDM x",
            "OUT",
            "HLT",
        ))
        self.assertEqual(lines, ["7"])

    def test_jump_loop(self):
        lines = run_asm(src(
            "LDA 0",
            "loop: ADD 1",
            "CMP 3",
            "JLT loop",
            "OUT",
            "HLT",
        ))
        self.assertEqual(lines, ["3"])

    def test_unknown_opcode(self):
        RAM.reset()
        RAM.load(0, "NOPE")
        with self.assertRaises(ValueError):
            CPU(RAM).run()

    def test_max_steps(self):
        RAM.reset()
        RAM.load(0, "JMP", 0)
        with self.assertRaises(RuntimeError):
            CPU(RAM).run(max_steps=10)


class TestAssembler(unittest.TestCase):
    def setUp(self):
        RAM.resize(256)

    def test_duplicate_label(self):
        with self.assertRaises(AssemblerError):
            Assembler().assemble("x: .word 1\nx: .word 2")

    def test_bad_operand(self):
        with self.assertRaises(AssemblerError):
            Assembler().assemble("LDA missing_label")

    def test_disassemble(self):
        program = Assembler().assemble("LDA 5\nOUT\nHLT")
        text = program.disassemble()
        self.assertIn("LDA", text)
        self.assertIn("HLT", text)


class TestCompiler(unittest.TestCase):
    def setUp(self):
        RAM.resize(256)

    def test_sample(self):
        lines = run_source(src(
            "x = 1",
            "y = 2",
            "print(x+y)",
        ))
        self.assertEqual(lines, ["3"])

    def test_while(self):
        lines = run_source(src(
            "i = 0",
            "while i < 3:",
            "    print(i)",
            "    i += 1",
        ))
        self.assertEqual(lines, ["0", "1", "2"])

    def test_if_else(self):
        lines = run_source(src(
            "x = 4",
            "if x > 2:",
            '    print("big")',
            "else:",
            '    print("small")',
        ))
        self.assertEqual(lines, ["big"])

    def test_elif(self):
        lines = run_source(src(
            "x = 2",
            "if x == 1:",
            '    print("one")',
            "elif x == 2:",
            '    print("two")',
            "else:",
            '    print("other")',
        ))
        self.assertEqual(lines, ["two"])

    def test_break_and_continue(self):
        lines = run_source(src(
            "i = 0",
            "while i < 10:",
            "    i += 1",
            "    if i % 2 == 0:",
            "        continue",
            "    print(i)",
            "    if i > 5:",
            "        break",
        ))
        self.assertEqual(lines, ["1", "3", "5", "7"])

    def test_logic(self):
        lines = run_source(src(
            "print(1 < 2 and 2 < 3)",
            "print(1 < 2 or 2 > 3)",
            "print(not 0)",
            "print(not 5)",
        ))
        self.assertEqual(lines, ["1", "1", "1", "0"])

    def test_numbers(self):
        lines = run_source(src(
            "x = -2",
            "print(x * 1.5)",
            "print(7 // 2, 7 % 2)",
        ))
        self.assertEqual(lines, ["-3.0", "3 1"])

    def test_print_spacing(self):
        lines = run_source(src(
            "x = 7",
            'print("hello", x, 42)',
            "print()",
        ))
        self.assertEqual(lines, ["hello 7 42", ""])

    def test_undefined_variable(self):
        with self.assertRaises(CompileError):
            compile_source("print(nope)")

    def test_bad_indent(self):
        with self.assertRaises(CompileError):
            compile_source("if 1:\nprint(2)")


class TestKernelAndCli(unittest.TestCase):
    def setUp(self):
        RAM.resize(256)

    def test_kernel_run_source(self):
        kernel = Kernel().boot(verbose=False)
        out = io.StringIO()
        with redirect_stdout(out):
            kernel.run_source("print(6 * 7)")
        self.assertEqual(out.getvalue().strip(), "42")

    def test_cli_runs_sample(self):
        sample = Path(__file__).resolve().parents[1] / "sample.py"
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main([str(sample), "--quiet"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), "3")


if __name__ == "__main__":
    unittest.main()
