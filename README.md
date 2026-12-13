# BreakMyCode

**AI proposes tests. Real execution reveals disagreements.**

BreakMyCode is a local C++ differential-testing workbench that discovers reproducible counterexamples by compiling and running a candidate and a trusted reference solution on identical inputs.

## Features

- Four offline problem modes: maximum subarray sum, inversion count, longest increasing subsequence and distinct element count.
- 1,600 reproducible random tests per built-in audit (200 for each array length 1–8, values −10 to 10, seed 42).
- Independent Python reference-answer checking in built-in modes, greedy counterexample shrinking and rule-based diagnostic hints.
- Custom problem mode: paste a complete problem statement and use Gemini to propose up to 40 input strings, or enter JSON inputs manually.
- Compile and execute both C++17 programs with GCC; handle compilation failures, runtime failures and two-second execution timeouts.
- Download a failing input for reproduction.

## Run locally on Windows

Requires Python 3.10+ and GCC (`g++` available on PATH).

```powershell
py -m pip install -r requirements.txt
py -m streamlit run app.py --server.address 127.0.0.1
```

Open the local address printed by Streamlit. Choose a built-in mode and click **Find Bug** to try the included demos.

### Custom mode

1. Select **Custom problem (Gemini / manual)**.
2. Paste the full problem statement, constraints and input/output format.
3. Optionally enter your own Gemini API key and an available model ID. Generate proposed inputs, or enter a JSON array of complete input strings manually.
4. Review every input for validity and paste two trusted, complete C++ programs with `main()`.
5. Confirm the review checkbox and click **Find Bug in custom problem**.

Do not commit API keys. The key can also be supplied through the `GEMINI_API_KEY` environment variable. Only the problem statement is sent to Gemini for test generation; the comparison runs locally.

## Example results

| Built-in mode | Simplified array | Correct output | Buggy output |
|---|---|---:|---:|
| Maximum subarray sum | [-1] | -1 | 0 |
| Inversion count | [0, 0] | 0 | 1 |
| Longest increasing subsequence | [0, 0] | 1 | 2 |
| Distinct element count | [0, 1, 0] | 2 | 3 |

Custom example: finding the maximum array element for input `3\n-5 -2 -8\n` produces reference output `-2` and buggy output `0` when the candidate incorrectly initializes its maximum to zero.

## Architecture

Streamlit UI → offline generator or Gemini/manual inputs → g++ compilation → local subprocess execution → output comparison → built-in shrinking and rule-based explanation → downloadable counterexample.

## Scope and limitations

- Run only trusted local code. There is no security sandbox; do not expose the app to untrusted users. Timeouts do not enforce complete resource isolation. Windows crash dialogs may appear as timeouts, and locked temporary files may remain.
- Custom mode requires valid stdin/stdout inputs, a correct reference, and unique outputs comparable by whitespace-separated tokens. It does not automatically fetch problems from websites, handle interactive problems, floating-point tolerances or multiple valid outputs. Function-only solutions need wrappers.
- Independent answer checking, shrinking and rule-based hints are currently built-in-mode features, not general custom-mode features.
- Gemini output is proposed test data, not a correctness verdict. Review generated inputs. API access depends on model availability and quotas; offline/manual modes do not require a key.
- Finite testing does not prove correctness. Greedy shrinking is not guaranteed globally minimal. Source-level hints are hypotheses.

Differential testing is an established technique; BreakMyCode integrates it into an accessible debugging workflow.
