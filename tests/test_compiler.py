from __future__ import annotations

import unittest

from minic.checker import SemanticError, TypeChecker
from minic.ir import IRLowerer
from minic.lexer import Lexer
from minic.optimizer import Optimizer
from minic.parser import ParseError, Parser
from minic.vm import IRVirtualMachine, run_differential


def compile_and_optimize(source: str):
    tokens = Lexer(source).tokenize()
    program = Parser(tokens).parse()
    TypeChecker().check(program)
    raw_ir = IRLowerer().lower(program)
    opt_ir, report = Optimizer().optimize_program(raw_ir)
    return raw_ir, opt_ir, report


class CompilerTests(unittest.TestCase):
    def test_sample_program_differential_and_reduction(self) -> None:
        with open("sample.mc", encoding="utf-8") as f:
            src = f.read()

        raw_ir, opt_ir, report = compile_and_optimize(src)
        unopt, opt = run_differential(src)

        self.assertEqual(unopt.outputs, ["70"])
        self.assertEqual(opt.outputs, ["70"])
        self.assertEqual(unopt.return_value, 0)
        self.assertEqual(opt.return_value, 0)
        self.assertLess(report.after_instr_count, report.before_instr_count)
        self.assertGreaterEqual(report.iterations, 1)
        self.assertLess(opt.steps, unopt.steps)
        self.assertIn("base = 14", str(opt_ir))
        self.assertNotIn("t3 = t1 * t2", str(opt_ir))
        self.assertIn("fn compute(n) -> int:", str(raw_ir))

    def test_algebraic_and_constant_folding(self) -> None:
        src = """
fn main() -> int {
    int x = 10;
    int a = (2 + 3 * 4) * 1 + 0;
    int b = x * 1;
    int c = x * 0;
    print(a);
    print(b);
    print(c);
    return 0;
}
"""
        unopt, opt = run_differential(src)
        self.assertEqual(unopt.outputs, ["14", "10", "0"])
        self.assertEqual(opt.outputs, ["14", "10", "0"])
        self.assertEqual(unopt.return_value, opt.return_value)

    def test_conditionals_and_function_calls(self) -> None:
        src = """
fn max_val(int a, int b) -> int {
    if (a > b) {
        return a;
    } else {
        return b;
    }
}

fn main() -> int {
    int i = 0;
    int acc = 0;
    while (i < 4) {
        acc = acc + max_val(i, 2);
        i = i + 1;
    }
    print (acc);
    return acc;
}
"""
        unopt, opt = run_differential(src)
        self.assertEqual(unopt.outputs, ["9"])
        self.assertEqual(opt.outputs, ["9"])
        self.assertEqual(unopt.return_value, 9)
        self.assertEqual(opt.return_value, 9)

    def test_type_error_caught(self) -> None:
        bad_src = """
fn main() -> int {
    bool flag = 1 + 2;
    return 0;
}
"""
        tokens = Lexer(bad_src).tokenize()
        program = Parser(tokens).parse()
        with self.assertRaises(SemanticError):
            TypeChecker().check(program)

    def test_undeclared_variable_caught(self) -> None:
        bad_src = """
fn main() -> int {
    print(missing_var);
    return 0;
}
"""
        tokens = Lexer(bad_src).tokenize()
        program = Parser(tokens).parse()
        with self.assertRaises(SemanticError):
            TypeChecker().check(program)

    def test_syntax_error_caught(self) -> None:
        bad_src = """
fn main() -> int {
    int x = 5
    return x;
}
"""
        tokens = Lexer(bad_src).tokenize()
        with self.assertRaises(ParseError):
            Parser(tokens).parse()

    def test_vm_division_by_zero(self) -> None:
        ir_prog = IRLowerer().lower(
            Parser(
                Lexer(
                    """
fn main() -> int {
    int a = 10;
    int b = 0;
    int c = a / b;
    return c;
}
"""
                ).tokenize()
            ).parse()
        )
        with self.assertRaises(Exception):
            IRVirtualMachine(ir_prog).run("main")


if __name__ == "__main__":
    unittest.main()