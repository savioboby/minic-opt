// Sample MiniC program with obvious optimization opportunities
fn compute(int n) -> int {
    int base = 2 + 3 * 4;     // constant folding -> 14
    int unused = base * 99;   // dead code -> eliminated
    int total = 0;
    int i = 0;
    while (i < n) {
        total = total + (base * 1); // algebraic simplification -> total + 14
        i = i + 1;
    }
    return total;
}

fn main() -> int {
    print(compute(5));
    return 0;
}