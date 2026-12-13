"""BreakMyCode: local differential testing for maximum subarray sum."""
import os
import random
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

MAX_N = 8
TESTS_PER_N = 200
TOTAL_TESTS = MAX_N * TESTS_PER_N
RUN_TIMEOUT = 2
COMPILE_TIMEOUT = 30
SEED = 42  # A fixed seed makes the demonstration reproducible.
BASE_DIR = Path(__file__).resolve().parent


@dataclass
class Execution:
    status: str
    output: str = ""
    detail: str = ""
    value: int | None = None


@dataclass
class Result:
    status: str
    message: str
    checked: int = 0
    test_input: str = ""
    expected: str = ""
    actual: str = ""
    detail: str = ""
    original_input: str = ""
    original_expected: str = ""
    original_actual: str = ""
    shrink_attempts: int = 0


def compile_cpp(compiler, source, executable):
    """Compile a source file. Return an error instead of crashing the UI."""
    try:
        p = subprocess.run(
            [compiler, "-std=c++17", "-O2", str(source), "-o", str(executable)],
            cwd=source.parent,
            stdin=subprocess.DEVNULL,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=COMPILE_TIMEOUT, shell=False,
        )
    except subprocess.TimeoutExpired:
        return Execution("compile_timeout", detail="Compilation exceeded 30 seconds.")
    except OSError as e:
        return Execution("compile_error", detail=str(e))
    if p.returncode != 0:
        return Execution("compile_error", detail=p.stderr.strip() or p.stdout.strip()
                         or f"Compiler exit code: {p.returncode}")
    return Execution("ok")


def run_cpp(executable, test_input):
    """Run a trusted local program with one input and validate its output."""
    try:
        p = subprocess.run(
            [str(executable)], cwd=executable.parent, input=test_input,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=RUN_TIMEOUT, shell=False,
        )
    except subprocess.TimeoutExpired:
        return Execution("timeout", detail="Execution exceeded 2 seconds.")
    except OSError as e:
        return Execution("runtime_error", detail=str(e))
    if p.returncode != 0:
        detail = f"Exit code: {p.returncode}"
        if p.stderr.strip():
            detail += "\n" + p.stderr.strip()
        return Execution("runtime_error", p.stdout.strip(), detail)

    output = p.stdout.strip()
    # The problem requires exactly one integer. Ignore surrounding whitespace.
    if not re.fullmatch(r"[+-]?[0-9]+", output):
        return Execution("invalid_output", output,
                         "Expected exactly one integer on standard output.")
    try:
        value = int(output)
    except ValueError:
        return Execution("invalid_output", output, "Integer output is too large.")
    return Execution("ok", output, value=value)


def generate_tests():
    """200 random arrays per length, with values in [-10, 10]."""
    rng = random.Random(SEED)
    for n in range(1, MAX_N + 1):
        for _ in range(TESTS_PER_N):
            a = [rng.randint(-10, 10) for _ in range(n)]
            yield f"{n}\n{' '.join(map(str, a))}\n"


def format_input(values):
    return f"{len(values)}\n{' '.join(map(str, values))}\n"


def shrink_counterexample(brute_exe, buggy_exe, test_input, expected, actual):
    """Greedily delete elements and reduce magnitudes while preserving a mismatch.
    Both executables must return a valid integer on each accepted trial.
    """
    values = list(map(int, test_input.split()[1:]))
    attempts = 0
    def trial(candidate):
        nonlocal attempts
        attempts += 1
        inp = format_input(candidate)
        ref = run_cpp(brute_exe, inp)
        if ref.status != "ok":
            return None
        got = run_cpp(buggy_exe, inp)
        if got.status == "ok" and got.value != ref.value:
            return ref, got
        return None

    # Bound extra work. Every accepted step reduces length or absolute magnitude.
    while attempts < 100:
        changed = False
        if len(values) > 1:
            for i in range(len(values)):
                if attempts >= 100:
                    break
                candidate = values[:i] + values[i+1:]
                outcome = trial(candidate)
                if outcome:
                    values = candidate
                    expected, actual = outcome
                    changed = True
                    break
        if changed:
            continue
        for i, x in enumerate(values):
            # Try zero first, then progressively larger magnitudes below |x|.
            for magnitude in range(abs(x)):
                if attempts >= 100:
                    break
                candidate = values.copy()
                candidate[i] = magnitude if x >= 0 else -magnitude
                outcome = trial(candidate)
                if outcome:
                    values = candidate
                    expected, actual = outcome
                    changed = True
                    break
            if changed or attempts >= 100:
                break
        if not changed:
            break
    return format_input(values), expected, actual, attempts


def audit(buggy_code, brute_code, on_progress=None, shrink=True):
    """Compile both programs, then stop at the first mismatch or failure."""
    if not buggy_code.strip() or not brute_code.strip():
        return Result("setup_error", "Paste both C++ programs first.")
    compiler = shutil.which("g++")
    if not compiler:
        return Result("setup_error", "g++ was not found on PATH. Run g++ --version in your terminal.")

    try:
        with tempfile.TemporaryDirectory(prefix="breakmycode_", ignore_cleanup_errors=True) as folder:
            work = Path(folder)
            suffix = ".exe" if os.name == "nt" else ""
            brute_source = work / "brute.cpp"
            buggy_source = work / "buggy.cpp"
            brute_exe = work / ("brute" + suffix)
            buggy_exe = work / ("buggy" + suffix)
            brute_source.write_text(brute_code, encoding="utf-8")
            buggy_source.write_text(buggy_code, encoding="utf-8")

            # Check the reference first; its failure is not a candidate bug.
            if on_progress:
                on_progress(0, "Compiling reference solution...")
            compiled = compile_cpp(compiler, brute_source, brute_exe)
            if compiled.status != "ok":
                return Result("reference_error", "Brute-force compilation failed.", detail=compiled.detail)
            if on_progress:
                on_progress(0, "Compiling candidate solution...")
            compiled = compile_cpp(compiler, buggy_source, buggy_exe)
            if compiled.status != "ok":
                return Result(compiled.status, "Candidate compilation failed.", detail=compiled.detail)

            for i, test_input in enumerate(generate_tests(), start=1):
                expected = run_cpp(brute_exe, test_input)
                if expected.status != "ok":
                    return Result("reference_error", f"Brute-force solution failed: {expected.status.replace('_', ' ')}.",
                                  i, test_input, detail=expected.detail + ("\nOutput: " + expected.output if expected.output else ""))
                actual = run_cpp(buggy_exe, test_input)
                if actual.status != "ok":
                    return Result(actual.status, f"Candidate failed: {actual.status.replace('_', ' ')}.",
                                  i, test_input, expected.output, actual.output, actual.detail)
                if actual.value != expected.value:
                    original_input = test_input
                    original_expected, original_actual = expected.output, actual.output
                    attempts = 0
                    if shrink:
                        if on_progress:
                            on_progress(i, "Counterexample found. Simplifying input...")
                        test_input, expected, actual, attempts = shrink_counterexample(
                            brute_exe, buggy_exe, test_input, expected, actual)
                    return Result("mismatch", "Counterexample found! The outputs differ.",
                                  i, test_input, expected.output, actual.output,
                                  original_input=original_input, original_expected=original_expected,
                                  original_actual=original_actual, shrink_attempts=attempts)
                if on_progress and (i == 1 or i % 20 == 0 or i == TOTAL_TESTS):
                    on_progress(i, f"Tested {i}/{TOTAL_TESTS} inputs...")

            return Result("no_difference", "No difference found on the generated tests. This does not prove correctness.", TOTAL_TESTS)
    except OSError as e:
        return Result("setup_error", "Could not create, write, or clean up the temporary files.", detail=str(e))


def explain_mismatch(result, candidate_code):
    """Explain the observed failure using the problem definition, not an AI API."""
    if result.status != "mismatch":
        return None
    values = list(map(int, result.test_input.split()[1:]))
    # Independently enumerate every non-empty contiguous subarray.
    # Inputs have at most eight elements, so this is cheap and deterministic.
    best, left, right = values[0], 0, 0
    for l in range(len(values)):
        total = 0
        for r in range(l, len(values)):
            total += values[r]
            if total > best:
                best, left, right = total, l, r
    expected, actual = int(result.expected), int(result.actual)
    segment = values[left:right+1]
    if expected != best:
        return {
            "reference_wrong": True,
            "summary": f"Independent enumeration gives {best}, but the supplied reference gives {expected}. The reference disagrees with the problem definition on this input; do not treat its output as ground truth.",
            "cause": "Check the reference solution before blaming the candidate.",
            "fix": "Correct the reference and run the audit again.",
        }
    summary = (f"The maximum non-empty contiguous subarray is {segment} "
               f"(positions {left+1}–{right+1}, 1-based), with sum {best}. "
               f"The candidate returned {actual} instead.")
    # This is a heuristic, not a parser or proof of the source-level cause.
    match = re.search(r"\b(?:long\s+long|int|auto)\s+(best|maxSum|max_sum|ans|res)\s*=\s*0\s*;", candidate_code)
    if all(x < 0 for x in values) and actual == 0:
        cause = "All elements are negative. Zero is impossible for a non-empty subarray. The candidate may be allowing an empty subarray."
        fix = "For Kadane's algorithm, initialise the running and best sums to the first array element, then iterate from the second element. Re-test after editing."
        if match:
            line = candidate_code.count("\n", 0, match.start()) + 1
            cause += f" Possible cause at line {line}: `{match.group(0)}`. Initialising the best sum to zero can hide every negative answer."
        return {"reference_wrong": False, "summary": summary, "cause": cause, "fix": fix}
    return {
        "reference_wrong": False,
        "summary": summary,
        "cause": "The output mismatch is verified; the exact source-level cause is unknown. Check initialisation, loop bounds, and whether the algorithm enforces a non-empty contiguous subarray.",
        "fix": "Trace the candidate on this input, compare its intermediate sums with the correct subarray, and re-run the audit after editing.",
    }


def load_demo(filename):
    try:
        return (BASE_DIR / filename).read_text(encoding="utf-8")
    except OSError:
        return {'buggy.cpp': "#include <iostream>\n#include <vector>\n#include <algorithm>\n#include <climits>\nusing namespace std;\n\nint main() {\n    int n;\n    cin >> n;\n    vector<long long> a(n);\n    for (auto &x : a) cin >> x;\n\n    long long best = 0; // BUG: an empty subarray is not allowed.\n    long long current = 0;\n    for (long long x : a) {\n        current = max(x, current + x);\n        best = max(best, current);\n    }\n    cout << best << '\\n';\n    return 0;\n}\n", 'brute.cpp': "#include <iostream>\n#include <vector>\n#include <climits>\n#include <algorithm>\nusing namespace std;\n\nint main() {\n    int n;\n    cin >> n;\n    vector<long long> a(n);\n    for (auto &x : a) cin >> x;\n\n    long long best = LLONG_MIN;\n    for (int l = 0; l < n; ++l) {\n        long long sum = 0;\n        for (int r = l; r < n; ++r) {\n            sum += a[r];\n            best = max(best, sum);\n        }\n    }\n    cout << best << '\\n';\n    return 0;\n}\n"}.get(filename, "")


def main():
    # Import here so core logic can be tested without Streamlit installed.
    import streamlit as st

    st.set_page_config(page_title="BreakMyCode | C++ Debugging Lab", page_icon="🧪", layout="wide")
    st.markdown("""<style>
    .block-container {max-width: 1320px; padding-top: 2.5rem; padding-bottom: 3rem;}
    [data-testid="stAppViewContainer"] {background: radial-gradient(ellipse at 82% 0%, rgba(99,102,241,.12), transparent 42%), #0b1020;}
    [data-testid="stHeader"] {background: rgba(11,16,32,.88);}
    [data-testid="stSidebar"] {background: #10172a; border-right: 1px solid #25314a;}
    [data-testid="stTextArea"] textarea {font-family: Consolas, 'Courier New', monospace; font-size: 13px; line-height: 1.55; background: #10182a; color: #e8edf7; border-radius: 10px; caret-color: #a5b4fc;}
    [data-testid="stTextArea"] textarea:focus {box-shadow: inset 0 0 0 1px #818cf8;}
    [data-testid="stMetric"] {background: linear-gradient(145deg,#172239,#11192c); border: 1px solid #2a3956; border-radius: 14px; padding: 14px 16px; min-height: 104px;}
    [data-testid="stMetricValue"] {font-family: Consolas, monospace; color: #a5b4fc; font-size: 1.9rem;}
    [data-testid="stMetricLabel"] {color: #c3cfe2;}
    div[data-testid="stCodeBlock"] {border: 1px solid #2a3956; border-radius: 12px; overflow: hidden;}
    [data-testid="stAlert"] {border-radius: 12px;}
    [data-testid="stButton"] button[kind="primary"] {background: linear-gradient(100deg,#4f46e5,#7c3aed); color: white; border: 1px solid #818cf8; min-height: 48px; border-radius: 10px; font-weight: 700; box-shadow: 0 5px 20px rgba(79,70,229,.24);}
    [data-testid="stButton"] button[kind="primary"]:hover {border-color: #c7d2fe; color: white; background: linear-gradient(100deg,#4338ca,#6d28d9);}
    [data-testid="stDownloadButton"] button {border-radius: 10px; border-color: #53658b;}
    .bmc-hero {padding: 28px 30px; border-radius: 18px; border: 1px solid #344467; background: linear-gradient(115deg,#182440,#111a30 58%,#24204a); margin: 0 0 12px; color: #f1f5ff;}
    .bmc-kicker {color: #a5b4fc; font: 600 12px Consolas,monospace; letter-spacing: .13em;}
    .bmc-hero h1 {font-size: clamp(2.1rem,4vw,3.3rem); margin: 12px 0 4px; padding: 0; line-height: 1.1; color: #f1f5ff; letter-spacing: -.05em;}
    .bmc-hero p {color: #c8d3e8; max-width: 680px; font-size: 1rem; margin: 8px 0 0;}
    .bmc-tagline {color: #a5b4fc !important; font-weight: 700;}
    .bmc-editor {padding: 10px 12px; background: #18233a; border: 1px solid #30415f; border-radius: 10px; color: #e8edf7; font: 600 13px Consolas,monospace;}
    .bmc-dot {display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 9px;}
    .bmc-amber {background:#fbbf24;} .bmc-mint {background:#34d399;}
    @media (max-width: 640px) {.bmc-hero {padding: 20px;} .block-container {padding-top: 1.2rem;}}
    </style>""", unsafe_allow_html=True)
    with st.sidebar:
        st.title("BreakMyCode")
        st.caption("C++ debugging lab · Local edition")
        st.divider()
        st.subheader("How it works")
        st.markdown("1. Paste candidate and reference solutions.\n2. Compile and run identical random inputs.\n3. Compare outputs and simplify the first mismatch.\n4. Inspect the explanation and download the input.")
        st.subheader("Test configuration")
        st.markdown(f"- Array length: 1–{MAX_N}\n- Values: −10 to 10\n- Tests per length: {TESTS_PER_N}\n- Seed: {SEED}\n- Timeout: {RUN_TIMEOUT} seconds per run")
        if shutil.which("g++"):
            st.success("g++ compiler detected")
        else:
            st.error("g++ not found on PATH")
        st.divider()
        st.caption("Trusted local code only. No sandbox, AI API or correctness guarantee.")
    st.markdown("""<div class="bmc-hero">
      <div class="bmc-kicker">// DEVELOPER TOOLS &nbsp; / &nbsp; DIFFERENTIAL TESTING &nbsp; / &nbsp; LOCAL LAB</div>
      <h1>BreakMyCode</h1>
      <p class="bmc-tagline">Don't just find bugs. Prove them.</p>
      <p>Compile two C++ solutions, discover hidden failures and simplify them into reproducible counterexamples.</p>
    </div>""", unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Random test budget", f"{TOTAL_TESTS:,}")
    m2.metric("Array lengths", "1–8")
    m3.metric("Run timeout", "2 s")
    m4.metric("Language", "C++17")
    st.divider()
    st.subheader("01 · Problem and solutions")
    st.markdown("**Maximum subarray sum:** Find the largest sum of a non-empty contiguous subarray. Input: `n` followed by `n` integers. Output: one integer.")
    st.warning("Local use only. Run your own trusted C++ code. A timeout is not a security sandbox.")
    left, right = st.columns(2)
    with left:
        st.markdown('<div class="bmc-editor"><span class="bmc-dot bmc-amber"></span>candidate.cpp &nbsp; / &nbsp; Candidate solution</div>', unsafe_allow_html=True)
        st.caption("The optimised or potentially buggy program.")
        buggy = st.text_area("Candidate C++ code", value=load_demo("buggy.cpp"), height=340, label_visibility="collapsed")
    with right:
        st.markdown('<div class="bmc-editor"><span class="bmc-dot bmc-mint"></span>reference.cpp &nbsp; / &nbsp; Reference solution</div>', unsafe_allow_html=True)
        st.caption("The slow, trusted baseline program.")
        brute = st.text_area("Reference C++ code", value=load_demo("brute.cpp"), height=340, label_visibility="collapsed")
    shrink = st.checkbox("Simplify failing input (counterexample shrinking)", value=True)

    signature = (buggy, brute, shrink)
    if st.session_state.get("audit_signature") != signature:
        st.session_state.pop("audit_result", None)
    if st.button("Find Bug", type="primary", use_container_width=True):
        bar = st.progress(0.0)
        activity = st.empty()

        def progress(count, message):
            bar.progress(count / TOTAL_TESTS)
            activity.caption(message)

        result = audit(buggy, brute, progress, shrink=shrink)
        bar.empty()
        activity.empty()
        st.session_state["audit_signature"] = signature
        st.session_state["audit_result"] = result

    result = st.session_state.get("audit_result")
    if result is not None:
        st.divider()
        st.subheader("02 · Audit results")
        if result.status == "mismatch":
            st.error(result.message)
        elif result.status == "no_difference":
            st.success(result.message)
        else:
            st.error(result.message)

        if result.checked:
            r1, r2, r3 = st.columns(3)
            r1.metric("Tests attempted", f"{result.checked:,}")
            r2.metric("Result", {"mismatch": "Mismatch", "no_difference": "No difference", "timeout": "Timeout", "runtime_error": "Runtime error", "reference_error": "Reference error", "invalid_output": "Invalid output"}.get(result.status, result.status.replace("_", " ").title()))
            r3.metric("Shrink trials", result.shrink_attempts)
            st.caption(f"Test #{result.checked} of at most {TOTAL_TESTS:,} (including the final attempted test).")
        if result.status == "mismatch" and result.shrink_attempts:
            st.subheader("Counterexample shrinking")
            if result.original_input != result.test_input:
                before, after = st.columns(2)
                with before:
                    st.markdown("**Original failing input**")
                    st.code(result.original_input.rstrip(), language="text")
                    st.caption(f"Reference: {result.original_expected} | Candidate: {result.original_actual}")
                with after:
                    st.markdown("**Simplified failing input**")
                    st.code(result.test_input.rstrip(), language="text")
                    st.caption(f"Reference: {result.expected} | Candidate: {result.actual}")
                st.success("Smaller counterexample found; the outputs still differ.")
            else:
                st.info("No smaller failing input found by the shrinker.")
            st.caption(f"{result.shrink_attempts} additional trials. Greedy reduction, not guaranteed globally minimal.")
        if result.test_input:
            st.subheader("Input")
            st.code(result.test_input.rstrip(), language="text")
        if result.status == "mismatch" or (result.test_input and result.status != "reference_error"):
            expected_col, actual_col = st.columns(2)
            with expected_col:
                st.markdown("**Expected output (reference)**")
                st.code(result.expected or "(no output)", language="text")
            with actual_col:
                st.markdown("**Actual output (candidate)**")
                st.code(result.actual or "(no output)", language="text")
        if result.status == "mismatch":
            st.subheader("Automatic bug explanation")
            explanation = explain_mismatch(result, buggy)
            if explanation["reference_wrong"]:
                st.warning(explanation["summary"])
            else:
                st.info(explanation["summary"])
            st.markdown("**Possible cause**")
            st.markdown(explanation["cause"])
            st.markdown("**Suggested next step**")
            st.write(explanation["fix"])
            st.caption("Local rule-based explanation; source-level causes are hypotheses, not AI-generated diagnoses.")
            st.download_button("Download failing input", result.test_input, file_name="counterexample.txt", mime="text/plain")
        if result.detail:
            st.markdown("**Diagnostic details**")
            st.code(result.detail, language="text")

    st.divider()
    st.caption("The reference is assumed correct. Passing finite random tests is evidence, not a proof. Explanations are local and rule-based; no AI or external API is used.")


if __name__ == "__main__":
    main()
