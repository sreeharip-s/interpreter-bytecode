# a petty attempt at making an interpreter

<<<<<<< Updated upstream
> [!WARNING]
> this project has been made with the help of AI either in bug fixes, editing files, adding features, or tests. (not full AI)
=======
An attempt to make an interpreter for a "bytecode" like language in Python.

The project is a small, self-contained virtual machine. It reads either a
Python-ish source file or an assembly file, turns it into instruction packets,
loads those packets into RAM, and runs them on a toy accumulator CPU.

No dependencies. Just Python 3.8+.

## Quick start

```bash
python main.py sample.py
```

`sample.py` is:

```python
x = 1
y = 2
print(x+y)
```

Output:

```text
[BOOT] Initializing hardware layers...
[KERNEL] Detected RAM capacity: 256 addressable slots.
3
```

Useful flags:

```bash
python main.py sample.py --trace        # show every instruction
python main.py sample.py --dump         # show the assembled bytecode
python main.py sample.py --quiet        # hide the boot messages
python main.py sample.py --show-acc     # print the final accumulator
python main.py program.asm              # run assembly instead
python main.py --ram-size 512 sample.py # more memory slots
```

## How it works

```text
sample.py
   |
   v
compiler.py      -> assembly text
   |
   v
assembler.py     -> [(address, [opcode, operand]), ...] + data
   |
   v
ram.py           -> memory slots
   |
   v
cpu.py           -> execute until HLT
```

- `virtual_machine/compiler.py` parses the small Python-like language and
  emits assembly.
- `virtual_machine/assembler.py` resolves labels and produces instruction
  packets plus a data section.
- `virtual_machine/_hardware/ram.py` stores words in addressable slots.
- `virtual_machine/_hardware/cpu.py` fetches, decodes, and executes packets.
- `virtual_machine/kernel.py` wires everything together.
- `virtual_machine/bin/fileop.py` handles reading program files.
- `main.py` is the command line entry point.

## The Python-like language

Supported:

- variables and assignment: `x = 1`, `x += 2`
- arithmetic: `+`, `-`, `*`, `/`, `//`, `%`
- comparisons: `==`, `!=`, `<`, `<=`, `>`, `>=`
- logic: `and`, `or`, `not`
- `print(...)`
- `if` / `elif` / `else`
- `while`
- `break`, `continue`, `pass`
- comments with `#`
- strings, but only inside `print(...)`

Definitely not supported: functions, classes, lists, dicts, imports, `for`
loops, and anything else that would make this a real language. Keep it small.

`print(...)` joins its arguments with spaces and ends with a newline, so
`print("a+b =", a + b)` behaves like Python instead of stacking each value on
its own line.

One small difference: `and` / `or` evaluate to `1` or `0`, not the original
operand like Python does.

Example:

```python
total = 0
i = 1

while i <= 5:
    if i % 2 == 0:
        total += i
    i += 1

print("sum of evens:", total)
```

## Assembly

Assembly is line based. Labels end with `:`, `;` and `#` start comments, and
`.data` / `.code` switch sections.

```asm
.DATA
x: .word 7
y: .word 3

.CODE
LDM x
ADDM y
OUT
HLT
```

### Instructions

| Instruction | What it does |
| --- | --- |
| `NOP` | do nothing |
| `LDA n` | load immediate `n` into the accumulator |
| `LDM addr` | load the value at `addr` into the accumulator |
| `STA addr` | store the accumulator at `addr` |
| `ADD n` / `ADDM addr` | add immediate / memory value |
| `SUBT n` / `SUBM addr` | subtract immediate / memory value |
| `MUL n` / `MULM addr` | multiply immediate / memory value |
| `DIV n` / `DIVM addr` | divide immediate / memory value (float) |
| `IDIV n` / `IDIVM addr` | floor divide immediate / memory value |
| `MOD n` / `MODM addr` | modulo immediate / memory value |
| `CMP n` / `CMPM addr` | compare accumulator, sets zero/less flags |
| `CLX` | clear the accumulator |
| `INC` / `DEC` | add/subtract one |
| `JMP addr` | jump |
| `JZ` / `JE addr` | jump if zero/equal |
| `JNZ` / `JNE addr` | jump if not zero/not equal |
| `JLT` / `JLE` / `JGT` / `JGE addr` | jump if less / less-equal / greater / greater-equal |
| `OUT` | print the accumulator |
| `OUTN` | print the accumulator without a newline |
| `OUTS "text"` | print a string |
| `OUTSN "text"` | print a string without a newline |
| `OUTNL` | print a newline |
| `HLT` | halt |

`SUBT` keeps the original spelling from the first version of the CPU. `SUB` is
accepted as an alias.

### Data directives

| Directive | What it does |
| --- | --- |
| `.word n` / `DW n` / `DB n` | store one value |
| `.string "text"` / `.ASCIZ "text"` | store a string in one slot |
| `.space n` / `.block n` / `RESB n` | reserve `n` zeroed slots |

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests cover the RAM API, CPU instructions, labels/data, jumps, the
compiler, control flow, and an end-to-end run of `sample.py`.

## Project layout

```text
main.py                         CLI entry point
sample.py                       example program
virtual_machine/
  kernel.py                     boot/load/run glue
  assembler.py                  assembly -> packets
  compiler.py                   python-ish -> assembly
  bin/fileop.py                 file reading/writing
  _hardware/
    cpu.py                      accumulator CPU
    ram.py                      memory slots
tests/
  test_vm.py                    unit + end-to-end tests
```
>>>>>>> Stashed changes
