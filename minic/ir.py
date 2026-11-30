from __future__ import annotations

from dataclasses import dataclass, field

from minic.ast import (
    AssignStmt,
    BinaryExpr,
    BlockStmt,
    BoolExpr,
    CallExpr,
    Expr,
    ExprStmt,
    FunctionDecl,
    IfStmt,
    NumberExpr,
    PrintStmt,
    Program,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from minic.checker import TypeChecker
from minic.lexer import Lexer
from minic.parser import Parser


@dataclass
class Instr:
    op: str
    dst: str | None = None
    arg1: str | int | bool | None = None
    arg2: str | int | bool | None = None
    args: list[str] | None = None

    def __str__(self) -> str:
        if self.op == "label":
            return f"{self.dst}:"
        if self.op == "jump":
            return f"  jump {self.dst}"
        if self.op == "jump_if_false":
            return f"  jump_if_false {self.arg1} -> {self.dst}"
        if self.op == "const":
            return f"  {self.dst} = {self.arg1!r}"
        if self.op == "copy":
            return f"  {self.dst} = {self.arg1}"
        if self.op == "unary":
            return f"  {self.dst} = {self.arg1} {self.arg2}"
        if self.op in ("+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||"):
            return f"  {self.dst} = {self.arg1} {self.op} {self.arg2}"
        if self.op == "call":
            arg_str = ", ".join(self.args or [])
            if self.dst is not None:
                return f"  {self.dst} = call {self.arg1}({arg_str})"
            return f"  call {self.arg1}({arg_str})"
        if self.op == "print":
            return f"  print {self.arg1}"
        if self.op == "ret":
            if self.arg1 is not None:
                return f"  ret {self.arg1}"
            return "  ret"
        return f"  {self.op} dst={self.dst} arg1={self.arg1} arg2={self.arg2}"


@dataclass
class IRFunction:
    name: str
    params: list[str]
    return_type: str
    instructions: list[Instr] = field(default_factory=list)

    def __str__(self) -> str:
        param_str = ", ".join(self.params)
        lines = [f"fn {self.name}({param_str}) -> {self.return_type}:"]
        for ins in self.instructions:
            lines.append(str(ins))
        return "\n".join(lines)


@dataclass
class IRProgram:
    functions: list[IRFunction]

    def __str__(self) -> str:
        return "\n\n".join(str(fn) for fn in self.functions)


class IRLowerer:
    def __init__(self) -> None:
        self.temp_counter = 0
        self.label_counter = 0
        self.instructions: list[Instr] = []

    def new_temp(self) -> str:
        name = f"t{self.temp_counter}"
        self.temp_counter += 1
        return name

    def new_label(self) -> str:
        name = f"L{self.label_counter}"
        self.label_counter += 1
        return name

    def emit(self, instr: Instr) -> None:
        self.instructions.append(instr)

    def lower(self, program: Program) -> IRProgram:
        ir_funcs: list[IRFunction] = []
        for fn in program.functions:
            ir_funcs.append(self._lower_function(fn))
        return IRProgram(functions=ir_funcs)

    def _lower_function(self, fn: FunctionDecl) -> IRFunction:
        self.temp_counter = 0
        self.label_counter = 0
        self.instructions = []

        for stmt in fn.body.statements:
            self._lower_stmt(stmt)

        return IRFunction(
            name=fn.name,
            params=[p.name for p in fn.params],
            return_type=fn.return_type.name,
            instructions=list(self.instructions),
        )

    def _lower_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, BlockStmt):
            for inner in stmt.statements:
                self._lower_stmt(inner)
            return

        if isinstance(stmt, VarDeclStmt):
            val_operand = self._lower_expr(stmt.init)
            self.emit(Instr(op="copy", dst=stmt.name, arg1=val_operand))
            return

        if isinstance(stmt, AssignStmt):
            val_operand = self._lower_expr(stmt.value)
            self.emit(Instr(op="copy", dst=stmt.name, arg1=val_operand))
            return

        if isinstance(stmt, ExprStmt):
            self._lower_expr(stmt.expr)
            return

        if isinstance(stmt, PrintStmt):
            val_operand = self._lower_expr(stmt.expr)
            self.emit(Instr(op="print", arg1=val_operand))
            return

        if isinstance(stmt, IfStmt):
            cond_operand = self._lower_expr(stmt.condition)
            else_label = self.new_label()
            end_label = self.new_label()

            self.emit(Instr(op="jump_if_false", dst=else_label, arg1=cond_operand))
            self._lower_stmt(stmt.then_branch)
            self.emit(Instr(op="jump", dst=end_label))
            self.emit(Instr(op="label", dst=else_label))
            if stmt.else_branch is not None:
                self._lower_stmt(stmt.else_branch)
            self.emit(Instr(op="label", dst=end_label))
            return

        if isinstance(stmt, WhileStmt):
            start_label = self.new_label()
            end_label = self.new_label()

            self.emit(Instr(op="label", dst=start_label))
            cond_operand = self._lower_expr(stmt.condition)
            self.emit(Instr(op="jump_if_false", dst=end_label, arg1=cond_operand))
            self._lower_stmt(stmt.body)
            self.emit(Instr(op="jump", dst=start_label))
            self.emit(Instr(op="label", dst=end_label))
            return

        if isinstance(stmt, ReturnStmt):
            if stmt.value is not None:
                ret_operand = self._lower_expr(stmt.value)
                self.emit(Instr(op="ret", arg1=ret_operand))
            else:
                self.emit(Instr(op="ret"))
            return

        raise ValueError(f"Unhandled statement in IR lowering: {type(stmt).__name__}")

    def _lower_expr(self, expr: Expr) -> str:
        if isinstance(expr, NumberExpr):
            dst = self.new_temp()
            self.emit(Instr(op="const", dst=dst, arg1=expr.value))
            return dst

        if isinstance(expr, BoolExpr):
            dst = self.new_temp()
            self.emit(Instr(op="const", dst=dst, arg1=expr.value))
            return dst

        if isinstance(expr, VarExpr):
            return expr.name

        if isinstance(expr, UnaryExpr):
            operand = self._lower_expr(expr.operand)
            dst = self.new_temp()
            self.emit(Instr(op="unary", dst=dst, arg1=expr.op, arg2=operand))
            return dst

        if isinstance(expr, BinaryExpr):
            left = self._lower_expr(expr.left)
            right = self._lower_expr(expr.right)
            dst = self.new_temp()
            self.emit(Instr(op=expr.op, dst=dst, arg1=left, arg2=right))
            return dst

        if isinstance(expr, CallExpr):
            arg_temps = [self._lower_expr(a) for a in expr.args]
            dst = self.new_temp()
            self.emit(Instr(op="call", dst=dst, arg1=expr.callee, args=arg_temps))
            return dst

        raise ValueError(f"Unhandled expression in IR lowering: {type(expr).__name__}")


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        tokens = Lexer(f.read()).tokenize()
    program = Parser(tokens).parse()
    TypeChecker().check(program)
    ir = IRLowerer().lower(program)
    print(ir)