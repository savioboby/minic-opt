# minic-opt

A multi-stage optimizing compiler and virtual machine for **MiniC** written in Python, built to explore static checking, Three-Address Code (TAC) IR lowering, fixed-point optimization passes, and differential testing.

## Pipeline Architecture

* **Lexer (`minic/lexer.py`)**: Tokenizes `MiniC` source code with maximal munch and comment handling.
* **AST & Parser (`minic/ast.py`, `minic/parser.py`)**: Builds abstract syntax tree nodes via recursive-descent parsing with operator precedence.
* **Semantic Analyzer (`minic/checker.py`)**: Enforces lexical block scoping and static type rules (`int`, `bool`, functions, conditionals, loops, and return types).
* **IR Lowerer (`minic/ir.py`)**: Lowers typed ASTs into flat Three-Address Code (`IRProgram` / `IRFunction` / `Instr`) with temporaries (`t0`, `t1`, ...) and labels (`L0`, `L1`, ...).
* **Optimizer (`minic/optimizer.py`)**: Runs iterative fixed-point passes (`Optimizer`) combining constant folding/propagation, algebraic identities (`+ 0`, `- 0`, `* 1`, `* 0`), and backward dead-code elimination.
* **Virtual Machine & Differential Runner (`minic/vm.py`)**: Executes unoptimized and optimized IR on `IRVirtualMachine`, asserting identical `print` outputs and return values while tracking execution steps.

## Running & Testing

From the repository root:

```powershell
python -m minic.ir
python -m minic.optimizer
python -m minic.vm
python -m unittest discover -s tests -v