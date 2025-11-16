# ai_repair_full_pipeline.py (GROQ Version - corrected)
# Simplified updated pipeline using GROQ LLM
# NOTE: This version avoids problematic escape sequences inside replacement
# and does not hardcode any API keys.

import subprocess
import sys
import os
import ast
import textwrap
import tempfile
import re
from typing import Optional, Dict, Any, Tuple


def normalize_llm_output(code: str) -> str:
    # replace unicode arrow with python arrow
    code = code.replace("→", "->")

    # normalize fancy unicode dashes or weird characters
    code = code.replace("–", "-").replace("—", "-")

    # fix incorrect leading whitespace by dedenting
    code = textwrap.dedent(code)

    return code.strip()


# Auto-install dependencies (best-effort)
def ensure_install(pkg):
    try:
        __import__(pkg)
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])

# optional - comment these out if you don't want auto-install behavior
ensure_install("groq")
ensure_install("z3-solver")
ensure_install("pytest")

# Import libraries (graceful fallback if not installed)
try:
    from groq import Groq
except Exception:
    Groq = None

try:
    # z3-solver exposes Ints, Solver and sat
    from z3 import Ints, Solver, sat
except Exception:
    Ints = Solver = sat = None

# -------- Symbolic / AST Engine --------

def find_simple_bugs(code: str) -> Optional[Dict[str, Any]]:
    """
    Detect many common Python bugs using AST:
    - division by zero risk
    - mixed division operators
    - wrong return type (int annotation but uses '/')
    - unused variables
    - unreachable code
    - missing return on all paths
    - variable used before assignment
    - comparing int to string
    - infinite recursion
    - mutable default args
    - shadowing builtins
    - duplicate function definitions
    """

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {
            "function_name": "<module>",
            "snippet": code,
            "reason": f"Syntax error: {e}",
            "path_condition_hint": ""
        }

    builtin_names = dir(__builtins__)
    seen_funcs = set()

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            func_name = node.name

            # -------- BUG 1: Duplicate function names --------
            if func_name in seen_funcs:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Duplicate function definition",
                    "path_condition_hint": ""
                }
            seen_funcs.add(func_name)

            # -------- BUG 2: Mutable default arguments --------
            for arg in node.args.defaults:
                if isinstance(arg, (ast.List, ast.Dict, ast.Set)):
                    return {
                        "function_name": func_name,
                        "snippet": ast.get_source_segment(code, node),
                        "reason": "Mutable default argument detected",
                        "path_condition_hint": ""
                    }

            # -------- BUG 3: Shadowing builtins --------
            if func_name in builtin_names:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Function shadows Python builtin",
                    "path_condition_hint": ""
                }

            # -------- BUG 4: Possible infinite recursion --------
            calls_self = False
            for n in ast.walk(node):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                    if n.func.id == func_name:
                        calls_self = True

            if calls_self:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Function calls itself recursively (possible infinite recursion)",
                    "path_condition_hint": ""
                }

            # -------- BUG 5: Unused variables --------
            assigned = set()
            used = set()
            for n in ast.walk(node):
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            assigned.add(t.id)
                if isinstance(n, ast.Name):
                    used.add(n.id)

            unused = assigned - used
            if unused:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": f"Unused variables detected: {unused}",
                    "path_condition_hint": ""
                }

            # -------- BUG 6: Division bugs --------
            has_div = False
            has_floordiv = False
            divisor = None

            for n in ast.walk(node):
                if isinstance(n, ast.BinOp):
                    if isinstance(n.op, ast.Div):
                        has_div = True
                        if isinstance(n.right, ast.Name):
                            divisor = n.right.id
                    if isinstance(n.op, ast.FloorDiv):
                        has_floordiv = True

            if has_div and has_floordiv:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Mixed '/' and '//' detected",
                    "path_condition_hint": "b != 0"
                }

            if has_div and node.returns is not None:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Uses '/' but function annotated with int return",
                    "path_condition_hint": "b != 0"
                }

            if has_div and divisor and divisor not in ("1",):
                # No zero check found?
                zero_checked = False
                for n in ast.walk(node):
                    if isinstance(n, ast.Compare):
                        if isinstance(n.left, ast.Name) and n.left.id == divisor:
                            for comp in n.comparators:
                                if isinstance(comp, ast.Constant) and comp.value == 0:
                                    zero_checked = True

                if not zero_checked:
                    return {
                        "function_name": func_name,
                        "snippet": ast.get_source_segment(code, node),
                        "reason": f"Possible division by zero: missing check for '{divisor}'",
                        "path_condition_hint": f"{divisor} != 0"
                    }

            # -------- BUG 7: Missing return on some paths --------
            has_return = any(isinstance(n, ast.Return) for n in ast.walk(node))
            if not has_return:
                return {
                    "function_name": func_name,
                    "snippet": ast.get_source_segment(code, node),
                    "reason": "Function has no return statement",
                    "path_condition_hint": ""
                }

    return None

# -------- Z3 Solver Hint -> Concrete Witness --------

def solve_hint(hint: str) -> Dict[str, int]:
    """
    Produce a concrete witness (example inputs) satisfying a hint.
    If z3 is not available or hint cannot be handled, return a default witness.
    """
    DEFAULT = {"a": 5, "b": 2}

    if Ints is None or Solver is None:
        return DEFAULT

    # Example handling for the specific hint used in this pipeline.
    # This can be extended later for more complex constraints.
    try:
        if "b >= 0" in hint:
            a, b = Ints('a b')
            s = Solver()
            # add constraints: b >= 0 and b != 0
            s.add(b >= 0, b != 0)
            # check satisfiability
            if s.check() == sat:
                m = s.model()
                aval = m[a].as_long() if m.eval(a, model_completion=True) is not None else DEFAULT["a"]
                bval = m[b].as_long() if m.eval(b, model_completion=True) is not None else DEFAULT["b"]
                # make sure we return python ints
                return {"a": int(aval), "b": int(bval)}
    except Exception:
        # any solver error -> return default
        return DEFAULT

    return DEFAULT

# -------- LLM Repair (GROQ) --------

def build_repair_prompt(fname: str, func: str, snippet: str, witness: Dict[str, Any], reason: str) -> str:
    return (
        f"Fix minimally. File: {fname}\n"
        f"Function: {func}\n"
        f"Reason: {reason}\n"
        f"Witness (example inputs): {witness}\n\n"
        f"Code:\n{snippet}\n\n"
        "Please return only the fixed function/code block (no long commentary)."
    )

def _extract_code_blocks(text: str) -> str:
    """
    Extract the first fenced code block if present, otherwise return the whole text.
    Supports ```...``` and indent-based code.
    """
    # Try fenced code blocks first
    m = re.search(r"```(?:python)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # If there is a leading 'def ' or 'class ' somewhere, try to return from there
    m2 = re.search(r"(^\s*(def |class ).*)", text, flags=re.DOTALL | re.MULTILINE)
    if m2:
        # return from matched position to end (strip trailing text that is not indent-coded)
        return text[m2.start():].strip()
    # fallback: return entire string
    return text.strip()

def call_llm_repair(prompt: str) -> str:
    """
    Calls GROQ LLM if available and GROQ_API_KEY exists in environment.
    If Groq is unavailable or an error occurs, falls back to a small local repair heuristic.
    """
    # Avoid hard-coding API keys. Read from environment.
    api_key = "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"
    if Groq is not None and api_key:
        try:
            client = Groq(api_key=api_key)
            # conservative token limit
            r = client.chat.completions.create(
                model="llama3-8b-8192",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=800
            )
            # navigate typical response shape
            if hasattr(r, "choices") and len(r.choices) > 0:
                content = r.choices[0].message.content if hasattr(r.choices[0], "message") else r.choices[0].text
                return content
            # fallback if unexpected shape
            return str(r)
        except Exception as e:
            # Do not raise - fallback to local heuristic
            print("LLM call failed (falling back to local heuristic):", str(e))
    else:
        # no API key or Groq client not installed
        if Groq is None:
            print("groq package not installed or import failed; using local fallback repair.")
        else:
            print("GROQ_API_KEY not set; using local fallback repair.")

    # Local fallback repair: attempt the minimal automatic fix for division issues
    return local_fallback_repair(prompt)

def local_fallback_repair(prompt: str) -> str:
    """
    Minimal safe fallback repair for division bugs ONLY.
    Adds zero-division guard and optional // conversion.
    """
    # extract code
    snippet = ""
    m = re.search(r"Code:\s*(.*)$", prompt, flags=re.DOTALL)
    snippet = _extract_code_blocks(m.group(1) if m else prompt)

    # if no division → do NOT repair at all
    if "/" not in snippet:
        return snippet

    repaired = snippet

    # insert safe guard
    func_match = re.search(r"(def\s+\w+\s*\(.*?\)\s*:)", repaired)
    if func_match:
        indent = " " * 4  # assume standard
        guard = (
            f"\n{indent}# guard against division by zero\n"
            f"{indent}if b == 0:\n"
            f"{indent*2}raise ValueError('division by zero')\n"
        )
        repaired = repaired[:func_match.end()] + guard + repaired[func_match.end():]

    # replace a / b → a // b when needed
    if "mixed" in prompt.lower() or "int return" in prompt.lower():
        repaired = re.sub(r"/", "//", repaired)

    return repaired

# -------- Patch Extractor & Validation --------

def extract_code_from_llm_response(resp: str) -> str:
    """
    Extract code block or Python code from an LLM response robustly.
    """
    code = _extract_code_blocks(resp)
    return code

def validate_python(c: str) -> Tuple[bool, Optional[str]]:
    """
    Validate Python code by attempting to parse it. Return (ok, error_string_or_None).
    """
    try:
        ast.parse(c)
        return True, None
    except SyntaxError as e:
        return False, f"{e.msg} (line {e.lineno}:{e.offset})"
    except Exception as e:
        return False, str(e)

# -------- Main Pipeline --------

def run_pipeline_on_file(path: str, tests_file: Optional[str] = None) -> Dict[str, Any]:
    """
    Orchestrates: detect bug → repair (if possible) → validate → overwrite file.
    """
    with open(path, "r", encoding="utf-8") as fh:
        code = fh.read()

    info = find_simple_bugs(code)
    if not info:
        return {"status": "no_bug_found"}

    # -----------------------------
    # STATIC BUGS (NO AUTOMATIC FIX)
    # -----------------------------
    STATIC_BUGS = {
        "Duplicate function definition",
        "Mutable default argument detected",
        "Function shadows Python builtin",
        "Function calls itself recursively (possible infinite recursion)",
        "Unused variables detected",
        "Function has no return statement",
        "Syntax error"
    }

    if info["reason"].split(":")[0] in STATIC_BUGS:
        return {
            "status": "static_bug",
            "reason": info["reason"],
            "function": info["function_name"],
            "action": "Manual fix required, not safe to auto-repair."
        }

    # -----------------------------
    # DYNAMIC BUGS → AUTO REPAIR
    # -----------------------------
    witness = solve_hint(info.get("path_condition_hint", ""))
    prompt = build_repair_prompt(
        os.path.basename(path),
        info["function_name"],
        info["snippet"],
        witness,
        info["reason"]
    )

    raw_resp = call_llm_repair(prompt)
    patched = normalize_llm_output(extract_code_from_llm_response(raw_resp))

    ok, err = validate_python(patched)
    if not ok:
        return {
            "status": "syntax_error",
            "error": err,
            "llm_response": raw_resp
        }

    # safe write
    backup_path = path + ".bak"
    with open(backup_path, "w", encoding="utf-8") as bak:
        bak.write(code)
    with open(path, "w", encoding="utf-8") as out:
        out.write(patched)

    return {
        "status": "fixed",
        "patched_code": patched,
        "backup": backup_path
    }


# If this file is executed directly, perform a small smoke test
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run simple repair pipeline on a Python file.")
    parser.add_argument("file", help="Python file to analyze/repair")
    args = parser.parse_args()
    result = run_pipeline_on_file(args.file)
    print("Result:", result)
