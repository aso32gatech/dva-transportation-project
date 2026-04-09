# Findings (draft for paper)

Standalone findings text for merging into a graduate-level report. Numbers come from `data/processed/zip_quadrant_summary.csv` and `data/processed/zip_good_bad_summary.csv` produced by the pipeline (`build_zip_need_efficiency_table.py`, `export_zip_quadrant_and_scores.py`).

**Update:** The pipeline now defaults to a **3×3** matrix (Low / Medium / High per axis) with tunable **`--scope`** and **`--efficiency-mode`** (see `README_PIPELINE.md`). Refresh counts in the prose below from your latest CSVs; the narrative still reflects an older **2×2** national run until you edit it.

---

## Findings

We linked Census-derived **transit commute need** at the ZCTA level (share of workers commuting by public transportation) to a **service-intensity proxy** constructed by allocating National Transit Database (NTD) route-level “reported length” miles to ZCTAs using the spatial density of GTFS-linked transit stops. Each ZCTA was then classified into one of four quadrants according to whether its need metric and efficiency metric fell above or below **national** cutoffs defined as the **75th percentile among strictly positive values** on each dimension. Zeros were therefore classified as “low” on the corresponding axis. This rule set reflects the empirical sparsity of transit commuting and allocated service outside major urban systems: a median-based split would have collapsed most units into a single category.

**National distribution of quadrants.** The classification is **heavily concentrated** in the low-need / low-efficiency cell. Approximately **28,838** ZCTAs (**~89%** of classified units) fall into **Low efficiency / Low need**, with mean transit commute share near **0.38%** and mean allocated report-length miles near **0.008** under the constructed proxy. By contrast, only **266** ZCTAs (**<1%**) satisfy **High efficiency / High need** simultaneously, with mean transit share about **24.5%** and mean allocated miles about **10.2**. An intermediate set of **3,141** ZCTAs (**~10%**) exhibits **High need** but **Low efficiency** on the national scale (**Low efficiency / High need**); this is the quadrant we label **underserved** for reporting purposes. Mean transit share in that group is about **11.9%**, while mean allocated miles remains modest (**~0.29**), well below the high/high cell. **High efficiency / Low need** is **rare** (**22** ZCTAs), with high allocated miles (**~32** mean) but comparatively low need (**~1.5%** mean share). Aligning with the quadrant logic, the **“Bad (underserved)”** summary flag identifies the same **3,141** ZCTAs as the low-efficiency / high-need set; all other classified ZCTAs are flagged **“Not Bad.”**

**Interpretation at national scale.** Two substantive patterns follow. First, **most** of the country sits in a **low-activity regime** on both dimensions: limited reported transit commuting in the ACS and little allocated NTD mileage after the stop-based allocation. Second, where **need is nationally “high,”** it is **far more common** to pair with **low** rather than **high** efficiency on this proxy (**3,141** versus **266**), which supports a narrative of **spatial mismatch** between measured commuter reliance and the intensity of allocated service under our operationalization—**subject to the limitations of the proxy** (stop-based allocation, national thresholds, and use of route length rather than quality or ridership).

**Need-side clustering (HDBSCAN).** Unsupervised clustering on need features (separate from the quadrant split) produced **substantial noise labeling**: a large share of ZCTAs in the dominant low/low quadrant are flagged as **noise** in the need-only cluster layer (**noise_share ≈ 0.88** in that quadrant), consistent with **weak separation** of sparse, heavy-tailed transit-commute structure at national scale. Quadrants involving **high need** show **complete** assignment to non-noise clusters in the summary table (**noise_share = 1.0** for the high-need rows as aggregated), indicating that **high-need ZCTAs** are more **coherent** in feature space for the chosen clustering parameters—though cluster ids should be interpreted as **descriptive**, not as policy jurisdictions.

**Geographic reading (choropleth maps).** Mapped against 2020 ZCTA boundaries, the national view is **visually dominated** by the low/low class, as expected from the tabulation. **Large metropolitan regions** (e.g., Northeast corridor, Bay Area, and other dense transit markets) show **contiguous expanses** of the **high-need / low-efficiency** class, while **high/high** appears as **small cores** within the strongest transit corridors—again consistent with the **scarcity** of joint “high” classification under **national** cutoffs. This pattern underscores that **regional maps** emphasize **variation within urban systems**, whereas **national classification** emphasizes **how each ZCTA ranks relative to the entire U.S. distribution**—a distinction that should be explicit when interpreting local color patterns as “performance” versus **relative standing**.

**Caveats.** Findings are **conditional on** (i) ACS **place-of-work commute mode** as the need measure, (ii) **NTD-reported length** allocated by **stop counts** as the efficiency proxy, and (iii) **national, quantile-on-positive** thresholds that **mechanically** yield **few** high/high and high/low cells. Alternative thresholds (e.g., **metro-specific** cutoffs) or **continuous** mapping would alter the visual balance of maps without changing the underlying associations in the merged data.

---

## Source tables (for your reference)

| File | Contents |
|------|----------|
| `data/processed/zip_quadrant_summary.csv` | Counts and means by quadrant; `noise_share` from HDBSCAN merge |
| `data/processed/zip_good_bad_summary.csv` | Counts for `Bad (underserved)` vs `Not Bad` |

Re-run the pipeline to refresh numbers: `python scripts/run_all_pipeline.py`.
