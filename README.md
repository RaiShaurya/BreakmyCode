# BreakMyCode

**AI proposes tests. Real execution reveals disagreements.**

BreakMyCode is a local C++ differential-testing workbench that finds reproducible counterexamples by compiling and running a candidate solution and a trusted reference solution on identical inputs.

Built for **HackOdisha 6.0**.

## Features

| Feature | Built-in mode | Custom mode |
| --- | --- | --- |
| Real C++17 compilation and execution | Yes | Yes |
| Test generation | 1,600 seeded random tests | Gemini or manual JSON (up to 40 inputs) |
| Independent answer checker | Yes | No |
| Counterexample shrinking | Yes | No |
| Rule-based diagnostic hints | Yes | No |
| Downloadable failing input | Yes | Yes |

Both modes handle compilation errors, runtime failures and execution timeouts.

## Supported built-in problems

| Problem | Simplified failing array | Correct output | Buggy output |
| --- | --- | ---: | ---: |
| Maximum subarray sum | `[-1]` | -1 | 0 |
| Inversion count | `[0, 0]` | 0 | 1 |
| Longest increasing subsequence | `[0, 0]` | 1 | 2 |
| Distinct element count | `[0, 1, 0]` | 2 | 3 |

Built-in audits use 200 random arrays per length (1–8), integer values from -10 to 10, and seed 42 for reproducibility.

## Quick start

**Requirements:** Python 3.10+, Git and GCC with `g++` on PATH.

```powershell
git clone https://github.com/RaiShaurya/BreakmyCode.git
cd BreakmyCode
py -m pip install -r requirements.txt
py -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL printed by Streamlit. Select a built-in problem and click **Find Bug** to run its included demo.

## AI-assisted custom problem mode

1. Select **Custom problem (Gemini / manual)**.
2. Paste the complete problem statement, constraints and input/output format.
3. Enter your Gemini API key and an available model ID, then generate test inputs. Alternatively, enter a JSON array of complete stdin strings manually.
4. Review the generated inputs and paste two trusted, complete C++ programs with `main()`.
5. Confirm the review checkbox and click **Find Bug in custom problem**.

Get an API key from [Google AI Studio](https://aistudio.google.com/apikey). Never commit your key. You can also supply it through the `GEMINI_API_KEY` environment variable. The problem statement is sent to Gemini, not your C++ programs. Test execution and comparison happen locally.

### Example: maximum element

```text
3
-5 -2 -8
```

A correct reference returns `-2`, whereas a candidate that incorrectly initializes its maximum to zero returns `0`.

## Architecture

```mermaid
flowchart TD
    A[Streamlit interface] --> B[Offline generator or Gemini / manual inputs]
    B --> C[g++ compilation]
    C --> D[Local subprocess execution]
    D --> E[Compare outputs]
    E --> F[Counterexample or diagnostic result]
    F --> G[Built-in shrinking and explanation]
    F --> H[Download failing input]
```

**Tech stack:** Python, Streamlit, C++17, GCC and Gemini API (optional).

## Scope and limitations

- Run only trusted local code. There is no security sandbox; do not expose execution to untrusted users. The two-second execution timeout does not provide complete resource isolation. Windows crash dialogs can manifest as timeouts, and locked temporary files may remain.
- Custom mode requires valid stdin/stdout inputs, a correct reference solution and unique outputs comparable by whitespace-separated tokens. It does not automatically fetch problems from websites, support interactive tasks, floating-point tolerances or multiple valid outputs. Function-only submissions require a wrapper.
- Independent checking, greedy shrinking and rule-based explanations are supported in built-in modes only.
- Gemini proposes test inputs, not correctness verdicts. Review them before use. API access depends on model availability and quotas; offline/manual modes need no key.
- Finite testing is not proof of correctness. Shrinking is greedy, not guaranteed globally minimal. Source-level hints are hypotheses.

## Why BreakMyCode?

Differential testing is an established technique. BreakMyCode makes it accessible through a unified workflow combining reproducible execution, problem-aware test generation and actionable debugging evidence.

**Don't just find bugs. Prove them.**
