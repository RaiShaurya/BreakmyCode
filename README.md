# BreakMyCode

Find reproducible counterexamples to buggy C++ solutions using differential testing.

## Features
- Compile a candidate and reference solution with GCC (C++17).
- Generate up to 1,600 reproducible random tests for maximum non-empty subarray sum (200 per length, n=1–8, values −10 to 10, seed 42).
- Stop at the first mismatch or execution failure; distinguish reference failures.
- Greedily shrink a failing input while preserving different valid outputs (up to 100 extra trials).
- Explain the failing input using independent subarray enumeration and local rule-based hints; download the counterexample.

## Run on Windows
Install Python 3.10+ and GCC with g++ on PATH. From the repository folder:

```powershell
py -m pip install -r requirements.txt
py -m streamlit run app.py --server.address 127.0.0.1
```

Open http://localhost:8501. The two demo C++ programs are embedded in app.py.

## Demo
Click Find Bug with the default solutions. Kadane's algorithm initializes `best = 0`, which fails for negative-only arrays. With seed 42 the original input is `1\n-7`; shrinking gives `1\n-1`, expected −1 and actual 0. Change `best = 0` to `best = LLONG_MIN` in the default candidate and rerun; the included `<climits>` header defines this constant.

## Architecture
Streamlit UI → temporary C++ source files → g++ compilation → subprocess execution with 2-second per-run timeout → output comparison → greedy shrinking → rule-based explanation.

## Limitations
- One problem, one language and a bounded input domain. Passing finite random tests is not a correctness proof.
- Reference solution is assumed correct; independent enumeration checks mismatches only. Greedy shrinking does not guarantee globally minimal counterexamples.
- No sandbox. Execute only trusted local code; do not expose the app publicly. A timeout is not a security boundary. Windows crash handling can cause a timeout rather than a runtime error; locked temporary files may remain.
- Explanations are rule-based, not AI-generated; source-level causes are hypotheses, not proofs.

Differential testing and shrinking are established techniques; this project combines them into an accessible debugging workflow.
