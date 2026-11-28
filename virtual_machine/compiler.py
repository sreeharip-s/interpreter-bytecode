# compiler.py - turns the tiny python-ish stuff (like sample.py) into assembly.
# supported: variables, arithmetic, comparisons, print, if/elif/else, while,
# pass, break, continue, and and/or/not.
# not supported: functions, lists, dicts, imports, classes... keep it small.
# a tiny parser held together by regex and hope.

import ast
import json
import re


class CompileError(SyntaxError):
    pass


_TOKEN_RE = re.compile(
    r"\s*(?:(?P<number>0[xX][0-9a-fA-F]+|0[bB][01]+|(?:\d+\.\d*|\.\d+|\d+))"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<name>[A-Za-z_]\w*)"
    r"|(?P<op>==|!=|<=|>=|//|[-+*/%(),<>]))"
)  # regex soup, but it works

_ASSIGN_RE = re.compile(
    r"^([A-Za-z_]\w*)\s*(\+=|-=|\*=|//=|/=|%=|=)\s*(.+)$"
)


def compile_source(source):
    statements = _LineParser(source).parse()

    variables = set()
    _collect_vars(statements, variables)

    codegen = _CodeGen(variables)
    return codegen.generate(statements)


# --------------------------- source lines ------------------------------
def _prepare_lines(source):
    lines = []
    for lineno, raw in enumerate(source.splitlines(), 1):
        line = _strip_comment(raw.lstrip("\ufeff")).expandtabs(4).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        lines.append((indent, line.strip(), lineno))
    return lines


def _strip_comment(line):
    # same idea as the assembler: # starts a comment, unless it's in a string
    quote = None
    escaped = False
    for i, char in enumerate(line):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "#":
            return line[:i]
    return line


def _split_args(text):
    # split print(a, b, c) without caring about commas inside brackets/strings
    parts = []
    start = 0
    depth = 0
    quote = None
    escaped = False

    for i, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1

    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


# ---------------------------- expressions ------------------------------
def _parse_expr(text, lineno):
    return _ExprParser(_tokenize(text, lineno), lineno).parse()


def _tokenize(text, lineno):
    tokens = []
    pos = 0
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if not match:
            if text[pos:].strip() == "":
                break
            raise CompileError(f"can't parse {text[pos:]!r} on line {lineno}")
        pos = match.end()
        kind = match.lastgroup
        tokens.append((kind, match.group(kind)))
    return tokens


class _ExprParser:
    def __init__(self, tokens, lineno):
        self.tokens = tokens
        self.i = 0
        self.lineno = lineno

    def _peek(self, offset=0):
        j = self.i + offset
        return self.tokens[j] if j < len(self.tokens) else None

    def _error(self, message):
        raise CompileError(f"{message} on line {self.lineno}")

    def _match_op(self, *ops):
        token = self._peek()
        if token and token[0] == "op" and token[1] in ops:
            self.i += 1
            return token[1]
        return None

    def _match_name(self, name):
        token = self._peek()
        if token and token[0] == "name" and token[1] == name:
            self.i += 1
            return True
        return False

    def _expect_op(self, op):
        if self._match_op(op) is None:
            self._error(f"expected '{op}'")

    def parse(self):
        node = self._parse_or()
        token = self._peek()
        if token:
            self._error(f"unexpected token '{token[1]}'")
        return node

    def _parse_or(self):
        node = self._parse_and()
        while self._match_name("or"):
            node = ("logical", "or", node, self._parse_and())
        return node

    def _parse_and(self):
        node = self._parse_not()
        while self._match_name("and"):
            node = ("logical", "and", node, self._parse_not())
        return node

    def _parse_not(self):
        if self._match_name("not"):
            return ("unary", "not", self._parse_not())
        return self._parse_comparison()

    def _parse_comparison(self):
        node = self._parse_add()
        token = self._peek()
        if token and token[0] == "op" and token[1] in ("==", "!=", "<", "<=", ">", ">="):
            op = token[1]
            self.i += 1
            right = self._parse_add()
            after = self._peek()
            if after and after[0] == "op" and after[1] in ("==", "!=", "<", "<=", ">", ">="):
                self._error("chained comparisons aren't supported")
            return ("cmp", op, node, right)
        return node

    def _parse_add(self):
        node = self._parse_mul()
        while True:
            op = self._match_op("+", "-")
            if not op:
                return node
            node = ("bin", op, node, self._parse_mul())

    def _parse_mul(self):
        node = self._parse_unary()
        while True:
            op = self._match_op("*", "/", "//", "%")
            if not op:
                return node
            node = ("bin", op, node, self._parse_unary())

    def _parse_unary(self):
        op = self._match_op("+", "-")
        if op:
            return ("unary", op, self._parse_unary())
        return self._parse_atom()

    def _parse_atom(self):
        token = self._peek()
        if token is None:
            self._error("unexpected end of expression")

        kind, value = token
        self.i += 1

        if kind == "number":
            if value.lower().startswith(("0x", "0b")):
                return ("num", int(value, 0))
            if "." in value:
                return ("num", float(value))
            return ("num", int(value))

        if kind == "string":
            return ("str", ast.literal_eval(value))

        if kind == "name":
            if value == "True":
                return ("num", 1)
            if value == "False":
                return ("num", 0)
            if value == "None":
                return ("num", 0)
            return ("var", value)

        if kind == "op" and value == "(":
            node = self._parse_or()
            self._expect_op(")")
            return node

        self._error(f"unexpected token '{value}'")


# ----------------------------- statements -------------------------------
class _LineParser:
    def __init__(self, source):
        self.lines = _prepare_lines(source)

    def parse(self):
        if not self.lines:
            return []
        if self.lines[0][0] != 0:
            raise CompileError(f"unexpected indent on line {self.lines[0][2]}")
        body, index = self._parse_block(0, 0)
        if index != len(self.lines):
            raise CompileError(f"unexpected indent on line {self.lines[index][2]}")
        return body

    def _parse_block(self, index, indent):
        body = []
        while index < len(self.lines):
            line_indent, content, lineno = self.lines[index]
            if line_indent < indent:
                break
            if line_indent > indent:
                raise CompileError(f"unexpected indent on line {lineno}")
            if content == "else:" or content.startswith("elif "):
                break
            statement, index = self._parse_statement(index, indent)
            body.append(statement)
        return body, index

    def _parse_suite(self, index, parent_indent):
        next_index = index + 1
        if next_index >= len(self.lines) or self.lines[next_index][0] <= parent_indent:
            raise CompileError(
                f"expected an indented block after line {self.lines[index][2]}"
            )
        return self._parse_block(next_index, self.lines[next_index][0])

    def _parse_statement(self, index, indent):
        _, content, lineno = self.lines[index]

        if content.startswith("if ") and content.endswith(":"):
            return self._parse_if(index, indent, content, lineno)

        if content.startswith("while ") and content.endswith(":"):
            condition = _parse_expr(content[6:-1], lineno)
            body, index = self._parse_suite(index, indent)
            return ("while", condition, body), index

        if content == "pass":
            return ("pass",), index + 1

        if content == "break":
            return ("break",), index + 1

        if content == "continue":
            return ("continue",), index + 1

        match = _ASSIGN_RE.match(content)
        if match:
            # assignment has to come before print, otherwise "print = 1" explodes
            name, op, value_text = match.group(1), match.group(2), match.group(3)
            return ("assign", name, op, _parse_expr(value_text, lineno)), index + 1

        if content == "print" or content.startswith("print"):
            rest = content[5:].strip()
            if rest.startswith("("):
                if not rest.endswith(")"):
                    raise CompileError(f"missing ')' in print on line {lineno}")
                inner = rest[1:-1]
                args = [_parse_expr(part, lineno) for part in _split_args(inner)]
                return ("print", args), index + 1
            if rest:
                return ("print", [_parse_expr(rest, lineno)]), index + 1
            return ("print", []), index + 1

        if content.startswith("elif") or content.startswith("else"):
            raise CompileError(f"unexpected '{content.split()[0]}' on line {lineno}")

        raise CompileError(f"don't understand this line: {content!r} (line {lineno})")

    def _parse_if(self, index, indent, content, lineno):
        condition = _parse_expr(content[3:-1], lineno)
        body, index = self._parse_suite(index, indent)
        branches = [(condition, body)]
        else_body = []

        while index < len(self.lines):
            line_indent, next_content, next_line = self.lines[index]
            if line_indent != indent:
                break

            if next_content.startswith("elif ") and next_content.endswith(":"):
                condition = _parse_expr(next_content[5:-1], next_line)
                body, index = self._parse_suite(index, indent)
                branches.append((condition, body))
                continue

            if next_content == "else:":
                else_body, index = self._parse_suite(index, indent)
                break

            break

        return ("if", branches, else_body), index


def _collect_vars(statements, variables):
    for statement in statements:
        kind = statement[0]
        if kind == "assign":
            variables.add(statement[1])
        elif kind == "if":
            for _, body in statement[1]:
                _collect_vars(body, variables)
            _collect_vars(statement[2], variables)
        elif kind == "while":
            _collect_vars(statement[2], variables)


# ------------------------------ codegen --------------------------------
class _CodeGen:
    def __init__(self, variables):
        # temps are scratch paper. use them and move on.
        self.variables = variables
        self.lines = []
        self.label_count = 0
        self.temp_count = 0
        self.loop_stack = []

    def generate(self, statements):
        self._gen_block(statements)
        self.emit("HLT")

        data = []
        for name in sorted(self.variables):
            data.append(f"{name}: .word 0")
        for i in range(self.temp_count):
            data.append(f"__t{i}: .word 0")

        out = [".DATA"]
        out.extend(data)
        out.append(".CODE")
        out.extend(self.lines)
        return "\n".join(out) + "\n"

    def emit(self, line):
        self.lines.append(line)

    def new_label(self, hint):
        self.label_count += 1
        return f".L{self.label_count}_{hint}"

    def temp(self, index):
        if index + 1 > self.temp_count:
            self.temp_count = index + 1
        return f"__t{index}"

    def _require_var(self, name):
        if name not in self.variables:
            raise CompileError(f"undefined variable '{name}'")

    def _gen_block(self, statements):
        for statement in statements:
            self._gen_statement(statement)

    def _gen_statement(self, statement):
        kind = statement[0]

        if kind == "assign":
            _, name, op, value = statement
            self._require_var(name)

            if op == "=":
                self._gen_expr(value)
            else:
                self._gen_expr(value)
                tmp = self.temp(0)
                self.emit(f"STA {tmp}")
                self.emit(f"LDM {name}")
                memop = {
                    "+=": "ADDM", "-=": "SUBM", "*=": "MULM",
                    "/=": "DIVM", "//=": "IDIVM", "%=": "MODM",
                }[op]
                self.emit(f"{memop} {tmp}")

            self.emit(f"STA {name}")

        elif kind == "print":
            args = statement[1]
            if not args:
                self.emit("OUTNL")
            else:
                for i, arg in enumerate(args):
                    if i:
                        self.emit('OUTSN " "')
                    if arg[0] == "str":
                        self.emit("OUTSN " + json.dumps(arg[1]))
                    else:
                        self._gen_expr(arg)
                        self.emit("OUTN")
                self.emit("OUTNL")

        elif kind == "if":
            self._gen_if(statement[1], statement[2])

        elif kind == "while":
            self._gen_while(statement[1], statement[2])

        elif kind == "pass":
            self.emit("NOP")

        elif kind == "break":
            if not self.loop_stack:
                raise CompileError("'break' outside a loop")
            self.emit(f"JMP {self.loop_stack[-1][1]}")

        elif kind == "continue":
            if not self.loop_stack:
                raise CompileError("'continue' outside a loop")
            self.emit(f"JMP {self.loop_stack[-1][0]}")

        else:
            raise CompileError(f"unknown statement '{kind}'")

    def _gen_if(self, branches, else_body):
        # chain the branches with labels, nothing fancy
        end = self.new_label("endif")

        for i, (condition, body) in enumerate(branches):
            last = i == len(branches) - 1
            false_label = end if last and not else_body else self.new_label("else")

            self._gen_false_jump(condition, false_label)
            self._gen_block(body)
            self.emit(f"JMP {end}")

            if false_label != end:
                self.emit(f"{false_label}:")

        if else_body:
            self._gen_block(else_body)

        self.emit(f"{end}:")

    def _gen_while(self, condition, body):
        # classic move: jump back until the condition says stop
        start = self.new_label("while")
        end = self.new_label("endwhile")

        self.emit(f"{start}:")
        self._gen_false_jump(condition, end)

        self.loop_stack.append((start, end))
        self._gen_block(body)
        self.loop_stack.pop()

        self.emit(f"JMP {start}")
        self.emit(f"{end}:")

    def _gen_false_jump(self, condition, label):
        self._gen_expr(condition)
        self.emit("CMP 0")
        self.emit(f"JZ {label}")

    def _gen_expr(self, node, depth=0):
        kind = node[0]

        if kind == "num":
            self.emit(f"LDA {node[1]}")
            return

        if kind == "str":
            raise CompileError("string literals only work inside print()")

        if kind == "var":
            self._require_var(node[1])
            self.emit(f"LDM {node[1]}")
            return

        if kind == "unary":
            op, value = node[1], node[2]
            if op == "+":
                self._gen_expr(value, depth)
            elif op == "-":
                self._gen_expr(value, depth)
                tmp = self.temp(depth)
                self.emit(f"STA {tmp}")
                self.emit("CLX")
                self.emit(f"SUBM {tmp}")
            else:  # not
                true_label = self.new_label("not_true")
                end = self.new_label("not_end")
                self._gen_expr(value, depth)
                self.emit("CMP 0")
                self.emit(f"JZ {true_label}")
                self.emit("LDA 0")
                self.emit(f"JMP {end}")
                self.emit(f"{true_label}:")
                self.emit("LDA 1")
                self.emit(f"{end}:")
            return

        if kind == "logical":
            self._gen_logical(node[1], node[2], node[3], depth)
            return

        if kind == "cmp":
            self._gen_cmp(node[1], node[2], node[3], depth)
            return

        if kind == "bin":
            op, left, right = node[1], node[2], node[3]

            # left side into a temp, right side into the next temp
            self._gen_expr(left, depth)
            left_tmp = self.temp(depth)
            self.emit(f"STA {left_tmp}")

            self._gen_expr(right, depth + 1)
            right_tmp = self.temp(depth + 1)
            self.emit(f"STA {right_tmp}")

            self.emit(f"LDM {left_tmp}")
            memop = {
                "+": "ADDM", "-": "SUBM", "*": "MULM",
                "/": "DIVM", "//": "IDIVM", "%": "MODM",
            }[op]
            self.emit(f"{memop} {right_tmp}")
            return

        raise CompileError(f"unknown expression '{kind}'")

    def _gen_logical(self, op, left, right, depth):
        if op == "and":
            false_label = self.new_label("and_false")
            end = self.new_label("and_end")
            self._gen_expr(left, depth)
            self.emit("CMP 0")
            self.emit(f"JZ {false_label}")
            self._gen_expr(right, depth)
            self.emit("CMP 0")
            self.emit(f"JZ {false_label}")
            self.emit("LDA 1")
            self.emit(f"JMP {end}")
            self.emit(f"{false_label}:")
            self.emit("LDA 0")
            self.emit(f"{end}:")
        else:
            true_label = self.new_label("or_true")
            end = self.new_label("or_end")
            self._gen_expr(left, depth)
            self.emit("CMP 0")
            self.emit(f"JNZ {true_label}")
            self._gen_expr(right, depth)
            self.emit("CMP 0")
            self.emit(f"JNZ {true_label}")
            self.emit("LDA 0")
            self.emit(f"JMP {end}")
            self.emit(f"{true_label}:")
            self.emit("LDA 1")
            self.emit(f"{end}:")

    def _gen_cmp(self, op, left, right, depth):
        # comparisons become 1 or 0, just like python
        self._gen_expr(left, depth)
        left_tmp = self.temp(depth)
        self.emit(f"STA {left_tmp}")

        self._gen_expr(right, depth + 1)
        right_tmp = self.temp(depth + 1)
        self.emit(f"STA {right_tmp}")

        self.emit(f"LDM {left_tmp}")
        self.emit(f"CMPM {right_tmp}")

        false_label = self.new_label("cmp_false")
        end = self.new_label("cmp_end")
        jump = {
            "==": "JNE", "!=": "JE",
            "<": "JGE", "<=": "JGT",
            ">": "JLE", ">=": "JLT",
        }[op]

        self.emit(f"{jump} {false_label}")
        self.emit("LDA 1")
        self.emit(f"JMP {end}")
        self.emit(f"{false_label}:")
        self.emit("LDA 0")
        self.emit(f"{end}:")
