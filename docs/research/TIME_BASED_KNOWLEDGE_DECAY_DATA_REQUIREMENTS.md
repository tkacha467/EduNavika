# Time-Based Knowledge Decay Data Requirements (Model B)

**Phase:** ED-ML-01  
**Status:** Dataset Acquired & Audited; Model B Training Not Yet Authorized

## 1. Why ASSISTments 2009–2010 Cannot Support Model B
`assistments_2009_2010_skill_builder_corrected_collapsed.csv` provides only `order_id` (a sequence index), with no wall-clock timestamps. Interaction-step gaps (`steps_since_last_skill_practice`) cannot substitute for elapsed retention intervals (`Δt`) because two steps may be separated by seconds within a single session or by months across school terms.

## 2. Acquired Timestamped Dataset for Model B
- **Dataset:** ASSISTments 2012–2013 with predictions (`2012-2013-data-with-predictions-4-final.csv`)
- **DOI:** `10.6084/m9.figshare.25310431` (direct Figshare download returned `HTTP 403`; acquired from the official Google Drive mirror `https://drive.google.com/file/d/1cU6Ft4R3hLqA7G1rIGArVfelSZvc6RxY/view`)
- **Local Archive:** `data/research/raw/assistments_2012_2013_with_predictions.zip`
- **Size:** `576,365,408` bytes
- **SHA-256:** `7bb18f932f97e63c2eb34bb869c44cd4f46f4adec4d7fe02298578dbba572445`
- **Verified Wall-Clock Timestamp Columns:** `start_time`, `end_time` (e.g., `2012-09-28 15:11:27`, `2012-10-09 11:01:52`, `2013-03-07 10:53:20`)

## 3. Mandatory Preconditions Before Model B Training
1. Separately approved Model B experimental protocol defining exact elapsed-time (`Δt`) computation from `end_time` of prior skill attempt to `start_time` of current skill attempt, minimum spacing thresholds (to separate within-session practice from delayed retention), and outlier/clock-skew filtering.
2. Verification of learner-grouped and temporal split integrity on the 2012–2013 schema, including handling of empty `skill_id` rows (`skill_id == ""` observed in sample row 1).
3. Strict isolation of external middle-school math skill namespaces from EduNavika's active Standard 11–12 Science / JEE / NEET curriculum.
