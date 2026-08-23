# P7 Counterfactual Coverage

**Status:** READ-ONLY, 24 states, 48 runs, no V

## Protocol

- State selection: stratified, not outcome-based, 24 states
- Candidates: legal per state, discovered
- Forcing: fork identical hash, same seed
- Horizon: PLANT terminal, SELL EOD+terminal
- Preference: raw Δ, no ε, UNKNOWN if ambiguous

## Results

| State | Candidates | Raw Δ terminal | Preference | Confidence |
|---|---|---|---|---|
| 3 d3 h0 | ['SELL', 'CONTINUE'] | +981 | SELL > CONTINUE | high |
| 17 d7 h0 | ['PLANT', 'CONTINUE'] | +3081 | PLANT > CONTINUE | high |
| 17 d9 h0 | ['PLANT', 'CONTINUE'] | +9961 | CONTINUE > PLANT | high |
| 21 d9 h0 | ['PLANT', 'CONTINUE'] | +3168 | PLANT > CONTINUE | high |
| 17 d14 h14 | ['SELL', 'CONTINUE'] | +0 | UNKNOWN (near-tie) | low |
| 3 d10 h0 | ['SELL', 'CONTINUE'] | +3721 | SELL > CONTINUE | high |
| 3 d11 h0 | ['SELL', 'CONTINUE'] | +1461 | CONTINUE > SELL | high |
| 21 d11 h0 | ['PLANT', 'CONTINUE'] | +7120 | PLANT > CONTINUE | high |
| 3 d12 h0 | ['SELL', 'CONTINUE'] | -8699 | SELL > CONTINUE | high |
| 15 d12 h0 | ['PLANT', 'CONTINUE'] | +2076 | CONTINUE > PLANT | high |
| 21 d12 h0 | ['PLANT', 'CONTINUE'] | -4529 | CONTINUE > PLANT | high |
| 12 d13 h17 | ['SELL', 'CONTINUE'] | -109 | CONTINUE > SELL | medium |
| 21 d14 h0 | ['PLANT', 'CONTINUE'] | -1601 | PLANT > CONTINUE | high |
| 15 d13 h0 | ['PLANT', 'CONTINUE'] | -3107 | CONTINUE > PLANT | high |
| 21 d13 h1 | ['PLANT', 'CONTINUE'] | +4786 | PLANT > CONTINUE | high |
| 12 d13 h0 | ['PLANT', 'CONTINUE'] | +129 | PLANT > CONTINUE | medium |
| 6 d13 h0 | ['PLANT', 'CONTINUE'] | +3537 | PLANT > CONTINUE | high |
| 15 d13 h1 | ['PLANT', 'CONTINUE'] | +3107 | CONTINUE > PLANT | high |
| 21 d13 h0 | ['PLANT', 'CONTINUE'] | -4786 | PLANT > CONTINUE | high |
| 17 d13 h1 | ['PLANT', 'CONTINUE'] | -7785 | PLANT > CONTINUE | high |
| 6 d15 h21 | ['PLANT', 'CONTINUE'] | +1677 | PLANT > CONTINUE | high |
| 6 d16 h1 | ['PLANT', 'CONTINUE'] | +1286 | CONTINUE > PLANT | high |
| 6 d17 h0 | ['PLANT', 'CONTINUE'] | +508 | PLANT > CONTINUE | high |
| 15 d16 h23 | ['SELL', 'CONTINUE'] | -119 | CONTINUE > SELL | medium |

## Coverage by regime

- {'M6': 24}

## Stop

- Unresolved (UNKNOWN): 1/24
- Verdict: ADEQUATE for next

## Leakage: PASS — no outcome in state representation
