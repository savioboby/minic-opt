from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Type:
    name: str  # "int" or "bool"


@dataclass
class Param:
    type: Type
    name: str


@dataclass
class Expr:
    pass


@dataclass
class NumberExpr(Expr):
    value: int


@dataclass
class BoolExpr(Expr):
    value: bool


@dataclass
class VarExpr(Expr):
    name: str


@dataclass
class UnaryExpr(Expr):
    op: str
    operand: Expr


@dataclass
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class CallExpr(Expr):
    callee: str
    args: list[Expr]


@dataclass
class Stmt:
    pass


@dataclass
class VarDeclStmt(Stmt):
    var_type: Type
    name: str
    init: Expr


@dataclass
class AssignStmt(Stmt):
    name: str
    value: Expr


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class PrintStmt(Stmt):
    expr: Expr


@dataclass
class ReturnStmt(Stmt):
    value: Expr | None


@dataclass
class BlockStmt(Stmt):
    statements: list[Stmt]


@dataclass
class IfStmt(Stmt):
    condition: Expr
    then_branch: Stmt
    else_branch: Stmt | None


@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: Stmt


@dataclass
class FunctionDecl:
    name: str
    params: list[Param]
    return_type: Type
    body: BlockStmt


@dataclass
class Program:
    functions: list[FunctionDecl]