from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from minic.checker import TypeChecker
from minic.ir import IRFunction, IRLowerer, IRProgram, Instr
from minic.lexer import Lexer
from minic.parser import Parser


SIDE_EFFECT_OPS = {"label", "jump", "jump_if_false", "call", "print", "ret"}


@dataclass
class OptimizationReport:
    iterations: int
    before_instr_count: int
    after_instr_count: int


class Optimizer:
    def __init__(self, max_iters: int = 32) -> None:
        self.max_iters = max_iters

    def optimize_program(self, program: IRProgram) -> tuple[IRProgram, OptimizationReport]:
        optimized_funcs: list[IRFunction] = []
        total_iters = 0
        before_count = sum(len(fn.instructions) for fn in program.functions)

        for fn in program.functions:
            opt_fn, iters = self.optimize_function(fn)
            optimized_funcs.append(opt_fn)
            total_iters = max(total_iters, iters)

        after_count = sum(len(fn.instructions) for fn in optimized_funcs)
        return IRProgram(functions=optimized_funcs), OptimizationReport(
            iterations=total_iters,
            before_instr_count=before_count,
            after_instr_count=after_count,
        )

    def optimize_function(self, fn: IRFunction) -> tuple[IRFunction, int]:
        instrs = deepcopy(fn.instructions)
        iterations = 0

        for _ in range(self.max_iters):
            iterations += 1
            changed = False

            next_instrs, c1 = self._fold_and_algebraic_pass(instrs)
            instrs = next_instrs
            changed = changed or c1

            next_instrs, c2 = self._dead_code_pass(instrs, protected=set(fn.params))
            instrs = next_instrs
            changed = changed or c2

            if not changed:
                break

        return (
            IRFunction(
                name=fn.name,
                params=list(fn.params),
                return_type=fn.return_type,
                instructions=instrs,
            ),
            iterations,
        )

    def _eval_unary(self, op: str, val: int | bool) -> int | bool | None:
        if op == "-" and isinstance(val, int) and not isinstance(val, bool):
            return -val
        if op == "!" and isinstance(val, bool):
            return not val
        return None

    def _eval_binary(self, op: str, left: int | bool, right: int | bool) -> int | bool | None:
        if op == "+" and isinstance(left, int) and isinstance(right, int):
            return left + right
        if op == "-" and isinstance(left, int) and isinstance(right, int):
            return left - right
        if op == "*" and isinstance(left, int) and isinstance(right, int):
            return left * right
        if op == "/" and isinstance(left, int) and isinstance(right, int) and right != 0:
            return int(left / right)
        if op == "<" and isinstance(left, int) and isinstance(right, int):
            return left < right
        if op == "<=" and isinstance(left, int) and isinstance(right, int):
            return left <= right
        if op == ">" and isinstance(left, int) and isinstance(right, int):
            return left > right
        if op == ">=" and isinstance(left, int) and isinstance(right, int):
            return left >= right
        if op == "==" and type(left) is type(right):
            return left == right
        if op == "!=" and type(left) is type(right):
            return left != right
        if op == "&&" and isinstance(left, bool) and isinstance(right, bool):
            return left and right
        if op == "||" and isinstance(left, bool) and isinstance(right, bool):
            return left or right
        return None

    def _simplify_binary(self, op: str, a: str, b: str, consts: dict[str, int | bool]) -> Instr | None:
        val_a = consts.get(a)
        val_b = consts.get(b)

        if val_a is not None and val_b is not None:
            folded = self._eval_binary(op, val_a, val_b)
            if folded is not None:
                return Instr(op="const", dst="__PLACEHOLDER__", arg1=folded)

        if op == "+" and val_b == 0:
            return Instr(op="copy", dst="__PLACEHOLDER__", arg1=a)
        if op == "+" and val_a == 0:
            return Instr(op="copy", dst="__PLACEHOLDER__", arg1=b)
        if op == "-" and val_b == 0:
            return Instr(op="copy", dst="__PLACEHOLDER__", arg1=a)
        if op == "*" and val_b == 1:
            return Instr(op="copy", dst="__PLACEHOLDER__", arg1=a)
        if op == "*" and val_a == 1:
            return Instr(op="copy", dst="__PLACEHOLDER__", arg1=b)
        if op == "*" and (val_a == 0 or val_b == 0):
            return Instr(op="const", dst="__PLACEHOLDER__", arg1=0)

        return None

    def _fold_and_algebraic_pass(self, instrs: list[Instr]) -> tuple[list[Instr], bool]:
        consts: dict[str, int | bool] = {}
        out: list[Instr] = []
        changed = False

        for ins in instrs:
            if ins.op == "label":
                consts.clear()
                out.append(ins)
                continue

            if ins.op in ("jump", "jump_if_false", "call"):
                if ins.op == "call":
                    consts.clear()
                out.append(ins)
                continue

            if ins.op == "const" and ins.dst is not None:
                if isinstance(ins.arg1, (int, bool)):
                    consts[ins.dst] = ins.arg1
                out.append(ins)
                continue

            if ins.op == "copy" and ins.dst is not None and isinstance(ins.arg1, str):
                src = ins.arg1
                if src in consts:
                    val = consts[src]
                    consts[ins.dst] = val
                    new_ins = Instr(op="const", dst=ins.dst, arg1=val)
                    if new_ins != ins:
                        changed = True
                    out.append(new_ins)
                else:
                    consts.pop(ins.dst, None)
                    out.append(ins)
                continue

            if ins.op == "unary" and ins.dst is not None and isinstance(ins.arg1, str) and isinstance(ins.arg2, str):
                val = consts.get(ins.arg2)
                if val is not None:
                    folded = self._eval_unary(ins.arg1, val)
                    if folded is not None:
                        consts[ins.dst] = folded
                        out.append(Instr(op="const", dst=ins.dst, arg1=folded))
                        changed = True
                        continue
                consts.pop(ins.dst, None)
                out.append(ins)
                continue

            if ins.op in ("+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||"):
                if ins.dst is not None and isinstance(ins.arg1, str) and isinstance(ins.arg2, str):
                    simplified = self._simplify_binary(ins.op, ins.arg1, ins.arg2, consts)
                    if simplified is not None:
                        simplified.dst = ins.dst
                        if simplified.op == "const" and isinstance(simplified.arg1, (int, bool)):
                            consts[ins.dst] = simplified.arg1
                        else:
                            consts.pop(ins.dst, None)
                        out.append(simplified)
                        changed = True
                        continue
                    consts.pop(ins.dst, None)

            if ins.dst is not None:
                consts.pop(ins.dst, None)
            out.append(ins)

        return out, changed

    def _used_vars(self, ins: Instr) -> set[str]:
        used: set[str] = set()
        if isinstance(ins.arg1, str):
            used.add(ins.arg1)
        if isinstance(ins.arg2, str):
            used.add(ins.arg2)
        if ins.args:
            used.update(ins.args)
        return used

    def _dead_code_pass(self, instrs: list[Instr], protected: set[str]) -> tuple[list[Instr], bool]:
       
        named_vars = {
            name
            for ins in instrs
            for name in (
                [ins.dst]
                + ([ins.arg1] if isinstance(ins.arg1, str) else [])
                + ([ins.arg2] if isinstance(ins.arg2, str) else [])
                + list(ins.args or [])
            )
            if isinstance(name, str) and not name.startswith("t")
        }
        live: set[str] = set(protected) | named_vars
        kept_reversed: list[Instr] = []
        changed = False

        for ins in reversed(instrs):
            has_side_effect = ins.op in SIDE_EFFECT_OPS
            if has_side_effect or (ins.dst is not None and ins.dst in live):
                if ins.dst is not None and ins.dst not in live and ins.op not in SIDE_EFFECT_OPS:
                    live.discard(ins.dst)
                live |= self._used_vars(ins)
                kept_reversed.append(ins)
            else:
                changed = True

        kept_reversed.reverse()
        return kept_reversed, changed


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        tokens = Lexer(f.read()).tokenize()
    program = Parser(tokens).parse()
    TypeChecker().check(program)
    raw_ir = IRLowerer().lower(program)
    opt_ir, report = Optimizer().optimize_program(raw_ir)
    print("=== BEFORE ===")
    print(raw_ir)
    print("\n=== AFTER ===")
    print(opt_ir)
    print(f"\nIterations: {report.iterations}, Instructions: {report.before_instr_count} -> {report.after_instr_count}")