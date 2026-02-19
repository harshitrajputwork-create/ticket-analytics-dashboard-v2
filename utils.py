"""
utils.py – V2 data processing helpers for GIPL Ticket Analytics Dashboard
All TAT columns are used directly from the CSV export (pre-computed by the system).
"""
import pandas as pd
import numpy as np

# ── Status helpers ──────────────────────────────────────────────────────────────
CLOSED_STATUS   = ["closed"]
NOT_CLOSED      = ["open", "inprogress", "on hold", "completed"]   # normalised
STATUS_LABEL    = {                # raw → display label
    "closed":     "Closed",
    "open":       "Open",
    "completed":  "Completed",
    "inProgress": "In Progress",
    "onHold":     "On Hold",
    "rejected":   "Rejected",
}

def normalise_status(s: str) -> str:
    """Return the canonical raw status string, lower-stripped."""
    return str(s).strip()


def process_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and enrich the raw ticket dataframe."""
    df = df.copy()

    # ── Date columns ──────────────────────────────────────────────────────────
    date_cols = ["Created At", "Due Date", "Closed At", "Claimed At",
                 "Completed At", "Reopen At", "Last Updated"]
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce",
                                     format="%d %B %Y %I:%M %p")

    # ── Numeric TAT columns (already in the export) ───────────────────────────
    tat_cols = ["SLA (Hr)", "Response TAT (Hr)", "OnHold TAT (Hr)",
                "Completed TAT (Hr)", "Closed TAT (Hr)"]
    for col in tat_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── Fill blanks ───────────────────────────────────────────────────────────
    for col in ["Brands", "Store", "Priority", "Region", "Category",
                "Sub Category 1"]:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown").str.strip()

    df["Status"] = df["Status"].fillna("").str.strip()

    # ── Overdue flag:
    #    A ticket is overdue when Closure TAT > SLA (Hr).
    #    For non-closed tickets we use wall-clock hours since creation vs SLA.
    # ─────────────────────────────────────────────────────────────────────────
    def is_overdue(row):
        sla = row.get("SLA (Hr)")
        status = row["Status"]
        if pd.isna(sla) or sla <= 0:
            return False
        if status == "closed":
            closure_tat = row.get("Closed TAT (Hr)")
            if pd.notna(closure_tat):
                return closure_tat > sla
            return False
        else:
            # Not yet closed – compare elapsed hours to SLA
            created = row.get("Created At")
            due = row.get("Due Date")
            if pd.notna(due):
                return pd.Timestamp.now() > due
            return False

    df["Is Overdue"] = df.apply(is_overdue, axis=1)

    # ── SLA met flag (only meaningful for closed tickets) ────────────────────
    def sla_met(row):
        if row["Status"] != "closed":
            return None
        sla = row.get("SLA (Hr)")
        closure_tat = row.get("Closed TAT (Hr)")
        if pd.isna(sla) or pd.isna(closure_tat):
            return None
        return closure_tat <= sla

    df["SLA Met"] = df.apply(sla_met, axis=1)

    # ── Priority normalisation ────────────────────────────────────────────────
    if "Priority" in df.columns:
        df["Priority"] = df["Priority"].str.capitalize()

    return df


def get_kpis(df: pd.DataFrame) -> dict:
    """Compute headline KPIs on the filtered dataframe."""
    total      = len(df)
    closed     = df[df["Status"] == "closed"]
    not_closed = df[df["Status"] != "closed"]
    rejected   = df[df["Status"] == "rejected"]
    overdue    = df[df["Is Overdue"] == True]

    n_closed   = len(closed)
    n_not_closed = len(not_closed)
    n_rejected = len(rejected)
    n_overdue  = len(overdue)

    # SLA Compliance: among closed tickets, % where Closure TAT ≤ SLA (Hr)
    closed_with_sla = closed.dropna(subset=["SLA Met"])
    sla_compliance  = (
        closed_with_sla["SLA Met"].sum() / len(closed_with_sla) * 100
        if len(closed_with_sla) > 0 else float("nan")
    )

    # Average TATs (closed tickets)
    avg_response = df["Response TAT (Hr)"].dropna().mean() if "Response TAT (Hr)" in df else float("nan")
    avg_closure  = closed["Closed TAT (Hr)"].dropna().mean() if "Closed TAT (Hr)" in df and len(closed) else float("nan")
    avg_onhold   = df["OnHold TAT (Hr)"].dropna().mean() if "OnHold TAT (Hr)" in df else float("nan")

    return {
        "Total Tickets":       total,
        "Not Closed":          n_not_closed,
        "Closed":              n_closed,
        "Rejected":            n_rejected,
        "Overdue":             n_overdue,
        "SLA Compliance %":    round(sla_compliance, 1) if not pd.isna(sla_compliance) else "N/A",
        "Avg Response TAT (Hr)": round(avg_response, 1) if not pd.isna(avg_response) else "N/A",
        "Avg Closure TAT (Hr)":  round(avg_closure, 1)  if not pd.isna(avg_closure)  else "N/A",
        "Avg OnHold TAT (Hr)":   round(avg_onhold, 1)   if not pd.isna(avg_onhold)  else "N/A",
    }


def get_not_closed_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Break down Not-Closed tickets by status."""
    nc = df[df["Status"] != "closed"]
    counts = nc["Status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]
    counts["Status"] = counts["Status"].map(STATUS_LABEL).fillna(counts["Status"])
    return counts


def get_overdue_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Break down Overdue tickets by their current status."""
    od = df[df["Is Overdue"] == True]
    counts = od["Status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]
    counts["Status"] = counts["Status"].map(STATUS_LABEL).fillna(counts["Status"])
    return counts


def get_store_table(df: pd.DataFrame) -> pd.DataFrame:
    """Produce a sortable store-wise summary table."""
    result = []
    for store, grp in df.groupby("Store"):
        total   = len(grp)
        closed  = (grp["Status"] == "closed").sum()
        open_   = (grp["Status"] == "open").sum()
        inprog  = (grp["Status"] == "inProgress").sum()
        onhold  = (grp["Status"] == "onHold").sum()
        compl   = (grp["Status"] == "completed").sum()
        rejected= (grp["Status"] == "rejected").sum()
        overdue = grp["Is Overdue"].sum()

        closed_sla = grp[(grp["Status"] == "closed") & grp["SLA Met"].notna()]
        sla_pct = (
            round(closed_sla["SLA Met"].sum() / len(closed_sla) * 100, 1)
            if len(closed_sla) > 0 else "N/A"
        )
        brand   = grp["Brands"].mode()[0] if len(grp) else "-"
        region  = grp["Region"].mode()[0] if "Region" in grp.columns and len(grp) else "-"

        avg_closure = round(grp[grp["Status"] == "closed"]["Closed TAT (Hr)"].dropna().mean(), 1) if "Closed TAT (Hr)" in grp.columns else "N/A"

        result.append({
            "Store":         store,
            "Brand":         brand,
            "Region":        region,
            "Total":         total,
            "Open":          open_,
            "In Progress":   inprog,
            "On Hold":       onhold,
            "Completed":     compl,
            "Closed":        closed,
            "Rejected":      rejected,
            "Overdue":       overdue,
            "SLA %":         sla_pct,
            "Avg Closure TAT (Hr)": avg_closure,
        })
    return pd.DataFrame(result)


def get_brand_table(df: pd.DataFrame) -> pd.DataFrame:
    """Produce a brand-wise summary table."""
    result = []
    for brand, grp in df.groupby("Brands"):
        total    = len(grp)
        closed   = (grp["Status"] == "closed").sum()
        open_    = (grp["Status"] == "open").sum()
        inprog   = (grp["Status"] == "inProgress").sum()
        onhold   = (grp["Status"] == "onHold").sum()
        compl    = (grp["Status"] == "completed").sum()
        rejected = (grp["Status"] == "rejected").sum()
        overdue  = grp["Is Overdue"].sum()

        closed_sla = grp[(grp["Status"] == "closed") & grp["SLA Met"].notna()]
        sla_pct = (
            round(closed_sla["SLA Met"].sum() / len(closed_sla) * 100, 1)
            if len(closed_sla) > 0 else "N/A"
        )
        result.append({
            "Brand":       brand,
            "Total":       total,
            "Open":        open_,
            "In Progress": inprog,
            "On Hold":     onhold,
            "Completed":   compl,
            "Closed":      closed,
            "Rejected":    rejected,
            "Overdue":     overdue,
            "SLA %":       sla_pct,
        })
    return pd.DataFrame(result)
