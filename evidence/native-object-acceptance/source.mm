atom helper(x: i64) -> i64 requires: x > 0; ensures: result == x + 1; body: { x + 1 };
atom main() -> i64 requires: true; ensures: result == 6; body: { helper(5) };