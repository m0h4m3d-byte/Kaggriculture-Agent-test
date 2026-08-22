# AI_CONTEXT.md — Kaggriculture Agent Operation Context

> **اقرأ هذا الملف أولًا قبل أي عمل داخل المشروع.**
> **اقرأ أيضًا `docs/overview.txt` بالكامل — هو جزء أساسي من Project Context ويجب اعتبار محتواه مرجعًا إلزاميًا إلى جانب هذا الملف قبل تنفيذ أي مهمة تؤثر على المشروع أو معماريته أو الاستراتيجية أو البحث أو الـbenchmarks أو الـbehavioral clones.**
> هذا ملف "مصدر السياق التشغيلي الموحد" لأي وكيل AI جديد يدخل المشروع.
> الهدف: منع تكرار التحقيقات، منع الرجوع للخلف، منع إعادة نفس التحليل، ونقل الحالة الدقيقة بلا فقد.

---

# 1. PROJECT_IDENTITY

- **اسم المشروع:** Kaggriculture Agent
- **طبيعة المشروع:** وكيل منافسة (competition agent) لمسابقة **Kaggriculture** على منصة Kaggle (لعبة زراعة بين لاعبَين، موسم 30 يومًا / 720 خطوة، سوق ديناميكي).
- **الهدف النهائي:** بناء وكيل منافِس **قوي، مستقر، اقتصادي، قابل للتحقق (explainable)، وآمن للتفعيل (safe to activate)**.
- **توضيح مهم:** الـ **BUY-side evaluator هو مكوّن داخل الوكيل** (وحدة مساعدة/تقييم) **وليس الهدف النهائي للمشروع**. المشروع هو الوكيل كاملًا، والـ evaluator مكوّن يحب أن "يكسب" حقه في التحكم بالقرارات عبر أدلة.

---

# 2. FINAL OBJECTIVE

بناء وكيل Kaggriculture يستطيع اتخاذ **قرارات اقتصادية أفضل من baseline** مع الحفاظ على:

- **profitability** — الربحية
- **robustness** — الاستقرار عبر بذور/مباريات متعددة
- **explainability** — كل قرار له تتبّع سببي واضح
- **economic correctness** — الحساب الاقتصادي بلا مضاعفة (single counting)
- **reproducibility** — قابلية إعادة الإنتاج
- **baseline safety** — الحفاظ على حماية baseline
- **resistance to catastrophic false vetoes** — مقاومة الرفض الضار الكارثي

**لا يعتبر تحسّن reward في بذرة واحدة نجاحًا** — النجاح يتطلب تحسينًا عامًّا ومبرَّرًا سببيًّا.

---

# 3. ARCHITECTURE

## البنية الفعلية الحالية (مقروءة من الكود)

```
Environment (obs)
   → GameState (gamestate.py)          # تحليل الملاحظة الخام إلى حالة مهيكلة
   → Economy (economy.py MarketEngine) # أوامر السوق: SELL / BUY_SEED / BUY_ANIMAL / HIRE / BUY_LAND / BUY_PRODUCT
   → Planner (planner.py FarmPlanner)  # مهام الحقل: PLANT / WATER / HARVEST / FEED / CARE / ...
   → Coordination Layer (coord/)       # استشارية / read-only (معطّلة افتراضيًا)
        → BUY evaluator (evaluation.py)# يقيّم قرارات الشراء افتراضيًا، لا يغيّر شيئًا ما لم يُفعَّل
   → Research / Counterfactual validation (research/, tests/)
```

## وصف الوحدات

- **`main.py`** — نقطة الدخول `agent_function(obs)`. يقرأ الملاحظة، يثبّت اليوم/الساعة، ويخصّص أوامر السوق `MarketEngine.build_orders` + وظائف الحقل `FarmPlanner.collect_jobs/unit_action` في قاموس `{farmer, hands, market}`. فيه «حارس التطابق»: طبقة التنسيق داخل `COORD_LAYER` ولا تُبنى أبدًا إذا كان `COORD_BUY=False`.
- **`economy.py`** — محرّك السوق. كل أوامر السوق مع الـ tunables (موثّق لكل تجربة اعتماد/رفضها). يضم `EconomyEngine` (خوارزمي legacy غير مستخدم). هنا منطق البيع/الشراء والاحتياطيات وforce-dump.
- **`strategy.py`** — بوابات أطوار اليوم (seed windows, land due, hire target, animal buy window, sell days...). كل رقمها مقتبس من الكود السابق v11.
- **`planner.py`** — مخطط المزرعة: يجمّع المهام بترتيب أولوية عالمي ويوزّعها على الوحدات مع `_step` للموضع والحركة x-first. وفيه استمرارية الاقتراب (approach affinity).
- **`gamestate.py`** — تعريفا الكائنات `Tile` و `GameState` مع `from_obs()` لتحويل لوحة الملاحظة إلى بلاط مهيكل.
- **`navigation.py`** — أدوات تنقل مستقلة (أقرب بلاط فارغ/شعب/حيوان، اتجاه الحركة). لا يستخدمها `planner._step` (انحراف متعمد موثّق).
- **`coord/`** — **طبقة التنسيق الاقتصادي**، استشارية حاليًا (`COORD_LAYER=False`, `COORD_SELL=False`, `COORD_BUY=False`). تعمل بسلسلة: `Observation → EconomicState → Projection → Valuation → Allocation → Directive` + `Registry`.
- **`coord/state.py`** — `EconomicState` (قراءة مصنّفة بمصادقها) + `CoordRegistry` (ذاكرة عبر الخطوات) + `CropView/AnimalView` (نظرات tile) + `_plant_schedule`/`_animal_schedule`.
- **`coord/projection.py`** — إسقاط السقيفة (shed) عبر أفق (HORIZON_DAYS=5): ماذا ستحوي السقيفة عند h0 كل يوم إذا استمر الوكيل الحالي.
- **`coord/valuation.py`** — **Stage 2:** القيمة الحدّلية لكل صنف. الناتج `g = V - S` (الفرق بين قيمة الاحتفاظ وقيمة البيع اليوم).
- **`coord/allocation.py`** — **Stage 3:** قرارات بيع/HOLD على مستوى السقيفة مع «سعر الظل» (shadow price).
- **`coord/evaluation.py`** — **Stage 4:** الـ **BUY-side evaluator** (قراءة فقط عند تفعيله): `evaluate_action(state, registry, projection, candidate)` يعيد `BUY / DO_NOTHING / AMBIGUOUS` عبر محاكاة فرعين؛ لا يصدر أوامرًا.
- **`tests/`** — اختبارات التوافق (parity)، المعايرة (benchmark)، وتجارب الانعزال baseline (`run_*.py`).
- **`research/`** — نصوص بحثية خارج الإنتاج (shadow probes, counterfactual fork validation, activation probes). **ليست في الحزم الإنتاجية.**

## علاقة baseline

- **مسار الإنتاج محمي** بمقدار **parity guard** في `main.py:132` (`if coord_cfg.COORD_BUY:`) — بـ `COORD_BUY=False` الـ evaluator لا يُبنى ولا يستدعى أبدًا في مسار الأوامر/الأفعال.
- طبقة التنسيق **استشارية / قراءة فقط**: لا تغيّر أبدًا الخطة النهائية `orders/jobs/actions`.

---

# 4. BASELINE PROTECTION

- **`COORD_BUY = False`** (مؤكد في `src/coord/config.py:22`).
- **baseline هو المرجع المحمي** (المفترض: `stage-3-final`، مكافئ بـ `monolith_ref`).
- لا يتم تفعيل أي authority للـ evaluator أثناء البحث.
- **parity يجب أن يبقى محفوظًا** في كل خطوة.
- أي تغيير يجب أن يثبت أنه **لا يغيّر baseline** عندما تكون `COORD_BUY=False`.
- **لا commit/push إلا بتصريح صريح.**
---

# 5. MASTER ROADMAP

المسار الكامل:

```
BASELINE
→ ENVIRONMENT / ECONOMY UNDERSTANDING
→ BUY-SIDE EVALUATOR
→ SHADOW / COUNTERFACTUAL RESEARCH
→ FORENSIC VALIDATION
→ ROOT-CAUSE INVESTIGATION
→ CORRECTION DESIGN
→ CORRECTION IMPLEMENTATION
→ CORRECTION VALIDATION
→ FULL COMPETITIVE REVALIDATION
→ ACTIVATION REVIEW
→ CONTROLLED ACTIVATION
→ FINAL COMPETITIVE VALIDATION
→ SUBMISSION BUILD
→ COMPETITION SUBMISSION
```

- **BASELINE** — المحمي؛ كل تغيير يرجع إليه ويُختبر ضده.
- **ENVIRONMENT / ECONOMY UNDERSTANDING** — فهم قواعد اللعبة واقتصادها (مُنجز).
- **BUY-SIDE EVALUATOR** — بناء المقيّم (مُنجز).
- **SHADOW / COUNTERFACTUAL RESEARCH** — تشغيل مباريات ظلية/معكوسة لفهم أثر القرارات (مُنجز).
- **FORENSIC VALIDATION** — تقصّي الحقائق مقابل الـ replay/الـ sandbox (مُنجز).
- **ROOT-CAUSE INVESTIGATION** — تحديد الأسباب الجذرية للـ harmful vetoes (جاري).
- **CORRECTION DESIGN** — تصميم التصحيح بمبرِّر سببي (لاحقًا).
- **CORRECTION IMPLEMENTATION** — تنفيذ التصحيح مع حماية baseline (لاحقًا).
- **CORRECTION VALIDATION** — إثبات عبر حالات + controls (لاحقًا).
- **FULL COMPETITIVE REVALIDATION** — إعادة تقييم كاملة (متعدد بذور، صلابة). **Phase 6**.
- **ACTIVATION REVIEW** — مقاطعة صريحة: هل كسب evaluator الحق؟ **Phase 7**.
- **CONTROLLED ACTIVATION** — `COORD_BUY=True` مع متابعة. **Phase 8**.
- **FINAL COMPETITIVE VALIDATION** — تقييم نهائي كامل. **Phase 9**.
- **SUBMISSION BUILD** — تغليف نظيف (main.py + src) لا يحتوي research-only، ثم smoke test.
- **COMPETITION SUBMISSION** — إرسال.

**كل مرحلة gated**: لا انتقال تلقائي بينها.

---

# 6. COMPLETED PHASES

بالترتيب (خلاصة، لا نذكر كل التجارب الصغيرة):

1. **بناء BUY-side evaluator** — تم بناؤه (`src/coord/evaluation.py` المقابل للـ probe `research/evaluation_probe.py`).
2. **Counterfactual research** — فُهم المسار المعكوس عبر بيانات fork.
3. **Shadow validation** — تشغيل الوكيل بلا تفعيل authority (بحثي فقط).
4. **اكتشاف harmful vetoes** — اتضح أن الـ evaluator ينتج قرارات ضارة `DO_NOTHING` في بذور محددة: **Seeds 6, 12, 15, 17**.
5. **Phase 5A** — تحقيق جذري بدائي (feed/cash/labor/band).
6. **Phase 5A.1** — إكمال فرضيات (planting state, feed, execution, expenditure).
7. **Phase 5B** — أخذ جدّي في النظر (feed per-animal + state preservation).
8. **feed representation correction** — تم (per-animal) وفعاليته جزئيًا فقط.
9. **state representation investigation** — فقد الحالة عبر `CropView → BranchState`.
10. **state preservation correction** — أُدخلت واعتمدت من Baseline.

> ملاحظة: تفاصيل ذلك أوسع في `BUY_SIDE_PHASE5B*.md`.

---

# 7. IMPORTANT FORENSIC FINDINGS

النتائج المثبتة أو المثبتة جزئيًا:

- **Feed representation** كان **خشنًا (coarse)**: تقدّم `feed_ok` عام دون تمييز per animal.
- **per-animal feed correction** — كانت **حقيقية** لكن **أثرها صغير** (+10 إلى +20 net في الحالات الضارة المعينة) — أي correction فعلي وجزئي فقط.
- **planting / free-tile representation** — لم تُثبت أنها **السبب الرئيسي** لحالات الضارة.
- **deterministic model error** — موجود ومحدد (feed, pending, seed_plan, unit_task, water). لا يُخفى داخل uncertainty.
- **uncertainty band** — كانت **أضيق بكثير** من الخطأ الفعلي في بعض الحالات.
- **لا يجوز إخفاء deterministic bias داخل uncertainty** — مبدأ أساسي.
- **state representation loss** في `CropView → BranchState` كان **مهمًّا**.
- **per-tile task/execution state** كان **يُفقد**: `consecutive_unwatered`, `unit_task`.
- **`560 × 8 = 4480` تم تصحيحها إلى `70`**: الـ spread كان **per-product** وليس per-tile 8x، فكان الحساب مفرطًا 64x.
- **overlap / double-counting** تم تنظيفه (دمج تداخل بين `unit_task` و`execution`، وبين `WHEAT_ZONE` و`seed_plan`).
- **لا يوجد hidden "Class-6" decision rail** حسب التحقيقات الحالية.
- **counterfactual identity** ما زالت محفوظة (`identity_err == 0`).

> **لا تكتب أي نتيجة على أنها "مؤكدة 100%" إذا كانت التقارير نفسها تقول `PARTIALLY PROVEN`.**

---

# 8. CURRENT STATE

الحالة الحالية بدقة:

| Component | الحالة |
|---|---|
| Feed representation | **IMPLEMENTED / PARTIALLY EFFECTIVE** |
| State representation | **IMPLEMENTED / PRESERVATION VALIDATED** |
| State economic utilization | **NOT COMPLETE** |
| Cash timing | **NOT FULLY RESOLVED** |
| Labor valuation | **NOT FULLY RESOLVED** |
| Water / Harvest execution economics | **NOT FULLY RESOLVED** (المشكلة المفتوحة الحالية) |
| Uncertainty | **NOT AUTHORIZED AS A WAY TO HIDE DETERMINISTIC ERROR** |
| Harmful vetoes | **STILL PRESENT** (**Seeds 6/12/15/17**) — attributed ≤54% UB، residual ≥46% |
| Production correction | **NONE JUSTIFIED** (لا تغيير إنتاجي؛ `src/` و`tests/` بلا تعديل) |
| COORD_BUY | **FALSE** |
| Activation | **BLOCKED** |
| Phases 1 → 5A | **CLOSED** |
| Phase 5B | **CLOSED** (causal root cause **PARTIALLY closed**) |
| Phase 5C / 5D | **CLOSED** (reality alignment؛ M1 wheat shadow = valuation-only) |
| Phase 6 | **CLOSED — evidence bank (H1–H9 مصنّفة، لا تنفيذ)** |
| Phase 7 (activation review) | **NOT STARTED** |

> ملاحظة: الحالة أعلاه مكتوبة من الكود الحالي (`evaluation.py`, `state.py`) وتقارير Phase 5A/5B، وليس من الذاكرة.
---

# 9. LAST COMPLETED TASK

**2026-08-22 — PHASE 6 CLOSED (evidence bank)** — آخر مهمة تم تنفيذها:

- مراجعة وإغلاق رسمي فوق كل أدلة 6A–6E، مع دمج executed-SELL telemetry من Phase 5B Gap-2 (قاعدة: submitted ≠ executed) — **بدون أي تجربة جديدة** وبدون أي مواد Phase 7.
- التصنيفات النهائية: H1 CONFIRMED (scoped؛ baseline متوافق 4/4 → لا فجوة مفتوحة) · H2 CONFIRMED (correlational؛ متوافق) · H3 CONFIRMED كـmarket-clock principle بفجوة منفّذة محدودة 8.1–17.8% من خط الميلون (~$1.3k–$6.0k UB/لعبة — تصحيح لتقدير $12.9k المبني على submitted) · H4/H5 CONFIRMED كفجوات هيكلية (الشكل القوي "wheat replaces all" مرفوض) · **H6 VALUATION-ONLY** (التصدير المنفذ ~280–312 وحدة/لعبة ≈ $23.5k–$25.4k محقق أصلًا في baseline — تصحيح جذري لادعاء "we under-export") · H7 UNPROVEN · H8 CONFIRMED (never-starve invariant gap) · H9 CONFIRMED (meta).
- لا يوجد causal proof لأي lever قبل تدخل إنتاجي + بوابة مستقبلية مصرّح بها؛ سلوك القادة = أنماط لها ثمن، ليست حقائق بذاتها.
- التقرير: `docs/reports/active/PHASE6_LEADER_REVERSE_ENGINEERING_REPORT.md` ← قسم "PHASE 6 CLOSURE REVIEW".

*(سابقًا في نفس اليوم)* **PHASE 5B FORMAL CLOSURE** (بعد موافقة المستخدم الصريحة):

- **causal closure = PARTIAL**: المنسوب إلى الـvetoes **≤54% حدّ أعلى** ($11,449 من $21,364)؛ residual **≥46%** ($9,915)، يسيطر عليه s17؛ لكل veto $1,003–$3,879 (24.2–74.8%).
- **Gap 1 (تدقيق محاسبي):** ادعاء "95% closed / residual 311–611" في 5B.5 **سُحب** — نتج عن جبر مسودة منشور حرفيًا + globalizing قيم خاصة بـs6 + دمج مزدوج + إعادة تقييم مكونات.
- **Gap 2 (SELL telemetry):** baseline لتحقيق البيع المنفذ أُنشئ بتكافؤ تام 4/4 بذور {6,12,15,17} (plain == instrumented == stored؛ منحنى نقود ساعي متطابق؛ EOD snapshots متطابقة؛ 0 mismatches تسوية نقدية عبر 2,233 دورة). حقائق: حد الـ10 أوامر/دورة غير مُقيِّد (0 cap-cut)؛ رفض نقص المخزون 25–33 وحدة/بذرة (~3–5%، WHEAT الأعلى)؛ MELON منفذ 100% بمتوسط 82–92% من ذروة $272؛ shed overflow شبه غائب.
- **M1 (wheat shadow):** valuation-only — **$0 measured decision recovery**.
- **WATER-veto displacement hypothesis:** **مرفوضة**.
- **قاعدة إلزامية جديدة:** أي استدلال اقتصادي أو counterfactual لاحق يجب أن يستخدم **executed SELL** (وليس submitted) — submitted ≠ executed؛ مرجع القياس: `research/output/sell_telemetry_results.json`.
- **لا يوجد production correction مبرَّر**؛ `COORD_BUY=False` كما هو؛ `src/` و`tests/` **بدون أي تعديل**.
- التقرير الحاسم: `docs/reports/active/PHASE5B_CLOSURE_REVIEW.md` (متضمنًا ملحق تنفيذ Option 2).

*(سجل تاريخي — قبل الإغلاق)* **Phase 5B state-preservation correction** — آخر مهمة تم تنفيذها آنذاك.

ما تم **حفظه** في الـ state (`EconomicState` ثم `_BranchState`):

- `consecutive_unwatered` (قيمة 0-2 لكل نبتة، من `CropView`)
- `pending_care_bonus` (لكل حيوان، من `AnimalView`)
- `watered_today` (تاريخه)
- `unit_task` affinity (خريطة `hand→(x,y,op)` مأخوذة عبر `RESEARCH_PLANNER_SNAPSHOT` — للobservation فقط)
- `planner task snapshot` (لقطة مهام المخطط، تعكس وحدة المهام المعلقة لكل وحدة/مزارع)
- `exact free-tile information` (`free_tiles_exact` عبر عدّ `None` غير SHED_TILES)
- `legal planting capacity` (`legal = min(free_exact, target - live)`)

**النتيجة الصريحة:**

- `state preservation succeeded` — الحالة الآن تحوي معلومات المحفوظة.
- لكن **state preservation ≠ economic utilization**.
- **الحفظ وحده لم يحل harmful vetoes** — القيمة المحفوظة الآن موصلة إلى `_BranchState` لكن **ليست مستخدمة** لتغيير قيمة WATER/HARVEST المكافئة.

إثبات في الكود: في `_plant_schedule` (state.py) لا يُقرأ `watered_today` / `unwatered_days` كميكانيكية إنتاج؛ `planner_tasks` لا يُمرَّر إلى `_BranchState` في `_simulate_branch`.

---

# 10. CURRENT TASK

**المهمة الحالية (صريح):**

> "لا توجد مهمة نشطة حاليًا — بانتظار توجيه المستخدم بعد إغلاق Phase 5B."

**(محدَّث بعد الإغلاق)** المطلوب الآن: لا شيء تلقائيًا. المرحلة التالية وفق خارطة الطريق هي مراجعة **Phase 6 evidence bank** ثم **Phase 7 activation review** — ولا تبدأ إلا بتصريح صريح.

*(سجل تاريخي — مهمة ما قبل الإغلاق، لا تُنفَّذ الآن):*

المطلوب:

1. تتبع تنفيذ **WATER / HARVEST** الفعلي في `actual trajectory`.
2. التحقق من تأثير **`unit_task`**.
3. التحقق من **`consecutive_unwatered`**.
4. التحقق من **`watered_today`**.
5. التحقق من **`pending care`**.
6. مقارنة **actual trajectory** بالـ **counterfactual trajectory**.
7. إثبات **مقدار التأثير الاقتصادي الحقيقي** (ليس مجرد حفظ).
8. التأكد من عدم وجود **double counting**.
9. التأكد من عدم استخدام **uncertainty** لإخفاء **deterministic bias**.

**لا يُنفَّذ correction جديد قبل وجود causal evidence كافٍ.**

---

# 11. NEXT STEP

الخطوة التالية المحددة:

> **(محدَّث بعد إغلاق 5B):** لا خطوة تالية قبل تصريح المستخدم. عند التصريح: مراجعة/دمج Phase 6 evidence bank، ثم Phase 7 activation review. **لا تنتقل تلقائيًا إلى أي مرحلة.**

*(سجل تاريخي)* الخطوة التالية آنذاك:

> **Research-only forensic tracing داخل research harness.**

- جمع الأدلة في الـ **harmful-veto seeds: 6, 12, 15, 17**.
- مع التركيز على: per-hour tile state, `unit_task`, `watered_today`, `consecutive_unwatered`, `pending care`, execution ordering, **WATER**, **HARVEST**, actual trajectory, counterfactual trajectory.
- خصوصًا **seeds 12/15/17** حيث كانت observability السابقة **غير مكتملة** (لقطات فقط عند h0، وليس per-hour).

**لا تنتقل تلقائيًا إلى Phase 5C.**

---

# 12. PHASE 5C ENTRY REQUIREMENTS

Phase 5C **لا تبدأ** إلا بعد إغلاق Phase 5B.

شروط الدخول:

- correction implemented
- causal justification — مبرّر سببي
- harmful-veto analysis — تحليل الحالات الضارة
- positive controls — مراقبات إيجابية
- negative controls — مراقبات سلبية
- ambiguous controls — مراقبات غامضة تبقى غامضة
- counterfactual identity
- economic single-counting
- hidden-rail audit — لا سكك قرار مخفية
- baseline parity
- regression safety
- runtime — زمن تنفيذ مقبول
- memory — ذاكرة مقبولة
---

# 13. PHASES 6–9

- **Phase 6 — Full competitive revalidation:** تقييم كامل: متعدد بذور، long-run، reward distribution، variance، catastrophic losses، robustness. الهدف النهائي: **CRIT < 6**.
- **Phase 7 — Activation review:** مقاطعة صريحة: "هل كسب المستند الحقّ في التحكم الحقيقي بالقرارات؟". مراجعة: harmful veto rate, false vetoes, false buys, reward distribution, robustness, safety, catastrophic-loss behavior, baseline preservation. **البوابة يجب أن تسمح بالفشل.**
- **Phase 8 — Controlled activation:** `COORD_BUY = True` فعل منضبط ومتابَع. إذا فُشِل **gate** حرج: **ROLL BACK / DISABLE AUTHORITY.**
- **Phase 9 — Final competitive validation:** reward, consistency, catastrophic-loss rate, runtime, memory, reproducibility, multi-seed performance, packaging integrity.
- ثم **Submission Build:** main.py + src/ + dependencies + clean package (لا research-only artifacts، لا debug contamination، لا hidden experimental state) → smoke test نهائي → إرسال.

**كل مرحلة gated ولا تتم القفز التلقائي بينها.**

---

# 14. NON-NEGOTIABLE RULES

1. **COORD_BUY remains FALSE** until explicitly authorized.
2. لا تحسين بناءً على **seed واحدة**.
3. لا **seed-specific hacks**.
4. لا **crop-specific hacks**.
5. لا **day-specific hacks**.
6. لا **opponent/leaderboard leakage**.
7. لا **future leakage**.
8. لا **double-counting** (لا مضاعفة اقتصادية).
9. لا **hidden decision rails** (Class-6).
10. لا إخفاء **deterministic bias** داخل **uncertainty**.
11. **baseline parity يجب أن يبقى محفوظًا**.
12. **research-only يعني research-only** (لا إنتاج، لا تفعيل).
13. لا **commit/push بدون تصريح**.
14. لا تعتبر **reward improvement** وحده دليل نجاح.
15. إذا فشل **gate** رئيسي: **STOP** وبلغ التقرير.
16. لا تنتقل للمرحلة التالية تلقائيًا.
17. لا تقل **"fixed"** إذا الدليل يقول **"partially effective"**.
18. كل **correction** يجب أن يكون له **causal evidence**.
19. كل **correction** يجب اختباره ضد **controls**.
20. الأولوية لصحة النموذج والـ **causal accounting**، لا لرقم reward مؤقت.

---

# 15. KNOWN FAILED / REJECTED IDEAS

أفكار رُفضت أو ثبت أنها غير كافية:

- **planting / free-tile correction** كسبب رئيسي لحالات الضارة (لم يُثبت أنه dominant).
- **feed representation** كحلّ كامل للمشكلة (فهي حقيقية لكنها جزئية).
- **توسيع uncertainty band** لإخفاء الخطأ (محرّم صراحة).
- **أي seed-specific tuning** (ممنوع).
- **أي correction لا يملك causal evidence**.
- افتراض أن **الحفظ بمفرده يصلح** (برهنت التجارب عكس ذلك).
- **إعادة فتح تحقيق تم إغلاقه** إلا إذا ظهر دليل جديد يتطلب ذلك.

> الغاية: منع AI جديد من إعادة تجربة مرفوضة.

---

# 16. VALIDATION STATUS

| Component | الحالة | Evidence |
|---|---|---|
| **Baseline** | PROTECTED | `COORD_BUY=False`, guard `main.py:132` |
| **BUY evaluator** | Built, advisory-only | `evaluation.py`, `COORD_BUY=False` |
| **Counterfactual** | PROVEN (identity) | `identity_err==0` in CF forks |
| **Feed** | IMPLEMENTED / PARTIALLY EFFECTIVE | `evaluation.py:625-648` per-animal |
| **State preservation** | IMPLEMENTED / PRESERVATION VALIDATED | `state.py:695-699`, `_branch_initial` |
| **Cash** | NOT FULLY RESOLVED | design موجودة لكن not implemented |
| **Labor** | NOT FULLY RESOLVED | saturation / feed_gap interplay |
| **Water / HARVEST** | NOT FULLY RESOLVED (**open**) | `_plant_schedule` لا يقرأ `watered_today`/`unwatered_days` |
| **Uncertainty** | NOT AUTHORIZED as hiding mechanism | `_uncertainty_band` measured only |
| **Harmful vetoes** | STILL PRESENT (6/12/15/17) | overlays |
| **Phase 5B** | **CLOSED — causal root cause PARTIALLY closed** (attributed ≤54% UB؛ residual ≥46%؛ s17-dominated) | `PHASE5B_CLOSURE_REVIEW.md` + 5B1–5B7 |
| **Phase 5C** | **CLOSED** (reality-alignment validation) | `PHASE5C_REALITY_ALIGNMENT_REPORT.md` |
| **Phase 5D (M1 wheat shadow)** | **CLOSED — valuation-only، $0 measured decision recovery** | `PHASE5D_M1_WHEAT_SHADOW_VALIDATION_REPORT.md` |
| **WATER-veto displacement** | **REJECTED** | water-harvest traces (`wh_*`) |
| **SELL executed-telemetry baseline** | **ESTABLISHED — submitted ≠ executed** | `research/output/sell_telemetry_*.json` |
| **Production correction** | **NONE justified** | closure review verdict |
| **Phase 6** | **CLOSED — evidence bank (H1–H9 classified؛ no implementation)** | closure section 2026-08-22 in `PHASE6_LEADER_REVERSE_ENGINEERING_REPORT.md` |
| **Phase 7** | **NOT STARTED** | — |
| **Activation** | BLOCKED | COORD_BUY=False |
---

# 17. IMPORTANT REPORTS / FILES

قبل أي قرار جديد، راجع التقارير النشطة (مرجعية الحالة الحالية) أولًا — وهي موجودة الآن في **`docs/reports/active/`** (انظر `docs/reports/active/index.md`). التقارير التاريخية/المطوية في **`docs/reports/history/`** (`docs/reports/history/index.md`).

- **`docs/overview.txt`** — **مرجع إلزامي ضمن Project Context**: يحتوي المواصفات الكاملة للمنافسة (قواعد اللعبة، جداول المحاصيل والحيوانات، آلية السوق والتسعير الديناميكي، ترتيب معالجة الأدوار، تنسيق الملاحظات، قيود التقديم، والمكافآت). يجب قراءته بالكامل قبل بدء أي مهمة تؤثر على المشروع أو معماريته أو الاستراتيجية أو البحث أو الـbenchmarks أو الـbehavioral clones، ويجب اعتبار محتواه جزءًا من السياق المرجعي إلى جانب `AI_CONTEXT.md`.

- **`BUY_SIDE_PHASE5B_STATE_CORRECTION_IMPLEMENTATION.md`** — التصحيح الحالي (state preservation).
- **`BUY_SIDE_PHASE5B_CORRECTION_COMPLETION_REPORT.md`** — feed per-animal + الجزئية.
- **`BUY_SIDE_PHASE5B1_RESIDUAL_ROOT_CAUSE_CLOSURE.md`**
- **`BUY_SIDE_PHASE5B2_RESIDUAL_CLOSURE_REPORT.md`**
- **`BUY_SIDE_PHASE5B3_CAUSAL_CLOSURE_AND_CORRECTION_DESIGN.md`**
- **`BUY_SIDE_PHASE5B4_FINAL_CAUSAL_CLOSURE.md`** (53: تصحيح 560×8 ⟶ 70)
- **`BUY_SIDE_PHASE5B5_FINAL_RESIDUAL_GATE.md`**
- **`BUY_SIDE_PHASE5A1_FORENSIC_COMPLETION.md`**
- **`PHASE5B_CLOSURE_REVIEW.md`** — مراجعة إغلاق Phase 5B الرسمية (verdict + Gap 1 residual audit + Gap 2 SELL executed-telemetry). **المرجع الحاسم لحالة 5B.**
- **`PHASE5C_REALITY_ALIGNMENT_REPORT.md`**, **`PHASE5D_M1_WHEAT_SHADOW_VALIDATION_REPORT.md`**, **`PHASE6_LEADER_REVERSE_ENGINEERING_REPORT.md`**, **`PHASE7_COUNTERFACTUAL_VALIDATION_REPORT.md`** — تقارير الأطوار اللاحقة (الفهرس الرسمي والحالة اللحظية: `docs/reports/active/index.md`).
- **`research/run_sell_telemetry.py` / `analyze_sell_telemetry.py`** + **`research/output/sell_telemetry_results.json` / `sell_telemetry_summary.json`** — baseline تحقيق البيع المنفذ (المرجع الإلزامي لأي reasoning اقتصادي لاحق).
- **`BUY_SIDE_PHASE4_ROOT_CAUSE_INVESTIGATION.md`**
- **`BUY_SIDE_COUNTERFACTUAL_ECONOMIC_MODEL_ROOT_CAUSE_REPORT.md`**
- **`BUY_SIDE_DECISION_PRIMITIVE_REFINEMENT_IMPLEMENTATION_REPORT.md`**
- **`BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY.md`**

(كل ما سبق منقول من الجذر إلى `docs/reports/active/` — لا توجد ملفات تقارير .md متبقية في الجذر سوى README/AGENTS/AI_CONTEXT.)

الملفات البرمجية المرجعية:

- **`src/coord/evaluation.py`** — الـ evaluator (branch sim, per-animal feed, state preservation).
- **`src/coord/state.py`** — EconomicState, CropView/AnimalView, schedules, planner_tasks.
- **`src/main.py`** — حارس baseline (`COORD_BUY` guard).
- **`src/coord/config.py`** — المفاتيح (COORD_BUY / LAYER / SELL) والإعدادات.
- **`src/coord/projection.py`** — إسقاط السقيفة (المرجع لإشارة policy_sales).
- **`src/coord/valuation.py`** — القيم الحدّية.
- **`src/coord/allocation.py`** — الـ allocation / shadow price.
- **`tests/`** — parity suite (`test_*_parity.py`) و benchmark (`test_benchmark.py`, `run_*.py`).
- **`research/evaluation_probe.py`** — النموذج الأصلي للـ evaluator.
- **`research/cf_fork/fork_eval.py`, `run_fork_validation.py`** — counterfactual fork.
- **`research/output/`** — مخرجات الـ harness (activation_matrix, fork_*).

> لا تخترع أسماء ملفات غير موجودة — تحقق أولًا.

---

# 18. HANDOFF INSTRUCTION FOR FUTURE AI

> **قبل تنفيذ أي شيء، اتبع هذا:**

1. اقرأ هذا الملف **كاملًا**.
2. اقرأ الملفات التي يشير إليها قسم **CURRENT TASK** (خصوصًا 5B* + `evaluation.py` + `state.py`).
3. تحقق من **الكود الحالي** بدل افتراض أن التقرير القديم ما زال صحيحًا.
4. لا تعيد تحقيقًا تم **إغلاقه** إلا إذا ظهر **دليل جديد**.
5. لا تقفز إلى أي مرحلة جديدة (**Phase 6 implementation / Phase 7**) دون تصريح صريح من المستخدم.
6. لا تفعل **COORD_BUY**.
7. لا تعدّل **production code** إلا بعد **authorization واضح**.
8. اذكر ما هو **CONFIRMED / PARTIALLY PROVEN / UNRESOLVED**.
9. إذا وجدت تناقضًا → **توقف** وحدد التناقض بدل التخمين.
10. بعد كل مرحلة رئيسية، **حدّث `AI_CONTEXT.md`** بالحالة الجديدة.

---

# 19. CURRENT POSITION — ONE LINE

```
BASELINE PROTECTED
→ BUY evaluator researched
→ harmful vetoes identified
→ root causes partially proven
→ feed correction implemented
→ state preservation implemented
→ state preservation validated
→ economic utilization still incomplete
→ harmful vetoes remain (attributed ≤54% UB؛ residual ≥46%؛ s17-dominated)
→ no production correction justified
→ SELL executed-telemetry baseline established (submitted ≠ executed — إلزامي في أي استدلال اقتصادي/counterfactual لاحق)
→ M1 valuation-only ($0 measured decision recovery)
→ WATER-veto displacement rejected
→ PHASE 5B CLOSED
→ PHASE 6 CLOSED (evidence bank: H1–H9 classified)
→ PHASE 7 NOT STARTED
→ COORD_BUY FALSE
→ ACTIVATION BLOCKED
```

---

*Fin — AI_CONTEXT.md. اقرأه كأول مصدر قبل أي عمل جديد.*