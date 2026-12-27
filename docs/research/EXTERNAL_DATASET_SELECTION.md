# External Dataset Selection (`ED-CORE-02`)

| Candidate | Source & License | Accessibility | Selection Verdict | Rationale |
|---|---|---|---|---|
| **ASSISTments 2009–2010 Skill-Builder (`corrected_collapsed`)** | PyKT official mirror (`1NNXHFRxcArrU0ZJSb9BIL56vmUt5FhlE`), Academic Research Use | **Acquired (`64.4 MB`, `346,860` rows)** | **PRIMARY SELECTED** | Clean learner (`4,217`), item (`26,688`), skill (`150`), correctness, response time (`ms_first_response`), hint count, and `order_id` sequence; `0` missing skills/RT. Limitation: no wall-clock UTC timestamps. |
| **Duolingo Half-Life Regression (`ACL 2016`)** | Harvard Dataverse `doi:10.7910/DVN/N8XJME`, MIT License | **Blocked (`HTTP 403` Akamai WAF)** | **DEFERRED (WAF Blocked)** | Gold-standard spaced-repetition benchmark, but automated CLI access blocked by Dataverse WAF. |
| **Junyi Academy** | Kaggle (`junyiacademy/...`) | **Auth Required** | **DEFERRED** | Requires Kaggle credentials; skipped to avoid auth barriers. |
| **EdNet (`KT1`–`KT4`)** | `github.com/riiid/ednet`, CC BY-NC 4.0 | **Multi-GB archive** | **DEFERRED** | Unnecessary multi-GB download when ASSISTments 2009–2010 provides clean `346,860` interactions. |

External skill namespaces (`ext::assistments2009::*`) are strictly isolated from EduNavika's `624` active Standard 11–12 topics.
