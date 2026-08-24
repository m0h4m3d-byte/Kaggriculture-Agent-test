# AI_CONTEXT.md — Kaggriculture Agent Operation Context

> **اقرأ هذا الملف أولًا قبل أي عمل داخل المشروع.**
> **اقرأ أيضًا `docs/overview.txt` بالكامل — مرجع إلزامي لقواعد اللعبة والمواصفات.**
> الهدف: منع تكرار التحقيقات، منع الرجوع للخلف، ونقل الحالة الدقيقة بلا فقد.

---

# 1. PROJECT_IDENTITY

- **اسم المشروع:** Kaggriculture Agent
- **طبيعة المشروع:** وكيل منافسة لمسابقة Kaggriculture على Kaggle (موسم 30 يومًا / 720 خطوة).
- **الإنتاج الحالي:** GOLDEN_BASELINE-derived agent (~$86,355 متوسط على 30 seeds، 100% win rate).

---

# 2. PRODUCTION AGENT

## البنية

```
main.py (root)           <- نقطة الدخول agent_function(obs)
src/economy.py            <- MarketEngine: SELL/BUY/HIRE/LAND + adaptive milk hold + P4_V2A sheep floor
src/planner.py             <- FarmPlanner: job queue + unit dispatch (x-first stepper)
src/strategy.py              <- Day-phase gates (crop windows, sell days, liquidation)
src/constants.py          <- Game constants (P3 corrected max_yield_day values)
```

## الأداء المثبت

| Set | Mean | Worst | Wins |
|---|---|---|---|
| Development (seeds 3,6,12) | ~$90,030 | $91,090 | -- |
| Holdout (10 unseen seeds) | $65,825 | $44,955 | -- |
| Promotion gate (30 seeds vs starter) | **$86,355** | $60,011 | 30/30 |

## التحسينات المدمجة

| # | التحسين | الأثر |
|---|---|---|
| 1 | Adaptive milk hold (bull/bear detection at d12) | +$30-60/unit في bull markets |
| 2 | Late-game milk bail (-15% drop -> dump) | حماية من الانهيار |
| 3 | P4_V2A sheep floor (8 في no-YARN worlds) | +$1,333 |
| 4 | P3 corrected crop constants | توافق مع referee |
| 5 | Wool season-max tracking | تتبع ذروة الصوف |
| 6 | **CRITICAL FIX: wool_gate initialization** | **+$22k إلى +$28k** |

---

# 3. CRITICAL BUG FIX (wool_gate)

**الخطأ:** `wool_gate` كان يُعرَّف فقط داخل `if` block قد لا يُنفَّذ. عند الدعوة الثانية لـ `_sell()` عندما يهبط سعر WOOL تحت الذروة، المتغير غير مُعرَّف -> `UnboundLocalError` -> kaggle_environments يبتلع الخطأ صامتة -> **الوكيل يتوقف عن العمل تمامًا**.

**الإصلاح:** تهيئة `wool_gate = SELL_HOLD_DAY["WOOL"]` قبل الـ conditional block.

**الأثر:** seed 3 من $78,430 إلى $100,710 (+22,280). سطر واحد ضاعف الأداء تقريبًا.

---

# 4. REJECTED HYPOTHESES

**لا تعيد اختبار أي مما يلي بدون دليل جديد قاطع:**

| # | الفرضية | النتيجة | المرجع |
|---|---|---|---|
| P1 | Future-price SELL timing | REJECTED (3/12 vs 4/12) | P9_SELL_TIMING_TEST.md |
| P2 | Inventory-as-capital | Design principle only | غير مثبت causally |
| B1 | Confidence gate reduction (<500) | REJECTED (-45% reward collapse) | P9_CONFIDENCE_GATE_TEST.md |
| B2 | M2.1 comparison error | REJECTED (valuation error 6/6) | P9_M21_DIAGNOSTIC.md |
| B3 | Strawberry harvest priority boost | NOT_SUPPORTED (-12k إلى -15k) | P9_STRAWBERRY_TEST.md |
| B4 | Wheat endgame sprint (d17+) | REJECTED (-1242 mean) | P10_EXECUTION_DIFF.md |
| B5 | Weed clearing (DIG 3->2) | REJECTED (-4306 mean) | P10_EXECUTION_DIFF.md |
| H7 | SE quadrant purchase waste | MIXED (+2/6 -3/6) | P9_H7_SE_BLOCK_TEST.md |

**المبدأ النهائي:** Plausible != Proven

---

# 5. ARCHITECTURE NOTES

- **economy.py**: MarketEngine مع adaptive milk hold (bull/bear at d12)، late-game milk bail، P4_V2A sheep floor، wool season-max tracking. SELL_HOLD_DAY: MILK=8, WOOL=6, EGG=16, STRAWBERRY=13.
- **planner.py**: FarmPlanner بـ job queue بأولوية عالمية. HARVEST=2, WATER=2, PLANT=2, DIG=3, FEED=0, CARE=1. Maturity gate يمنع الزرع بعد LAST_PLAYABLE_DAY.
- **constants.py**: P3 corrected max_yield_day values (TOMATO=8, STRAWBERRY=10, MELON=12).
- **strategy.py**: Day-phase gates للـ crop seasons وland purchase timing وliquidation.
- **Phase 7 files محذوفة**: economic_state.py, candidate.py, valuation.py, execution.py, decision_engine.py — كلها كانت advisory فقط ولا تحسن الأداء (-45% عند التفعيل القسري).

---

# 6. KEY FINDINGS FROM PHASES 7-9

1. **M2.1 valuation error is fundamental** (6/6 failures): per-tile future production يعطي wheat +140 ثابتًا بينما counterfactual outcome يتراوح من -4529 إلى +9961.
2. **Confidence gate T500 هو الأمثل**: خفضه إلى T100/T25 يسبب -45% regression لأن M2.1 غير دقيق كفاية.
3. **Tile-level abstraction غير كافية**: portfolio state + temporal/resource constraints ضرورية لتفسير القرار.
4. **SELL timing لا يعتمد على price prediction ولا capacity opportunity** — كلا الفرضيتين رفضتا بالأدلة.
5. **v11 baseline parameters هي الأمثل** ضمن هذا النطاق — كل تعديل مقترح فشل بالاختبار المضبط.

---

# 7. FILE STRUCTURE

```
main.py                    <- entry point
src/
  economy.py               <- MarketEngine (core)
  planner.py                <- FarmPlanner
  strategy.py               <- day gates
  constants.py              <- game constants
  navigation.py             <- unused (planner has its own _step)
  gamestate.py              <- Tile/GameState helpers
  actions.py, task.py      <- helpers
research/
  output/                   <- evidence artifacts (100+ JSON/MD)
  *.py                      <- diagnostic scripts
docs/
  overview.txt              <- game specification (MANDATORY READ)
  reference/                <- competition rules, setup guide
  active/                   <- GOLDEN_BASELINE batch reports (P0-P7)
  reports/active/           <- key research reports (5 files)
tests/
  test_*_parity.py         <- baseline parity suites
GOLDEN_BASELINE/            <- original validated copy (reference only)
leader_behavioral_clones/   <- KAWASHIGI + Ryo clones (research only)
```

---

# 8. NON-NEGOTIABLE RULES

1. لا تعيد اختبار أي فرضية مرفوضة بدون دليل جديد قاطع.
2. لا seed-specific hacks أو day-specific hacks.
3. لا future leakage أو opponent leakage.
4. كل تغيير يمر عبر: Development -> Independent Validation -> Holdout Confirmation.
5. أي regression -> rollback فوري.
6. **Plausible != Proven** — الفكرة المنطقية ظاهريًا قد تفشل عمليًا.

---

# 9. CURRENT POSITION

```
GOLDEN_BASELINE-derived agent FROZEN as production candidate
wool_gate bug FIXED (+$22k to +$28k per seed)
Performance: ~$86k-108k per seed depending on market conditions
8+ hypotheses tested and rejected with controlled experiments
No further optimization without new external evidence from real competition
Next: Competition submission when ready
```

---

*AI_CONTEXT.md — Updated after Phase 9 closure and GOLDEN_BASELINE integration.*
