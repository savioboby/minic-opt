from __future__ import annotations

from dataclasses import dataclass

from minic.checker import TypeChecker
from minic.ir import IRFunction, IRProgram, Instr, IRLowerer
from minic.lexer import Lexer
from minic.optimizer import Optimizer
from minic.parser import Parser


class VMError(Exception):
    pass


@dataclass
class VMResult:
    return_value: int | bool | None
    outputs: list[str]
    steps: int


class IRVirtualMachine:
    def __init__(self, program: IRProgram) -> None:
        self.functions: dict[str, IRFunction] = {fn.name: fn for fn in program.functions}
        self.outputs: list[str] = []
        self.steps: int = 0

    def run(self, entry: str = "main", args: list[int | bool] | None = None) -> VMResult:
        self.outputs = []
        self.steps = 0
        ret_val = self._call_function(entry, args or [])
        return VMResult(return_value=ret_val, outputs=list(self.outputs), steps=self.steps)

    def _resolve(self, operand: str | int | bool | None, env: dict[str, int | bool]) -> int | bool:
        if isinstance(operand, bool):
            return operand
        if isinstance(operand, int):
            return operand
        if isinstance(operand, str):
            if operand not in env:
                raise VMError(f"Undefined variable/temp {operand!r} at runtime")
            return env[operand]
        raise VMError(f"Invalid operand {operand!r}")

    def _eval_unary(self, op: str, val: int | bool) -> int | bool:
        if op == "-" and isinstance(val, int) and not isinstance(val, bool):
            return -val
        if op == "!" and isinstance(val, bool):
            return not val
        raise VMError(f"Invalid unary op {op!r} for value {val!r}")

    def _eval_binary(self, op: str, a: int | bool, b: int | bool) -> int | bool:
        if op == "+":
            return int(a) + int(b)
        if op == "-":
            return int(a) - int(b)
        if op == "*":
            return int(a) * int(b)
        if op == "/":
            if int(b) == 0:
                raise VMError("Division by zero")
            return int(int(a) / int(b))
        if op == "<":
            return int(a) < int(b)
        if op == "<=":
            return int(a) <= int(b)
        if op == ">":
            return int(a) > int(b)
        if op == ">=":
            return int(a) >= int(b)
        if op == "==":
            return a == b
        if op == "!=":
            return a != b
        if op == "&&":
            return bool(a) and bool(b)
        if op == "||":
            return bool(a) or bool(b)
        raise VMError(f"Unknown binary op {op!r}")

    def _call_function(self, name: str, arg_values: list[int | bool]) -> int | bool | None:
        if name not in self.functions:
            raise VMError(f"Unknown function {name!r}")
        fn = self.functions[name]
        if len(arg_values) != len(fn.params):
            raise VMError(f"Function {name!r} expected {len(fn.params)} args, got {len(arg_values)}")

        label_to_idx: dict[str, int] = {}
        for idx, ins in enumerate(fn.instructions):
            if ins.op == "label" and isinstance(ins.dst, str):
                label_to_idx[ins.dst] = idx

        env: dict[str, int | bool] = dict(zip(fn.params, arg_values))
        pc = 0

        while pc < len(fn.instructions):
            ins: Instr = fn.instructions[pc]
            self.steps += 1

            if ins.op == "label":
                pc += 1
                continue

            if ins.op == "jump":
                if not isinstance(ins.dst, str) or ins.dst not in label_to_idx:
                    raise VMError(f"Invalid jump target {ins.dst!r}")
                pc = label_to_idx[ins.dst]
                continue

            if ins.op == "jump_if_false":
                cond = bool(self._resolve(ins.arg1, env))
                if not cond:
                    if not isinstance(ins.dst, str) or ins.dst not in label_to_idx:
                        raise VMError(f"Invalid jump_if_false target {ins.dst!r}")
                    pc = label_to_idx[ins.dst]
                else:
                    pc += 1
                continue

            if ins.op == "const" and ins.dst is not None:
                if not isinstance(ins.arg1, (int, bool)):
                    raise VMError(f"Invalid const value {ins.arg1!r}")
                env[ins.dst] = ins.arg1
                pc += 1
                continue

            if ins.op == "copy" and ins.dst is not None:
                env[ins.dst] = self._resolve(ins.arg1, env)
                pc += 1
                continue

            if ins.op == "unary" and ins.dst is not None and isinstance(ins.arg1, str):
                val = self._resolve(ins.arg2, env)
                env[ins.dst] = self._eval_unary(ins.arg1, val)
                pc += 1
                continue

            if ins.op in ("+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||") and ins.dst is not None:
                left = self._resolve(ins.arg1, env)
                right = self._resolve(ins.arg2, env)
                env[ins.dst] = self._eval_binary(ins.op, left, right)
                pc += 1
                continue

            if ins.op == "call" and isinstance(ins.arg1, str):
                eval_args = [self._resolve(a, env) for a in (ins.args or [])]
                res = self._call_function(ins.arg1, eval_args)
                if ins.dst is not None:
                    if res is None:
                        raise VMError(f"Function {ins.arg1!r} returned void but assigned to {ins.dst!r}")
                    env[ins.dst] = res
                pc += 1
                continue

            if ins.op == "print":
                val = self._resolve(ins.arg1, env)
                self.outputs.append(str(val))
                pc += 1
                continue

            if ins.op == "ret":
                if ins.arg1 is not None:
                    return self._resolve(ins.arg1, env)
                return None

            raise VMError(f"Unhandled IR instruction {ins!r}")

        return None


def run_differential(source: str) -> tuple[VMResult, VMResult]:
    tokens = Lexer(source).tokenize()
    program = Parser(tokens).parse()
    TypeChecker().check(program)

    raw_ir = IRLowerer().lower(program)
    opt_ir, _ = Optimizer().optimize_program(raw_ir)

    raw_res = IRVirtualMachine(raw_ir).run("main")
    opt_res = IRVirtualMachine(opt_ir).run("main")

    assert raw_res.outputs == opt_res.outputs, (
        f"Output mismatch! unoptimized={raw_res.outputs}, optimized={opt_res.outputs}"
    )
    assert raw_res.return_value == opt_res.return_value, (
        f"Return mismatch! unoptimized={raw_res.return_value}, optimized={opt_res.return_value}"
    )
    return raw_res, opt_res


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        src = f.read()
    unopt, opt = run_differential(src)
    print(f"Unoptimized -> return={unopt.return_value}, outputs={unopt.outputs}, steps={unopt.steps}")
    print(f"Optimized   -> return={opt.return_value}, outputs={opt.outputs}, steps={opt.steps}")
    print("Differential check passed!")