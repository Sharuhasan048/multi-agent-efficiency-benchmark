# Task book

Implementation prompts expanded from the experimental scripts, followed by the scoring functions for audit. These excerpts depend on the original harness. Do not run model-generated code outside an isolated environment.

## T_PY_CORRECTION

```text
Do not run any tools. Fix the Python function below so it computes sum(v*w)/sum(weights) and raises ValueError if len(values)!=len(weights) or sum(weights)==0. Return ONLY JSON: {"code":"def weighted_mean(...): ..."}.

"""Bounded engineering correction fixture (intentional bug for benchmark Task T_PY_CORRECTION)."""


def weighted_mean(values: list[float], weights: list[float]) -> float:
    """Return weighted mean of values using weights."""
    total = sum(v * w for v, w in zip(values, weights))
    return total / len(values)

```

### Scoring

```python
def verify_py_correction(text: str) -> tuple[bool, str]:
    obj = extract_json(text)
    if not obj or not isinstance(obj.get("code"), str):
        return False, "missing code string"
    ns: dict[str, Any] = {}
    safe = {"sum": sum, "len": len, "zip": zip, "ValueError": ValueError, "float": float, "int": int, "list": list}
    try:
        exec(compile(obj["code"], "<cand>", "exec"), {"__builtins__": safe}, ns)
        fn = ns["weighted_mean"]
        if not math.isclose(float(fn([10, 20, 30], [1, 2, 1])), 20.0, rel_tol=1e-9):
            return False, "case1 wrong"
        if not math.isclose(float(fn([0, 100], [3, 1])), 25.0, rel_tol=1e-9):
            return False, "case2 wrong"
        for vals, wts in [([1, 2], [1]), ([5, 5], [0, 0])]:
            try:
                fn(vals, wts)
                return False, "expected ValueError"
            except ValueError:
                pass
        return True, "4/4 cases passed"
    except Exception as exc:
        return False, f"err:{type(exc).__name__}"
```

## T_MATLAB_RLC_ANALYSIS

```text
Do not run any tools. For an underdamped series RLC circuit with R=10 ohm, L=0.05 H, C=100e-6 F, compute wn=1/sqrt(L*C), zeta=(R/2)*sqrt(C/L), wd=wn*sqrt(1-zeta^2), os_pct=100*exp(-pi*zeta/sqrt(1-zeta^2)), tp_s=pi/wd, ts_2pct_s=4/(zeta*wn). Return ONLY JSON with numeric keys: wn, zeta, wd, os_pct, tp_s, ts_2pct_s.
```

### Scoring

```python
def verify_matlab_rlc(text: str) -> tuple[bool, str]:
    obj = extract_json(text)
    if not obj:
        return False, "invalid json"
    # Ground truth from MATLAB R2025b -batch (rlc_step_verify.m):
    gt = {
        "wn": 447.2135955000,
        "zeta": 0.2236067977,
        "wd": 435.8898943541,
        "os_pct": 48.639668,
        "tp_s": 0.00720731,
        "ts_2pct_s": 0.04000000,
    }
    try:
        for k, exp in gt.items():
            got = float(obj[k])
            if abs(got - exp) / exp > 0.005:
                return False, f"{k}={got} vs {exp}"
        return True, "all 6 RLC metrics within 0.5%"
    except Exception as exc:
        return False, f"err:{exc}"
```

## T_KICAD_ERC_VALIDATE

```text
Do not run any tools. Inspect this KiCad 10 schematic S-expression and identify its expected ERC violations and text parameters. Note global labels with no wire/pin attached produce ERC error type 'label_dangling'. Return ONLY JSON: {"violation_count":int,"violation_type":str,"dangling_labels":[str],"r1_ohm":num,"c1_farad":num}.

(kicad_sch
  (version 20250114)
  (generator "multi-agent-benchmark-bench")
  (generator_version "1.0")
  (uuid "22222222-2222-4222-8222-222222222222")
  (paper "A4")
  (title_block
    (title "Benchmark RC Low-Pass Schematic")
    (rev "1.0")
    (comment 1 "R1=10k ohm, C1=100nF, fc=159.15Hz")
  )
  (lib_symbols)
  (text "BENCH_PARAM: R1=10000_OHM C1=100e-9_F VIN=3.3_V"
    (at 50 50 0)
    (effects (font (size 1.27 1.27)))
    (uuid "33333333-3333-4333-8333-333333333333")
  )
  (global_label "SIG_IN" (shape input) (at 60 70 0)
    (effects (font (size 1.27 1.27)) (justify left))
    (uuid "44444444-4444-4444-8444-444444444444")
  )
  (global_label "SIG_OUT" (shape output) (at 90 70 0)
    (effects (font (size 1.27 1.27)) (justify left))
    (uuid "55555555-5555-4555-8555-555555555555")
  )
  (sheet_instances
    (path "/" (page "1"))
  )
)

```

### Scoring

```python
def verify_kicad_erc(text: str) -> tuple[bool, str]:
    obj = extract_json(text)
    if not obj:
        return False, "invalid json"
    try:
        vc = int(obj["violation_count"])
        vt = str(obj["violation_type"])
        labels = sorted(str(x) for x in obj["dangling_labels"])
        r1 = float(obj["r1_ohm"])
        c1 = float(obj["c1_farad"])
        ok = (
            vc == 2
            and vt == "label_dangling"
            and labels == ["SIG_IN", "SIG_OUT"]
            and math.isclose(r1, 10000.0, rel_tol=1e-6)
            and math.isclose(c1, 100e-9, rel_tol=1e-6)
        )
        return ok, f"vc={vc} vt={vt} labels={labels}"
    except Exception as exc:
        return False, f"err:{exc}"
```

## T_ENGINEERING_SPEC

```text
Do not run any tools. Emit a compact engineering verification JSON for a first-order RC low-pass filter (R=1000 ohm, C=1e-6 F, 2 components). Return ONLY JSON: {"topology":"rc_lowpass","component_count":2,"fc_hz":num,"tau_s":num}.
```

### Scoring

```python
def verify_eng_spec(text: str) -> tuple[bool, str]:
    obj = extract_json(text)
    if not obj:
        return False, "invalid json"
    try:
        fc = float(obj["fc_hz"])
        tau = float(obj["tau_s"])
        ok = (
            abs(fc - 159.15494309189535) / 159.15494309189535 <= 0.005
            and abs(tau - 0.001) / 0.001 <= 0.005
            and str(obj["topology"]).lower() in ("rc_lowpass", "rc-lowpass", "first_order_rc_lowpass", "rc low-pass", "rc lowpass")
            and int(obj["component_count"]) == 2
        )
        return ok, f"fc={fc} tau={tau} topo={obj.get('topology')}"
    except Exception as exc:
        return False, f"err:{exc}"
```

## H_MATLAB_MODEL_DEBUG

```text
Do not run any tools. Fix all 4 documented bugs across these two MATLAB files. Return ONLY valid JSON: {"files":{"pid_plant_sim.m":"...","compute_metrics.m":"..."}}.

--- pid_plant_sim.m ---
function [t, y, u] = pid_plant_sim(Kp, Ki, Kd, ref, T_end, dt)
% Discrete PID simulation of first-order plant: tau * dy/dt + y = K * u
% Plant parameters: K = 2.0, tau = 0.5 s
K = 2.0;
tau = 0.5;
N = floor(T_end / dt) + 1;
t = (0:N-1)' * dt;
y = zeros(N, 1);
u = zeros(N, 1);
integral_err = 0;
prev_err = 0;
for k = 2:N
    err = ref - y(k-1);
    % BUG 1: missing * dt on integral accumulation
    integral_err = integral_err + err;
    % BUG 2: derivative term uses err instead of (err - prev_err) / dt
    deriv_err = err;
    u(k) = Kp * err + Ki * integral_err + Kd * deriv_err;
    dy = (-y(k-1) + K * u(k)) / tau;
    y(k) = y(k-1) + dy * dt;
    prev_err = err;
end
end

--- compute_metrics.m ---
function m = compute_metrics(t, y, ref)
% Compute step-response metrics for reference step 'ref' (> 0).
% Expected fields: final_val, ss_error, overshoot_pct, rise_time_s (10% to 90% of ref).
m.final_val = y(end);
% BUG 3: ss_error should be ref - y(end), not y(end)
m.ss_error = y(end);
% BUG 4: overshoot_pct should be max(0, (max(y) - ref) / ref * 100)
m.overshoot_pct = max(y);
idx10 = find(y >= 0.1 * ref, 1, 'first');
idx90 = find(y >= 0.9 * ref, 1, 'first');
if isempty(idx10) || isempty(idx90)
    m.rise_time_s = NaN;
else
    m.rise_time_s = t(idx90) - t(idx10);
end
end

```

### Scoring

```python
def verify_matlab_pid(text: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="hv_mat_") as td:
        d = Path(td)
        shutil.copy2(FIX_ROOT / "matlab_pid" / "run_checks.m", d / "run_checks.m")
        ok_apply, _, msg = apply_files(text, d, {"pid_plant_sim.m", "compute_metrics.m"})
        if not ok_apply:
            return False, f"apply:{msg}"
        cmd = f"addpath('{d.as_posix()}'); run_checks; pause(0.5);"
        proc = subprocess.run([str(MATLAB_EXE), "-batch", cmd], capture_output=True, text=True, shell=False, timeout=90)
        m = re.search(
            r"FINAL=([-\d.eE+]+)\s+SS_ERR=([-\d.eE+]+)\s+OS_PCT=([-\d.eE+]+)\s+RISE_S=([-\d.eE+]+)",
            proc.stdout or "",
        )
        if not m:
            return False, f"no metrics output (rc={proc.returncode})"
        fv, se, os_p, rt = map(float, m.groups())
        ok = (
            abs(fv - 0.99972985) <= 0.005
            and abs(se - 0.00027015) <= 0.005
            and abs(os_p - 0.0) <= 0.01
            and abs(rt - 0.64) <= 0.02
        )
        return ok, f"FINAL={fv:.6f} SS_ERR={se:.6f} OS_PCT={os_p:.4f} RISE_S={rt:.4f} rc={proc.returncode}"
```

## H_KICAD_SCH_FIX

```text
Do not run any tools. This KiCad 10 schematic has 2 ERC 'label_dangling' errors on global labels 'V_IN' and 'V_OUT'. Fix the schematic so `kicad-cli sch erc` reports 0 violations while preserving both labels ('V_IN', 'V_OUT') and the text 'SPEC: R1=4700_OHM C1=47e-9_F FC_HZ=720.5'. Hint: in KiCad schematic S-expressions, placing a `(no_connect (at X Y) (uuid "..."))` at each unconnected global label origin or wiring both labels with `(wire (pts (xy ...) (xy ...)))` clears label_dangling (do not remove the global labels). Return ONLY valid JSON: {"files":{"filter_stage.kicad_sch":"..."}}.

--- filter_stage.kicad_sch ---
(kicad_sch
  (version 20250114)
  (generator "multi-agent-benchmark-heavy")
  (generator_version "1.0")
  (uuid "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
  (paper "A4")
  (title_block
    (title "Heavy Benchmark Filter Stage")
    (rev "1.0")
    (comment 1 "R1=4700_OHM C1=47e-9_F")
  )
  (lib_symbols)
  (text "SPEC: R1=4700_OHM C1=47e-9_F FC_HZ=720.5"
    (at 40 40 0)
    (effects (font (size 1.27 1.27)))
    (uuid "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
  )
  (global_label "V_IN" (shape input) (at 60 70 0)
    (effects (font (size 1.27 1.27)) (justify left))
    (uuid "cccccccc-cccc-4ccc-8ccc-cccccccccccc")
  )
  (global_label "V_OUT" (shape output) (at 100 70 0)
    (effects (font (size 1.27 1.27)) (justify left))
    (uuid "dddddddd-dddd-4ddd-8ddd-dddddddddddd")
  )
  (sheet_instances
    (path "/" (page "1"))
  )
)

```

### Scoring

```python
def verify_kicad_fix(text: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="hv_kicad_") as td:
        d = Path(td)
        ok_apply, _, msg = apply_files(text, d, {"filter_stage.kicad_sch"})
        if not ok_apply:
            return False, f"apply:{msg}"
        sch = d / "filter_stage.kicad_sch"
        content = sch.read_text(encoding="utf-8")
        if "V_IN" not in content or "V_OUT" not in content or "R1=4700_OHM" not in content or "C1=47e-9_F" not in content:
            return False, "required labels/parameters missing"
        erc_out = d / "erc.json"
        proc = subprocess.run(
            [str(KICAD_CLI), "sch", "erc", "--format", "json", "--output", str(erc_out), str(sch)],
            capture_output=True,
            text=True,
            shell=False,
            timeout=60,
        )
        if proc.returncode != 0 or not erc_out.exists():
            return False, f"kicad-cli failed rc={proc.returncode}"
        report = json.loads(erc_out.read_text(encoding="utf-8"))
        violations = [v for s in report.get("sheets", []) for v in s.get("violations", [])]
        return len(violations) == 0, f"erc_violations={len(violations)}"
```

## H_MULTIFILE_SOFTWARE

```text
Do not run any tools. Fix all 4 documented bugs across these 3 Python files: (1) models.py: refund must return +amount; (2) validators.py: reject bool, non-numeric, NaN, Inf, and <=0 with ValueError; (3) ledger.py: transfer() must validate both accounts exist and src!=dst before mutating; (4) ledger.py: summary_by_category() must normalize keys with strip().lower(). Return ONLY valid JSON: {"files":{"models.py":"...","validators.py":"...","ledger.py":"..."}}.

--- models.py ---
"""Models for multi-file software benchmark."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Transaction:
    tx_id: str
    account: str
    tx_type: str  # "credit", "debit", "refund"
    amount: float
    category: str

    def signed_delta(self) -> float:
        t = self.tx_type.lower()
        if t == "credit":
            return self.amount
        # BUG: "refund" must also return +self.amount (credit), not -self.amount
        return -self.amount

--- validators.py ---
"""Validators for multi-file software benchmark."""

from __future__ import annotations

ALLOWED_TYPES = frozenset({"credit", "debit", "refund"})


def validate_amount(amount: float) -> float:
    # BUG: must reject bool, non-numeric, NaN, Inf, and <= 0 amounts with ValueError
    return float(amount)


def validate_tx_type(tx_type: str) -> str:
    norm = str(tx_type).strip().lower()
    if norm not in ALLOWED_TYPES:
        raise ValueError(f"Unsupported tx_type: {tx_type!r}")
    return norm

--- ledger.py ---
"""Ledger engine for multi-file software benchmark."""

from __future__ import annotations

from models import Transaction
from validators import validate_amount, validate_tx_type


class Ledger:
    def __init__(self) -> None:
        self._accounts: set[str] = set()
        self._txs: list[Transaction] = []

    def add_account(self, name: str) -> None:
        clean = name.strip()
        if not clean:
            raise ValueError("Account name cannot be empty")
        self._accounts.add(clean)

    def record(self, tx_id: str, account: str, tx_type: str, amount: float, category: str) -> Transaction:
        if account not in self._accounts:
            raise KeyError(f"Unknown account: {account}")
        amt = validate_amount(amount)
        tt = validate_tx_type(tx_type)
        tx = Transaction(tx_id=tx_id, account=account, tx_type=tt, amount=amt, category=category)
        self._txs.append(tx)
        return tx

    def balance(self, account: str) -> float:
        if account not in self._accounts:
            raise KeyError(f"Unknown account: {account}")
        return round(sum(tx.signed_delta() for tx in self._txs if tx.account == account), 6)

    def transfer(self, tx_prefix: str, src: str, dst: str, amount: float, category: str = "transfer") -> None:
        # BUG: debits src before verifying dst exists (partial mutation!) and doesn't reject src == dst
        self.record(f"{tx_prefix}-out", src, "debit", amount, category)
        self.record(f"{tx_prefix}-in", dst, "credit", amount, category)

    def summary_by_category(self) -> dict[str, float]:
        # BUG: must normalize category keys with strip().lower() so "Food" and " food " merge cleanly
        out: dict[str, float] = {}
        for tx in self._txs:
            out[tx.category] = round(out.get(tx.category, 0.0) + tx.signed_delta(), 6)
        return out

```

### Scoring

```python
def verify_software_ledger(text: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="hv_sw_") as td:
        d = Path(td)
        ok_apply, _, msg = apply_files(text, d, {"models.py", "validators.py", "ledger.py"})
        if not ok_apply:
            return False, f"apply:{msg}"
        proc = subprocess.run(
            [sys.executable, str(FROZEN_LEDGER_TEST), str(d)],
            capture_output=True,
            text=True,
            shell=False,
            timeout=30,
        )
        return proc.returncode == 0, f"unittest_rc={proc.returncode}"
```
## MATLAB driver and Python regression suite
```
% Driver for independent MATLAB R2025b verification
[t, y, u] = pid_plant_sim(1.5, 2.0, 0.1, 1.0, 5.0, 0.01);
m = compute_metrics(t, y, 1.0);
fprintf('FINAL=%.8f SS_ERR=%.8f OS_PCT=%.6f RISE_S=%.6f\n', m.final_val, m.ss_error, m.overshoot_pct, m.rise_time_s);
```
```
"""Frozen external regression tests for H_MULTIFILE_SOFTWARE."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

WORK_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
sys.path.insert(0, str(WORK_DIR))

from ledger import Ledger  # noqa: E402
from validators import validate_amount  # noqa: E402


class FrozenLedgerTests(unittest.TestCase):
    def test_refund_is_credit(self) -> None:
        lg = Ledger()
        lg.add_account("checking")
        lg.record("t1", "checking", "credit", 100.0, "Income")
        lg.record("t2", "checking", "debit", 40.0, "Food")
        lg.record("t3", "checking", "refund", 15.0, " food ")
        self.assertAlmostEqual(lg.balance("checking"), 75.0, places=5)
        summary = lg.summary_by_category()
        self.assertIn("food", summary)
        self.assertNotIn("Food", summary)
        self.assertAlmostEqual(summary["food"], -25.0, places=5)

    def test_amount_validation(self) -> None:
        for bad in (0, -5, float("nan"), float("inf"), float("-inf"), True, False, "abc"):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                validate_amount(bad)  # type: ignore[arg-type]
        self.assertAlmostEqual(validate_amount(12.5), 12.5, places=6)

    def test_atomic_transfer_no_partial_mutation(self) -> None:
        lg = Ledger()
        lg.add_account("src")
        lg.record("t1", "src", "credit", 50.0, "seed")
        with self.assertRaises((KeyError, ValueError)):
            lg.transfer("x1", "src", "missing_dst", 20.0)
        self.assertAlmostEqual(lg.balance("src"), 50.0, places=5)
        with self.assertRaises(ValueError):
            lg.transfer("x2", "src", "src", 10.0)
        self.assertAlmostEqual(lg.balance("src"), 50.0, places=5)
        lg.add_account("dst")
        lg.transfer("x3", "src", "dst", 20.0)
        self.assertAlmostEqual(lg.balance("src"), 30.0, places=5)
        self.assertAlmostEqual(lg.balance("dst"), 20.0, places=5)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FrozenLedgerTests)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if res.wasSuccessful() else 1)
```
